import spotipy
import json
import pandas as pd
from datetime import datetime, timedelta
import time
from collections import defaultdict
import pickle

class SpotifyDataCollector:
    def __init__(self, sp_client):
        self.sp = sp_client
        self.user_data = {}
        
    def collect_all_data(self):
        """Collect comprehensive user data from Spotify"""
        print("🎵 Starting comprehensive data collection...")
        
        # Collect different time ranges
        self.user_data = {
            'profile': self._get_user_profile(),
            'top_tracks_short': self._get_top_tracks('short_term', 50),  # 4 weeks
            'top_tracks_medium': self._get_top_tracks('medium_term', 50), # 6 months
            'top_tracks_long': self._get_top_tracks('long_term', 50),    # all time
            'top_artists_short': self._get_top_artists('short_term', 50),
            'top_artists_medium': self._get_top_artists('medium_term', 50),
            'top_artists_long': self._get_top_artists('long_term', 50),
            'recent_tracks': self._get_recent_tracks(),
            'saved_tracks': self._get_saved_tracks(),
            'playlists': self._get_user_playlists(),
            'audio_features': {},
            'genres': set(),
            'listening_patterns': {}
        }
        
        # Debug: Print what we collected
        print(f"📊 Data collection summary:")
        print(f"   - Top tracks (short): {len(self.user_data['top_tracks_short'])}")
        print(f"   - Top tracks (medium): {len(self.user_data['top_tracks_medium'])}")
        print(f"   - Top tracks (long): {len(self.user_data['top_tracks_long'])}")
        print(f"   - Recent tracks: {len(self.user_data['recent_tracks'])}")
        print(f"   - Saved tracks: {len(self.user_data['saved_tracks'])}")
        print(f"   - Playlists: {len(self.user_data['playlists'])}")
        
        # Get audio features for all tracks
        self._collect_audio_features()
        self._analyze_listening_patterns()
        
        return self.user_data
    
    def _get_user_profile(self):
        try:
            return self.sp.current_user()
        except Exception as e:
            print(f"Error getting profile: {e}")
            return {}
    
    def _get_top_tracks(self, time_range, limit=50):
        try:
            return self.sp.current_user_top_tracks(limit=limit, time_range=time_range)['items']
        except Exception as e:
            print(f"Error getting top tracks ({time_range}): {e}")
            return []
    
    def _get_top_artists(self, time_range, limit=50):
        try:
            return self.sp.current_user_top_artists(limit=limit, time_range=time_range)['items']
        except Exception as e:
            print(f"Error getting top artists ({time_range}): {e}")
            return []
    
    def _get_recent_tracks(self):
        try:
            all_recent = []
            after = None
            
            # Get up to 2500 recent tracks (50 per request, max 50 requests)
            for _ in range(50):
                recent = self.sp.current_user_recently_played(limit=50, after=after)
                items = recent.get('items', [])
                if not items:
                    break
                all_recent.extend(items)
                after = recent.get('cursors', {}).get('after')
                if not after:
                    break
                time.sleep(0.1)  # Rate limiting
                
                # Stop if we have enough data
                if len(all_recent) >= 2000:
                    break
            
            print(f"📊 Collected {len(all_recent)} recent tracks")
            return all_recent
        except Exception as e:
            print(f"Error getting recent tracks: {e}")
            return []
    
    def _get_saved_tracks(self):
        try:
            all_saved = []
            offset = 0
            
            while True:
                saved = self.sp.current_user_saved_tracks(limit=50, offset=offset)
                items = saved.get('items', [])
                if not items:
                    break
                all_saved.extend(items)
                offset += 50
                if len(all_saved) >= 2000:  # Limit to 2000 saved tracks
                    break
                time.sleep(0.1)
            
            print(f"📊 Collected {len(all_saved)} saved tracks")
            return all_saved
        except Exception as e:
            print(f"Error getting saved tracks: {e}")
            return []
    
    def _get_user_playlists(self):
        try:
            playlists = self.sp.current_user_playlists(limit=50)['items']
            playlist_data = []
            
            for playlist in playlists[:10]:  # Limit to 10 playlists
                if playlist['owner']['id'] == self.user_data['profile']['id']:
                    tracks = self.sp.playlist_tracks(playlist['id'], limit=100)['items']
                    playlist_data.append({
                        'id': playlist['id'],
                        'name': playlist['name'],
                        'tracks': tracks
                    })
                    time.sleep(0.1)
            
            return playlist_data
        except Exception as e:
            print(f"Error getting playlists: {e}")
            return []
    
    def _collect_audio_features(self):
        """Get audio features for all collected tracks"""
        all_track_ids = set()
        
        # Collect all unique track IDs from ALL sources
        for key in ['top_tracks_short', 'top_tracks_medium', 'top_tracks_long']:
            for track in self.user_data.get(key, []):
                if track.get('id'):
                    all_track_ids.add(track['id'])
        
        # Add recent tracks
        for track_data in self.user_data.get('recent_tracks', []):
            track = track_data.get('track', {})
            if track.get('id'):
                all_track_ids.add(track['id'])
        
        # Add saved tracks  
        for saved_data in self.user_data.get('saved_tracks', []):
            track = saved_data.get('track', {})
            if track.get('id'):
                all_track_ids.add(track['id'])
        
        print(f"🎵 Getting audio features for {len(all_track_ids)} unique tracks...")
        
        if not all_track_ids:
            print("❌ No track IDs found!")
            return
        
        # Get audio features in smaller batches with retry logic
        track_ids = list(all_track_ids)
        successful_features = 0
        
        for i in range(0, min(len(track_ids), 200), 10):  # Smaller batches, limit to 200 tracks
            batch = track_ids[i:i+10]
            retry_count = 0
            max_retries = 3
            
            while retry_count < max_retries:
                try:
                    print(f"📊 Requesting audio features for batch {i//10 + 1}, tracks {i+1}-{i+len(batch)}")
                    features = self.sp.audio_features(batch)
                    
                    if features is None:
                        print(f"⚠️  API returned None for batch {i//10 + 1}")
                        break
                    
                    for j, feature in enumerate(features):
                        if feature and feature.get('id'):
                            self.user_data['audio_features'][feature['id']] = feature
                            successful_features += 1
                        else:
                            print(f"⚠️  No audio features for track {batch[j] if j < len(batch) else 'unknown'}")
                    
                    break  # Success, exit retry loop
                    
                except Exception as e:
                    retry_count += 1
                    print(f"❌ Error getting audio features batch {i//10 + 1}, attempt {retry_count}: {e}")
                    if retry_count < max_retries:
                        time.sleep(1)  # Wait before retry
                    else:
                        print(f"❌ Failed to get batch {i//10 + 1} after {max_retries} attempts")
            
            time.sleep(0.2)  # Rate limiting between batches
            
            if i % 50 == 0 and i > 0:
                print(f"📊 Progress: {successful_features} features collected so far...")
        
        print(f"✅ Successfully collected {successful_features} audio features out of {min(len(track_ids), 200)} tracks attempted")
        
        # If we got very few features, try individual requests for top tracks
        if successful_features < 10:
            print("🔄 Trying individual requests for top tracks...")
            self._collect_individual_audio_features()
    
    def _analyze_listening_patterns(self):
        """Analyze listening patterns from recent tracks"""
        patterns = {
            'hourly_distribution': defaultdict(int),
            'daily_distribution': defaultdict(int),
            'genre_preferences': defaultdict(int),
            'audio_feature_preferences': {
                'energy': [], 'valence': [], 'danceability': [],
                'acousticness': [], 'instrumentalness': [], 'speechiness': []
            }
        }
        
        for track_data in self.user_data['recent_tracks']:
            # Time patterns
            played_at = track_data.get('played_at')
            if played_at:
                try:
                    dt = datetime.fromisoformat(played_at.replace('Z', '+00:00'))
                    patterns['hourly_distribution'][dt.hour] += 1
                    patterns['daily_distribution'][dt.weekday()] += 1
                except (ValueError, AttributeError):
                    continue
            
            # Genre and audio features
            track = track_data.get('track', {})
            track_id = track.get('id')
            if track_id and track_id in self.user_data['audio_features']:
                features = self.user_data['audio_features'][track_id]
                if features:  # Ensure features is not None
                    for key in patterns['audio_feature_preferences']:
                        value = features.get(key)
                        if value is not None:
                            try:
                                patterns['audio_feature_preferences'][key].append(float(value))
                            except (ValueError, TypeError):
                                continue
        
        self.user_data['listening_patterns'] = patterns
    
    def _collect_individual_audio_features(self):
        """Fallback method to get audio features one by one"""
        # Try to get features for top tracks individually
        all_top_tracks = []
        all_top_tracks.extend(self.user_data.get('top_tracks_short', []))
        all_top_tracks.extend(self.user_data.get('top_tracks_medium', []))
        all_top_tracks.extend(self.user_data.get('top_tracks_long', []))
        
        successful_individual = 0
        for i, track in enumerate(all_top_tracks[:50]):  # Limit to 50 tracks
            track_id = track.get('id')
            if track_id and track_id not in self.user_data['audio_features']:
                try:
                    features = self.sp.audio_features([track_id])
                    if features and features[0]:
                        self.user_data['audio_features'][track_id] = features[0]
                        successful_individual += 1
                        print(f"✅ Got individual features for track {i+1}: {track.get('name', 'Unknown')}")
                    time.sleep(0.1)
                except Exception as e:
                    print(f"❌ Failed individual request for track {track.get('name', 'Unknown')}: {e}")
        
        print(f"✅ Individual requests got {successful_individual} additional features")

    def save_data(self, filename='spotify_user_data.json'):
        """Save collected data to file"""
        # Convert sets to lists for JSON serialization
        data_copy = self.user_data.copy()
        if 'genres' in data_copy:
            data_copy['genres'] = list(data_copy['genres'])
        
        with open(filename, 'w') as f:
            json.dump(data_copy, f, indent=2, default=str)
        
        print(f"✅ Data saved to {filename}")
        return filename
