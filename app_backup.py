from flask import Flask, render_template, redirect, url_for, request, session, jsonify, flash
import spotipy
from spotipy.oauth2 import SpotifyOAuth
import os
from dotenv import load_dotenv
import google.generativeai as genai
import json
import re
from datetime import datetime, timedelta
from collections import Counter
import random

# Load environment variables
load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv('FLASK_SECRET_KEY')

# Spotify API Configuration
SPOTIFY_CLIENT_ID = os.getenv('SPOTIFY_CLIENT_ID')
SPOTIFY_CLIENT_SECRET = os.getenv('SPOTIFY_CLIENT_SECRET')
SPOTIFY_REDIRECT_URI = os.getenv('SPOTIFY_REDIRECT_URI')

# Gemini AI Configuration
GEMINI_API_KEY = os.getenv('GEMINI_API_KEY')
genai.configure(api_key=GEMINI_API_KEY)

# Spotify OAuth setup
sp_oauth = SpotifyOAuth(
    client_id=SPOTIFY_CLIENT_ID,
    client_secret=SPOTIFY_CLIENT_SECRET,
    redirect_uri=SPOTIFY_REDIRECT_URI,
    scope="user-read-private user-read-email user-top-read user-read-recently-played playlist-modify-public playlist-modify-private user-library-read user-read-playback-state user-read-currently-playing",
    cache_path=None,
    show_dialog=True
)

def get_spotify_client():
    """Get authenticated Spotify client with better error handling"""
    if 'token_info' not in session:
        return None
    
    token_info = session['token_info']
    
    try:
        # Check if token needs refresh
        if sp_oauth.is_token_expired(token_info):
            if 'refresh_token' not in token_info:
                session.pop('token_info', None)
                return None
            token_info = sp_oauth.refresh_access_token(token_info['refresh_token'])
            session['token_info'] = token_info
        
        # Create Spotify client
        sp = spotipy.Spotify(auth=token_info['access_token'])
        
        # Test the connection with a simple call
        sp.current_user()
        
        return sp
        
    except Exception as e:
        print(f"Error with Spotify client: {e}")
        # Clear invalid session
        session.pop('token_info', None)
        return None

def generate_playlist_with_gemini(mood_description, num_songs=20):
    """Use Gemini AI to generate playlist based on mood"""
    try:
        model = genai.GenerativeModel('gemini-1.5-flash')
        
        prompt = f"""
        Based on the following mood/emotion description, generate a playlist of exactly {num_songs} songs that would match this emotional state:
        
        Mood Description: "{mood_description}"
        
        Please provide your response as a JSON array with the following format:
        [
            {{"artist": "Artist Name", "song": "Song Title"}},
            {{"artist": "Artist Name", "song": "Song Title"}}
        ]
        
        Guidelines:
        - Choose diverse but mood-appropriate songs
        - Include both popular and lesser-known tracks
        - Avoid karaoke or cover versions - only official releases
        - Consider the emotional journey and flow of the playlist
        - Mix different decades and sub-genres when appropriate
        - Ensure songs are widely available on Spotify
        
        Return ONLY the JSON array, no other text.
        """
        
        response = model.generate_content(prompt)
        
        # Extract JSON from response
        response_text = response.text.strip()
        
        # Clean up the response to extract JSON
        json_match = re.search(r'\[(.*?)\]', response_text, re.DOTALL)
        if json_match:
            json_str = '[' + json_match.group(1) + ']'
            try:
                playlist_data = json.loads(json_str)
                return playlist_data
            except json.JSONDecodeError:
                # Fallback: try to parse the entire response as JSON
                return json.loads(response_text)
        
        return json.loads(response_text)
        
    except Exception as e:
        print(f"Error generating playlist with Gemini: {e}")
        return []

def generate_creative_playlist_name(mood_description):
    """Generate creative playlist names based on mood using Gemini AI"""
    try:
        model = genai.GenerativeModel('gemini-pro')
        
        prompt = f"""
        Based on this mood description: "{mood_description}"
        
        Generate 3 creative, catchy playlist names that capture the essence of this mood. Make them:
        - Creative and memorable
        - 2-6 words long
        - Emotionally evocative
        - Music-related when appropriate
        
        Return only the names, one per line, no numbering or extra text.
        """
        
        response = model.generate_content(prompt)
        names = response.text.strip().split('\n')
        
        # Clean up names and pick the first one
        clean_names = [name.strip().strip('"').strip("'") for name in names if name.strip()]
        
        if clean_names:
            return clean_names[0]
        else:
            # Fallback to mood-based name
            return f"Vibes for {mood_description[:30]}..."
            
    except Exception as e:
        print(f"Error generating creative name: {e}")
        # Fallback naming
        mood_words = mood_description.split()[:3]
        return f"{''.join(word.capitalize() for word in mood_words)} Playlist"

def search_and_create_playlist(sp, playlist_data, mood_description):
    """Search for songs on Spotify and create playlist with better error handling"""
    try:
        # Get user info
        user_info = sp.current_user()
        user_id = user_info['id']
        
        # Generate creative playlist name
        playlist_name = generate_creative_playlist_name(mood_description)
        
        # Create playlist with better parameters
        playlist_description = f"AI-curated playlist for: {mood_description[:100]}{'...' if len(mood_description) > 100 else ''} • Created with Moodify"
        
        # Try to create playlist
        try:
            playlist = sp.user_playlist_create(
                user=user_id,
                name=playlist_name,
                public=False,  # Make it private initially
                collaborative=False,
                description=playlist_description
            )
        except Exception as create_error:
            print(f"Error creating playlist: {create_error}")
            # Try alternative method
            playlist_data_simple = {
                'name': playlist_name,
                'description': playlist_description,
                'public': False
            }
            
            # Direct API call as fallback
            import requests
            headers = {'Authorization': f'Bearer {sp.token["access_token"]}'}
            response = requests.post(
                f'https://api.spotify.com/v1/users/{user_id}/playlists',
                json=playlist_data_simple,
                headers=headers
            )
            
            if response.status_code not in [200, 201]:
                print(f"API Response: {response.status_code}, {response.text}")
                raise Exception(f"Failed to create playlist: {response.text}")
            
            playlist = response.json()
        
        print(f"Created playlist: {playlist['name']} (ID: {playlist['id']})")
        
        # Search and collect track URIs
        track_uris = []
        found_tracks = []
        not_found = []
        
        for item in playlist_data:
            try:
                # Enhanced search with multiple strategies
                search_queries = [
                    f'track:"{item["song"]}" artist:"{item["artist"]}"',
                    f'"{item["song"]}" "{item["artist"]}"',
                    f'{item["song"]} {item["artist"]}'
                ]
                
                track_found = False
                
                for query in search_queries:
                    if track_found:
                        break
                        
                    try:
                        results = sp.search(q=query, type='track', limit=10)
                        
                        if results['tracks']['items']:
                            # Find best match
                            for track in results['tracks']['items']:
                                # Check if artist name matches (case insensitive)
                                artist_match = any(
                                    item['artist'].lower() in artist['name'].lower() or 
                                    artist['name'].lower() in item['artist'].lower()
                                    for artist in track['artists']
                                )
                                
                                # Also check for exact song title match
                                song_match = (
                                    item['song'].lower() in track['name'].lower() or
                                    track['name'].lower() in item['song'].lower()
                                )
                                
                                if artist_match or song_match:
                                    track_uris.append(track['uri'])
                                    found_tracks.append({
                                        'name': track['name'],
                                        'artist': track['artists'][0]['name'],
                                        'album': track['album']['name'],
                                        'image': track['album']['images'][0]['url'] if track['album']['images'] else None,
                                        'uri': track['uri'],
                                        'preview_url': track.get('preview_url'),
                                        'external_url': track['external_urls']['spotify']
                                    })
                                    track_found = True
                                    break
                    except Exception as search_error:
                        print(f"Search error for {item['song']}: {search_error}")
                        continue
                
                if not track_found:
                    not_found.append(f"{item['artist']} - {item['song']}")
                    
            except Exception as e:
                print(f"Error processing {item.get('artist', 'Unknown')} - {item.get('song', 'Unknown')}: {e}")
                not_found.append(f"{item.get('artist', 'Unknown')} - {item.get('song', 'Unknown')}")
        
        print(f"Found {len(track_uris)} tracks out of {len(playlist_data)} requested")
        
        # Add tracks to playlist in smaller batches
        if track_uris:
            batch_size = 50  # Reduce batch size
            for i in range(0, len(track_uris), batch_size):
                batch = track_uris[i:i+batch_size]
                try:
                    sp.playlist_add_items(playlist['id'], batch)
                    print(f"Added batch of {len(batch)} tracks")
                except Exception as batch_error:
                    print(f"Error adding batch: {batch_error}")
                    # Try adding tracks individually
                    for uri in batch:
                        try:
                            sp.playlist_add_items(playlist['id'], [uri])
                        except Exception as individual_error:
                            print(f"Error adding individual track {uri}: {individual_error}")
        
        return {
            'playlist_id': playlist['id'],
            'playlist_name': playlist['name'],
            'playlist_url': playlist['external_urls']['spotify'],
            'found_tracks': found_tracks,
            'not_found': not_found,
            'total_found': len(found_tracks),
            'total_requested': len(playlist_data)
        }
        
    except Exception as e:
        print(f"Critical error in playlist creation: {e}")
        raise Exception(f"Failed to create playlist: {str(e)}")

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/login')
def login():
    auth_url = sp_oauth.get_authorize_url()
    return redirect(auth_url)

@app.route('/callback')
def callback():
    token_info = sp_oauth.get_access_token(request.args.get('code'))
    session['token_info'] = token_info
    return redirect(url_for('dashboard'))

@app.route('/dashboard')
def dashboard():
    sp = get_spotify_client()
    if not sp:
        return redirect(url_for('login'))
    
    try:
        # Get user profile
        user_profile = sp.current_user()
        
        # Get listening data with error handling
        dashboard_data = {
            'user': user_profile,
            'top_artists': [],
            'top_tracks': [],
            'recent_tracks': [],
            'listening_stats': {},
            'genre_stats': {},
            'audio_features': {}
        }
        
        # Top Artists (6 months)
        try:
            top_artists = sp.current_user_top_artists(limit=50, time_range='medium_term')
            dashboard_data['top_artists'] = top_artists.get('items', [])
        except Exception as e:
            print(f"Error fetching top artists: {e}")
        
        # Top Tracks (6 months)
        try:
            top_tracks = sp.current_user_top_tracks(limit=50, time_range='medium_term')
            dashboard_data['top_tracks'] = top_tracks.get('items', [])
        except Exception as e:
            print(f"Error fetching top tracks: {e}")
        
        # Recent tracks
        try:
            recent = sp.current_user_recently_played(limit=50)
            dashboard_data['recent_tracks'] = recent.get('items', [])
        except Exception as e:
            print(f"Error fetching recent tracks: {e}")
        
        # Generate advanced statistics
        dashboard_data['listening_stats'] = generate_listening_stats(dashboard_data)
        dashboard_data['genre_stats'] = generate_genre_stats(dashboard_data['top_artists'])
        dashboard_data['audio_features'] = get_audio_features_stats(sp, dashboard_data['top_tracks'])
        
        return render_template('dashboard.html', data=dashboard_data)
        
    except Exception as e:
        flash(f'Error loading dashboard: {str(e)}', 'error')
        return redirect(url_for('index'))

def generate_listening_stats(data):
    """Generate fun listening statistics"""
    stats = {}
    
    # Calculate listening diversity
    if data['top_artists']:
        total_artists = len(data['top_artists'])
        stats['artist_diversity'] = min(100, (total_artists / 50) * 100)
        
        # Most loyal artist (hypothetical calculation based on position)
        stats['most_loyal'] = data['top_artists'][0]['name'] if data['top_artists'] else 'N/A'
    
    if data['recent_tracks']:
        # Calculate listening patterns
        play_times = [item['played_at'] for item in data['recent_tracks']]
        stats['total_recent_plays'] = len(play_times)
        
        # Favorite listening time (simplified)
        hours = [datetime.fromisoformat(pt.replace('Z', '+00:00')).hour for pt in play_times]
        if hours:
            most_common_hour = Counter(hours).most_common(1)[0][0]
            stats['favorite_hour'] = f"{most_common_hour}:00"
    
    if data['top_tracks']:
        # Calculate average song popularity
        popularities = [track.get('popularity', 0) for track in data['top_tracks']]
        stats['avg_popularity'] = sum(popularities) / len(popularities) if popularities else 0
        
        # Hipster score (lower popularity = higher hipster score)
        stats['hipster_score'] = max(0, 100 - stats['avg_popularity'])
    
    return stats

def generate_genre_stats(top_artists):
    """Extract and analyze genre statistics"""
    all_genres = []
    for artist in top_artists:
        all_genres.extend(artist.get('genres', []))
    
    genre_counts = Counter(all_genres)
    
    return {
        'top_genres': genre_counts.most_common(10),
        'total_unique_genres': len(genre_counts),
        'genre_diversity_score': min(100, len(genre_counts) * 2)
    }

def get_audio_features_stats(sp, top_tracks):
    """Get audio features for top tracks"""
    try:
        if not top_tracks:
            return {}
        
        track_ids = [track['id'] for track in top_tracks[:30]]  # Limit to 30 tracks
        features = sp.audio_features(track_ids)
        
        if not features:
            return {}
        
        # Calculate averages
        avg_features = {}
        feature_keys = ['danceability', 'energy', 'valence', 'acousticness', 'instrumentalness']
        
        for key in feature_keys:
            values = [f[key] for f in features if f and f.get(key) is not None]
            avg_features[key] = sum(values) / len(values) if values else 0
        
        return avg_features
        
    except Exception as e:
        print(f"Error getting audio features: {e}")
        return {}

@app.route('/generate')
def generate():
    sp = get_spotify_client()
    if not sp:
        return redirect(url_for('login'))
    
    return render_template('generate.html')

@app.route('/create_playlist', methods=['POST'])
def create_playlist():
    sp = get_spotify_client()
    if not sp:
        return jsonify({'error': 'Not authenticated'}), 401
    
    try:
        data = request.get_json()
        mood_description = data.get('mood_description', '')
        num_songs = int(data.get('num_songs', 20))
        
        if not mood_description:
            return jsonify({'error': 'Mood description is required'}), 400
        
        # Generate playlist with Gemini AI
        playlist_data = generate_playlist_with_gemini(mood_description, num_songs)
        
        if not playlist_data:
            return jsonify({'error': 'Failed to generate playlist'}), 500
        
        # Store in session for review
        session['generated_playlist'] = {
            'mood_description': mood_description,
            'playlist_data': playlist_data,
            'num_songs': num_songs
        }
        
        return jsonify({
            'success': True,
            'playlist_data': playlist_data,
            'mood_description': mood_description
        })
        
    except Exception as e:
        return jsonify({'error': f'Error creating playlist: {str(e)}'}), 500

@app.route('/save_playlist', methods=['POST'])
def save_playlist():
    sp = get_spotify_client()
    if not sp:
        return jsonify({'error': 'Not authenticated'}), 401
    
    try:
        if 'generated_playlist' not in session:
            return jsonify({'error': 'No playlist to save'}), 400
        
        playlist_info = session['generated_playlist']
        
        # Create the actual Spotify playlist with creative naming
        result = search_and_create_playlist(
            sp, 
            playlist_info['playlist_data'], 
            playlist_info['mood_description']
        )
        
        # Clear session data
        session.pop('generated_playlist', None)
        
        return jsonify({
            'success': True,
            'playlist_name': result['playlist_name'],
            'playlist_url': result['playlist_url'],
            'found_tracks': result['found_tracks'],
            'total_found': result['total_found'],
            'total_requested': result['total_requested'],
            'not_found': result['not_found']
        })
        
    except Exception as e:
        print(f"Error in save_playlist route: {e}")
        return jsonify({'error': f'Error saving playlist: {str(e)}'}), 500

@app.route('/playlist_result')
def playlist_result():
    return render_template('playlist.html')

@app.route('/debug_spotify')
def debug_spotify():
    """Debug route to check Spotify connection"""
    sp = get_spotify_client()
    if not sp:
        return jsonify({'error': 'Not authenticated'})
    
    try:
        user_info = sp.current_user()
        
        # Test permissions
        try:
            playlists = sp.current_user_playlists(limit=1)
            can_read_playlists = True
        except Exception as e:
            can_read_playlists = False
            
        try:
            # Try to create a test playlist (we'll delete it immediately)
            test_playlist = sp.user_playlist_create(
                user_info['id'],
                'Moodify Test - DELETE ME',
                public=False,
                description='Test playlist - safe to delete'
            )
            can_create_playlists = True
            
            # Delete the test playlist immediately
            sp.current_user_unfollow_playlist(test_playlist['id'])
            
        except Exception as e:
            can_create_playlists = False
            create_error = str(e)
        
        return jsonify({
            'user_id': user_info['id'],
            'display_name': user_info.get('display_name'),
            'country': user_info.get('country'),
            'followers': user_info.get('followers', {}).get('total'),
            'can_read_playlists': can_read_playlists,
            'can_create_playlists': can_create_playlists,
            'create_error': create_error if not can_create_playlists else None,
            'token_expires_at': session.get('token_info', {}).get('expires_at')
        })
        
    except Exception as e:
        return jsonify({'error': f'Debug failed: {str(e)}'})

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

if __name__ == '__main__':
    app.run(debug=True)