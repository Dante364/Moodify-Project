import json
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
from collections import defaultdict, Counter
import pickle

class UserPreferenceModel:
    def __init__(self, user_data_file=None):
        self.user_data = None
        self.preference_profile = {}
        self.scaler = StandardScaler()
        self.clusters = None
        
        if user_data_file:
            self.load_user_data(user_data_file)
    
    def load_user_data(self, filename):
        """Load user data from JSON file"""
        with open(filename, 'r') as f:
            self.user_data = json.load(f)
        print(f"✅ Loaded user data from {filename}")
    
    def analyze_preferences(self):
        """Analyze user preferences and create preference profile"""
        if not self.user_data:
            raise ValueError("No user data loaded")
        
        self.preference_profile = {
            'audio_features': self._analyze_audio_preferences(),
            'genres': self._analyze_genre_preferences(),
            'artists': self._analyze_artist_preferences(),
            'temporal_patterns': self._analyze_temporal_patterns(),
            'mood_clusters': self._create_mood_clusters(),
            'listening_context': self._analyze_listening_context()
        }
        
        return self.preference_profile
    
    def _analyze_audio_preferences(self):
        """Analyze preferred audio features"""
        features_data = []
        weights = []  # Weight by recency and frequency
        
        # Collect audio features with weights
        for track in self.user_data['top_tracks_short']:
            track_id = track.get('id')
            if track_id in self.user_data['audio_features']:
                features = self.user_data['audio_features'][track_id]
                if features:  # Ensure features is not None
                    features_data.append([
                        float(features.get('energy', 0.5)),
                        float(features.get('valence', 0.5)),
                        float(features.get('danceability', 0.5)),
                        float(features.get('acousticness', 0.5)),
                        float(features.get('instrumentalness', 0.5)),
                        float(features.get('speechiness', 0.5)),
                        float(features.get('tempo', 120)) / 200,  # Normalize tempo
                        float(features.get('loudness', -10)) / -60  # Normalize loudness
                    ])
                    weights.append(3)  # High weight for recent favorites
        
        for track in self.user_data['top_tracks_medium']:
            track_id = track.get('id')
            if track_id in self.user_data['audio_features']:
                features = self.user_data['audio_features'][track_id]
                if features:  # Ensure features is not None
                    features_data.append([
                        float(features.get('energy', 0.5)),
                        float(features.get('valence', 0.5)),
                        float(features.get('danceability', 0.5)),
                        float(features.get('acousticness', 0.5)),
                        float(features.get('instrumentalness', 0.5)),
                        float(features.get('speechiness', 0.5)),
                        float(features.get('tempo', 120)) / 200,
                        float(features.get('loudness', -10)) / -60
                    ])
                    weights.append(2)  # Medium weight for 6-month favorites
        
        if not features_data:
            return {}
        
        # Calculate weighted averages
        features_array = np.array(features_data)
        weights_array = np.array(weights)
        
        weighted_means = np.average(features_array, axis=0, weights=weights_array)
        weighted_stds = np.sqrt(np.average((features_array - weighted_means)**2, axis=0, weights=weights_array))
        
        feature_names = ['energy', 'valence', 'danceability', 'acousticness', 
                        'instrumentalness', 'speechiness', 'tempo_norm', 'loudness_norm']
        
        return {
            'means': dict(zip(feature_names, weighted_means)),
            'stds': dict(zip(feature_names, weighted_stds)),
            'preferences': {
                'high_energy': float(weighted_means[0]) > 0.6,
                'positive_valence': float(weighted_means[1]) > 0.6,
                'danceable': float(weighted_means[2]) > 0.6,
                'acoustic': float(weighted_means[3]) > 0.6,
                'instrumental': float(weighted_means[4]) > 0.3,
                'vocal_heavy': float(weighted_means[5]) > 0.3
            }
        }
    
    def _analyze_genre_preferences(self):
        """Analyze genre preferences from artists"""
        genre_counts = Counter()
        
        # Weight genres by time range
        for artist in self.user_data['top_artists_short']:
            for genre in artist.get('genres', []):
                genre_counts[genre] += 3
        
        for artist in self.user_data['top_artists_medium']:
            for genre in artist.get('genres', []):
                genre_counts[genre] += 2
        
        for artist in self.user_data['top_artists_long']:
            for genre in artist.get('genres', []):
                genre_counts[genre] += 1
        
        total_genres = sum(genre_counts.values())
        genre_preferences = {
            genre: count / total_genres 
            for genre, count in genre_counts.most_common(20)
        }
        
        return {
            'top_genres': list(genre_counts.keys())[:10],
            'genre_distribution': genre_preferences,
            'genre_diversity': len(genre_counts),
            'dominant_genres': [g for g, c in genre_counts.most_common(5)]
        }
    
    def _analyze_artist_preferences(self):
        """Analyze artist preferences"""
        artist_counts = Counter()
        
        for artist in self.user_data['top_artists_short']:
            artist_counts[artist['name']] += 3
        
        for artist in self.user_data['top_artists_medium']:
            artist_counts[artist['name']] += 2
        
        return {
            'favorite_artists': [name for name, _ in artist_counts.most_common(10)],
            'artist_diversity': len(artist_counts)
        }
    
    def _analyze_temporal_patterns(self):
        """Analyze when user listens to music"""
        patterns = self.user_data.get('listening_patterns', {})
        
        hourly = patterns.get('hourly_distribution', {})
        daily = patterns.get('daily_distribution', {})
        
        # Convert string keys to integers and find peak listening times
        hourly_int = {int(k): v for k, v in hourly.items() if str(k).isdigit()}
        daily_int = {int(k): v for k, v in daily.items() if str(k).isdigit()}
        
        peak_hours = sorted(hourly_int.items(), key=lambda x: x[1], reverse=True)[:3]
        peak_days = sorted(daily_int.items(), key=lambda x: x[1], reverse=True)[:3]
        
        return {
            'peak_hours': [h for h, _ in peak_hours],
            'peak_days': [d for d, _ in peak_days],
            'is_night_owl': any(h >= 22 or h <= 6 for h, _ in peak_hours),
            'is_morning_person': any(6 <= h <= 10 for h, _ in peak_hours)
        }
    
    def _create_mood_clusters(self):
        """Create mood clusters based on audio features"""
        features_data = []
        track_info = []
        
        # Collect features for clustering from all track sources
        all_tracks = []
        all_tracks.extend(self.user_data.get('top_tracks_short', []))
        all_tracks.extend(self.user_data.get('top_tracks_medium', []))
        all_tracks.extend(self.user_data.get('top_tracks_long', []))
        
        print(f"🎵 Processing {len(all_tracks)} tracks for clustering...")
        print(f"🎵 Available audio features: {len(self.user_data.get('audio_features', {}))}")
        
        for track in all_tracks:
            track_id = track.get('id')
            if track_id and track_id in self.user_data['audio_features']:
                features = self.user_data['audio_features'][track_id]
                if features and all(features.get(key) is not None for key in ['energy', 'valence', 'danceability', 'acousticness']):
                    features_data.append([
                        float(features.get('energy', 0.5)),
                        float(features.get('valence', 0.5)),
                        float(features.get('danceability', 0.5)),
                        float(features.get('acousticness', 0.5))
                    ])
                    track_info.append({
                        'name': track.get('name', 'Unknown'),
                        'artist': track.get('artists', [{}])[0].get('name', 'Unknown'),
                        'id': track_id
                    })
        
        print(f"🎵 Found {len(features_data)} tracks with valid audio features")
        
        if len(features_data) < 3:
            print(f"❌ Not enough tracks with audio features for clustering: {len(features_data)}")
            return {}
        
        try:
            # Perform clustering
            features_array = np.array(features_data)
            scaled_features = self.scaler.fit_transform(features_array)
            
            n_clusters = min(5, max(2, len(features_data) // 5))  # 2-5 clusters, at least 5 tracks per cluster
            print(f"🎵 Creating {n_clusters} clusters from {len(features_data)} tracks")
            
            kmeans = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
            clusters = kmeans.fit_predict(scaled_features)
            
            # Analyze clusters
            cluster_profiles = {}
            for i in range(n_clusters):
                cluster_mask = clusters == i
                cluster_features = features_array[cluster_mask]
                cluster_tracks = [track_info[j] for j in range(len(track_info)) if cluster_mask[j]]
                
                if len(cluster_features) > 0:
                    avg_features = np.mean(cluster_features, axis=0)
                    cluster_profiles[f'cluster_{i}'] = {
                        'energy': float(avg_features[0]),
                        'valence': float(avg_features[1]),
                        'danceability': float(avg_features[2]),
                        'acousticness': float(avg_features[3]),
                        'tracks': cluster_tracks[:5],  # Sample tracks
                        'mood_label': self._label_mood_cluster(avg_features),
                        'track_count': len(cluster_tracks)
                    }
            
            print(f"✅ Created {len(cluster_profiles)} mood clusters")
            return cluster_profiles
            
        except Exception as e:
            print(f"❌ Error in clustering: {e}")
            import traceback
            traceback.print_exc()
            return {}
    
    def _label_mood_cluster(self, features):
        """Label mood cluster based on audio features"""
        energy, valence, danceability, acousticness = features
        
        if energy > 0.7 and valence > 0.7:
            return "energetic_happy"
        elif energy > 0.7 and valence < 0.4:
            return "energetic_aggressive"
        elif energy < 0.4 and valence > 0.6:
            return "calm_happy"
        elif energy < 0.4 and valence < 0.4:
            return "melancholic"
        elif danceability > 0.7:
            return "danceable"
        elif acousticness > 0.7:
            return "acoustic_chill"
        else:
            return "balanced"
    
    def _analyze_listening_context(self):
        """Analyze listening context and habits"""
        recent_tracks = self.user_data.get('recent_tracks', [])
        
        # Analyze skip patterns, repeat patterns, etc.
        context = {
            'total_recent_plays': len(recent_tracks),
            'unique_tracks': len(set(t['track']['id'] for t in recent_tracks if t.get('track', {}).get('id'))),
            'repeat_tendency': 1 - (len(set(t['track']['id'] for t in recent_tracks if t.get('track', {}).get('id'))) / max(len(recent_tracks), 1))
        }
        
        return context
    
    def generate_mood_prompt_enhancement(self, mood_description):
        """Generate enhanced prompt for Gemini based on user preferences"""
        if not self.preference_profile:
            return mood_description
        
        audio_prefs = self.preference_profile.get('audio_features', {})
        genre_prefs = self.preference_profile.get('genres', {})
        
        enhancement = f"\nUser Profile Context:\n"
        
        # Audio preferences
        if audio_prefs.get('preferences'):
            prefs = audio_prefs['preferences']
            if prefs.get('high_energy'):
                enhancement += "- Prefers high-energy tracks\n"
            if prefs.get('positive_valence'):
                enhancement += "- Enjoys upbeat, positive music\n"
            if prefs.get('danceable'):
                enhancement += "- Likes danceable music\n"
            if prefs.get('acoustic'):
                enhancement += "- Appreciates acoustic elements\n"
        
        # Genre preferences
        top_genres = genre_prefs.get('top_genres', [])[:5]
        if top_genres:
            enhancement += f"- Favorite genres: {', '.join(top_genres)}\n"
        
        # Favorite artists
        artist_prefs = self.preference_profile.get('artists', {})
        fav_artists = artist_prefs.get('favorite_artists', [])[:3]
        if fav_artists:
            enhancement += f"- Favorite artists: {', '.join(fav_artists)}\n"
        
        return f"{mood_description}\n{enhancement}"
    
    def save_model(self, filename='user_preference_model.pkl'):
        """Save the preference model"""
        model_data = {
            'preference_profile': self.preference_profile,
            'scaler': self.scaler
        }
        
        with open(filename, 'wb') as f:
            pickle.dump(model_data, f)
        
        print(f"✅ Model saved to {filename}")
    
    def load_model(self, filename='user_preference_model.pkl'):
        """Load a saved preference model"""
        with open(filename, 'rb') as f:
            model_data = pickle.load(f)
        
        self.preference_profile = model_data['preference_profile']
        self.scaler = model_data['scaler']
        
        print(f"✅ Model loaded from {filename}")
