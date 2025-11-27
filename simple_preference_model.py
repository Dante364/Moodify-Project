import json
import numpy as np
from collections import defaultdict, Counter
import pickle

class SimpleUserPreferenceModel:
    def __init__(self, user_data_file=None):
        self.user_data = None
        self.preference_profile = {}
        
        if user_data_file:
            self.load_user_data(user_data_file)
    
    def load_user_data(self, filename):
        with open(filename, 'r') as f:
            self.user_data = json.load(f)
        print(f"✅ Loaded user data from {filename}")
    
    def analyze_preferences(self):
        """Analyze user preferences using available track metadata"""
        if not self.user_data:
            raise ValueError("No user data loaded")
        
        self.preference_profile = {
            'genres': self._analyze_genre_preferences(),
            'artists': self._analyze_artist_preferences(),
            'popularity': self._analyze_popularity_preferences(),
            'track_features': self._analyze_basic_track_features(),
            'listening_context': self._analyze_listening_context()
        }
        
        return self.preference_profile
    
    def _analyze_genre_preferences(self):
        """Analyze genre preferences from artists"""
        genre_counts = Counter()
        
        for artist in self.user_data.get('top_artists_short', []):
            for genre in artist.get('genres', []):
                genre_counts[genre] += 3
        
        for artist in self.user_data.get('top_artists_medium', []):
            for genre in artist.get('genres', []):
                genre_counts[genre] += 2
        
        for artist in self.user_data.get('top_artists_long', []):
            for genre in artist.get('genres', []):
                genre_counts[genre] += 1
        
        total_genres = sum(genre_counts.values()) if genre_counts else 1
        
        return {
            'top_genres': [g for g, _ in genre_counts.most_common(10)],
            'genre_distribution': {g: c/total_genres for g, c in genre_counts.most_common(15)},
            'genre_diversity': len(genre_counts)
        }
    
    def _analyze_artist_preferences(self):
        """Analyze artist preferences"""
        artist_counts = Counter()
        
        for artist in self.user_data.get('top_artists_short', []):
            artist_counts[artist['name']] += 3
        
        for artist in self.user_data.get('top_artists_medium', []):
            artist_counts[artist['name']] += 2
        
        return {
            'favorite_artists': [name for name, _ in artist_counts.most_common(10)],
            'artist_diversity': len(artist_counts)
        }
    
    def _analyze_popularity_preferences(self):
        """Analyze popularity preferences from track data"""
        popularities = []
        
        for track in self.user_data.get('top_tracks_short', []):
            if track.get('popularity'):
                popularities.append(track['popularity'])
        
        for track in self.user_data.get('top_tracks_medium', []):
            if track.get('popularity'):
                popularities.append(track['popularity'])
        
        if not popularities:
            return {'avg_popularity': 50, 'preference': 'mainstream'}
        
        avg_pop = sum(popularities) / len(popularities)
        
        return {
            'avg_popularity': avg_pop,
            'preference': 'mainstream' if avg_pop > 70 else 'alternative' if avg_pop < 40 else 'mixed'
        }
    
    def _analyze_basic_track_features(self):
        """Create basic mood clusters using track names and artists"""
        all_tracks = []
        all_tracks.extend(self.user_data.get('top_tracks_short', []))
        all_tracks.extend(self.user_data.get('top_tracks_medium', []))
        
        # Simple mood classification based on track/artist names
        mood_keywords = {
            'energetic': ['dance', 'party', 'energy', 'pump', 'hype', 'beat', 'club'],
            'chill': ['chill', 'relax', 'calm', 'slow', 'soft', 'acoustic', 'ambient'],
            'emotional': ['love', 'heart', 'feel', 'emotion', 'soul', 'deep', 'sad'],
            'upbeat': ['happy', 'good', 'sun', 'bright', 'joy', 'smile', 'fun']
        }
        
        mood_counts = defaultdict(int)
        track_moods = {}
        
        for track in all_tracks:
            track_name = track.get('name', '').lower()
            artist_name = track.get('artists', [{}])[0].get('name', '').lower()
            combined_text = f"{track_name} {artist_name}"
            
            track_mood = 'neutral'
            for mood, keywords in mood_keywords.items():
                if any(keyword in combined_text for keyword in keywords):
                    track_mood = mood
                    break
            
            mood_counts[track_mood] += 1
            track_moods[track.get('id', '')] = track_mood
        
        return {
            'mood_distribution': dict(mood_counts),
            'dominant_mood': max(mood_counts.items(), key=lambda x: x[1])[0] if mood_counts else 'neutral',
            'track_count': len(all_tracks)
        }
    
    def _analyze_listening_context(self):
        """Basic listening context analysis"""
        recent_count = len(self.user_data.get('recent_tracks', []))
        saved_count = len(self.user_data.get('saved_tracks', []))
        
        return {
            'total_recent_plays': recent_count,
            'total_saved_tracks': saved_count,
            'listening_activity': 'high' if recent_count > 100 else 'moderate' if recent_count > 20 else 'low'
        }
    
    def generate_mood_prompt_enhancement(self, mood_description):
        """Generate enhanced prompt for Gemini based on user preferences"""
        if not self.preference_profile:
            return mood_description
        
        enhancement = f"\nUser Profile Context:\n"
        
        # Genre preferences
        top_genres = self.preference_profile.get('genres', {}).get('top_genres', [])[:5]
        if top_genres:
            enhancement += f"- Favorite genres: {', '.join(top_genres)}\n"
        
        # Artist preferences
        fav_artists = self.preference_profile.get('artists', {}).get('favorite_artists', [])[:3]
        if fav_artists:
            enhancement += f"- Favorite artists: {', '.join(fav_artists)}\n"
        
        # Popularity preference
        pop_pref = self.preference_profile.get('popularity', {}).get('preference', 'mixed')
        enhancement += f"- Music preference: {pop_pref} popularity tracks\n"
        
        # Dominant mood
        dominant_mood = self.preference_profile.get('track_features', {}).get('dominant_mood', 'neutral')
        if dominant_mood != 'neutral':
            enhancement += f"- Often listens to {dominant_mood} music\n"
        
        return f"{mood_description}\n{enhancement}"
    
    def save_model(self, filename='simple_user_preference_model.pkl'):
        with open(filename, 'wb') as f:
            pickle.dump(self.preference_profile, f)
        print(f"✅ Simple model saved to {filename}")
    
    def load_model(self, filename='simple_user_preference_model.pkl'):
        with open(filename, 'rb') as f:
            self.preference_profile = pickle.load(f)
        print(f"✅ Simple model loaded from {filename}")
