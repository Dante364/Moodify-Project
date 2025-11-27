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
from data_collector import SpotifyDataCollector
from simple_preference_model import SimpleUserPreferenceModel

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
        
    except spotipy.SpotifyException as e:
        if e.http_status == 401:  # Unauthorized
            session.pop('token_info', None)
        return None
    except Exception as e:
        print(f"Error with Spotify client: {e}")
        session.pop('token_info', None)
        return None

def generate_playlist_with_gemini(mood_description, num_songs=20):
    """Use Gemini AI to generate playlist based on mood with user preferences"""
    try:
        if not GEMINI_API_KEY:
            print("❌ No Gemini API key found")
            return generate_fallback_playlist(mood_description, num_songs)
        
        # Try to load user preference model
        enhanced_prompt = mood_description
        try:
            model = SimpleUserPreferenceModel()
            model.load_model('simple_user_preference_model.pkl')
            enhanced_prompt = model.generate_mood_prompt_enhancement(mood_description)
            print(f"✅ Using enhanced prompt with user preferences")
            print(f"📝 Enhanced prompt: {enhanced_prompt[:200]}...")
        except Exception as e:
            print(f"⚠️  No user model found: {e}")
            print("📝 Using basic prompt")
            
        genai_model = genai.GenerativeModel('models/gemini-2.5-flash')
        
        prompt = f"""Generate exactly {num_songs} songs that match this mood: {enhanced_prompt}

Focus on the specific mood and artists mentioned. Return ONLY a JSON array in this exact format:
[{{"artist": "Artist Name", "song": "Song Title"}}]

No other text, no explanations, just the JSON array."""
        
        print(f"🤖 Sending request to Gemini...")
        response = genai_model.generate_content(prompt)
        
        if not response or not response.text:
            print("❌ Empty response from Gemini")
            return generate_fallback_playlist(mood_description, num_songs)
        
        response_text = response.text.strip()
        print(f"✅ Gemini response received: {len(response_text)} characters")
        print(f"📝 Response preview: {response_text[:200]}...")
        
        # Try to parse JSON
        try:
            # Remove markdown formatting if present
            if '```' in response_text:
                json_start = response_text.find('[')
                json_end = response_text.rfind(']') + 1
                if json_start != -1 and json_end != 0:
                    response_text = response_text[json_start:json_end]
            
            playlist_data = json.loads(response_text)
            if isinstance(playlist_data, list) and len(playlist_data) > 0:
                print(f"✅ Successfully parsed {len(playlist_data)} songs from Gemini")
                return playlist_data[:num_songs]
            else:
                print("❌ Invalid playlist data format from Gemini")
                return generate_fallback_playlist(mood_description, num_songs)
                
        except json.JSONDecodeError as e:
            print(f"❌ JSON decode error: {e}")
            print(f"📝 Raw response: {response_text}")
            return generate_fallback_playlist(mood_description, num_songs)
        
    except Exception as e:
        print(f"❌ Error generating playlist with Gemini: {e}")
        import traceback
        traceback.print_exc()
        return generate_fallback_playlist(mood_description, num_songs)

def generate_fallback_playlist(mood_description, num_songs=20):
    """Generate a basic playlist when AI fails"""
    # Simple mood-based fallback songs
    fallback_songs = [
        {"artist": "The Beatles", "song": "Here Comes the Sun"},
        {"artist": "Queen", "song": "Don't Stop Me Now"},
        {"artist": "Bob Marley", "song": "Three Little Birds"},
        {"artist": "Pharrell Williams", "song": "Happy"},
        {"artist": "The Weeknd", "song": "Blinding Lights"},
        {"artist": "Dua Lipa", "song": "Levitating"},
        {"artist": "Ed Sheeran", "song": "Shape of You"},
        {"artist": "Billie Eilish", "song": "good 4 u"},
        {"artist": "Taylor Swift", "song": "Shake It Off"},
        {"artist": "Bruno Mars", "song": "Uptown Funk"},
        {"artist": "Adele", "song": "Rolling in the Deep"},
        {"artist": "Coldplay", "song": "Viva La Vida"},
        {"artist": "Imagine Dragons", "song": "Believer"},
        {"artist": "Maroon 5", "song": "Sugar"},
        {"artist": "OneRepublic", "song": "Counting Stars"},
        {"artist": "The Chainsmokers", "song": "Closer"},
        {"artist": "Post Malone", "song": "Circles"},
        {"artist": "Ariana Grande", "song": "7 rings"},
        {"artist": "Justin Bieber", "song": "Sorry"},
        {"artist": "Shawn Mendes", "song": "Stitches"}
    ]
    
    return fallback_songs[:num_songs]

def generate_creative_playlist_name(mood_description):
    """Generate creative playlist names based on mood using Gemini AI"""
    try:
        if not GEMINI_API_KEY:
            return generate_fallback_name(mood_description)
            
        model = genai.GenerativeModel('models/gemini-2.5-flash')
        
        prompt = f"""Create a single, highly creative playlist name for this mood: "{mood_description}"

Requirements:
- Poetic and evocative (like "Midnight Reverie" or "Golden Hour Melancholy")
- Captures the emotional essence perfectly
- 2-4 words maximum
- Avoid generic terms like "playlist", "vibes", "songs"
- Use metaphors, imagery, or emotional concepts
- Make it feel like a movie title or art piece

Examples of good names:
- "Velvet Nostalgia" (for nostalgic moods)
- "Neon Solitude" (for lonely city nights)
- "Crimson Euphoria" (for intense joy)
- "Whispered Storms" (for quiet intensity)

Return ONLY the playlist name, nothing else."""
        
        response = model.generate_content(prompt)
        
        if not response or not response.text:
            return generate_fallback_name(mood_description)
            
        name = response.text.strip().strip('"').strip("'")
        
        # Clean up and validate
        if name and len(name.split()) <= 6 and len(name) <= 50:
            return name
        else:
            return generate_fallback_name(mood_description)
            
    except Exception as e:
        print(f"Error generating creative name: {e}")
        return generate_fallback_name(mood_description)

def generate_fallback_name(mood_description):
    """Generate creative fallback names when AI fails"""
    # Extract key emotional words
    emotional_words = {
        'happy': ['Sunshine', 'Golden', 'Bright', 'Radiant'],
        'sad': ['Midnight', 'Velvet', 'Whispered', 'Fading'],
        'nostalgic': ['Vintage', 'Amber', 'Echoes', 'Memory'],
        'energetic': ['Electric', 'Neon', 'Thunder', 'Blazing'],
        'calm': ['Serene', 'Floating', 'Gentle', 'Peaceful'],
        'romantic': ['Rose', 'Crimson', 'Velvet', 'Dreamy'],
        'melancholy': ['Twilight', 'Misty', 'Fading', 'Solitude'],
        'excited': ['Sparkling', 'Electric', 'Vibrant', 'Euphoric'],
        'lonely': ['Solitude', 'Echoes', 'Distant', 'Whispered'],
        'confident': ['Bold', 'Golden', 'Fierce', 'Radiant']
    }
    
    mood_lower = mood_description.lower()
    
    # Find matching emotional category
    for emotion, adjectives in emotional_words.items():
        if emotion in mood_lower:
            import random
            adjective = random.choice(adjectives)
            
            # Create poetic combinations
            if 'night' in mood_lower or 'evening' in mood_lower:
                return f"{adjective} Nights"
            elif 'morning' in mood_lower or 'dawn' in mood_lower:
                return f"{adjective} Dawn"
            elif 'summer' in mood_lower:
                return f"{adjective} Summer"
            elif 'winter' in mood_lower:
                return f"{adjective} Winter"
            elif 'rain' in mood_lower:
                return f"{adjective} Rain"
            elif 'drive' in mood_lower or 'road' in mood_lower:
                return f"{adjective} Highway"
            elif 'love' in mood_lower or 'heart' in mood_lower:
                return f"{adjective} Hearts"
            else:
                return f"{adjective} Reverie"
    
    # Default creative names based on time/season
    import random
    creative_defaults = [
        "Midnight Reverie", "Golden Echoes", "Velvet Dreams", 
        "Neon Solitude", "Crimson Waves", "Electric Nights",
        "Whispered Stories", "Fading Light", "Distant Thunder",
        "Serene Moments", "Blazing Hearts", "Gentle Storms"
    ]
    
    return random.choice(creative_defaults)

def search_and_create_playlist(sp, playlist_data, mood_description):
    """Search for songs on Spotify and create playlist with better error handling"""
    try:
        if not playlist_data:
            raise Exception("No playlist data provided")
            
        # Get user info
        user_info = sp.current_user()
        user_id = user_info['id']
        
        # Generate creative playlist name
        playlist_name = generate_creative_playlist_name(mood_description)
        
        # Create playlist with better parameters
        playlist_description = f"AI-curated playlist for: {mood_description[:100]}{'...' if len(mood_description) > 100 else ''} • Created with Moodify"
        
        # Try to create playlist
        playlist = sp.user_playlist_create(
            user=user_id,
            name=playlist_name,
            public=False,  # Make it private initially
            collaborative=False,
            description=playlist_description
        )
        
        print(f"Created playlist: {playlist['name']} (ID: {playlist['id']})")
        
        # Search and collect track URIs
        track_uris = []
        found_tracks = []
        not_found = []
        
        for item in playlist_data:
            if not item or not isinstance(item, dict):
                continue
                
            artist = item.get('artist', '').strip()
            song = item.get('song', '').strip()
            
            if not artist or not song:
                not_found.append(f"Invalid data: {item}")
                continue
                
            try:
                # Enhanced search with multiple strategies
                search_queries = [
                    f'track:"{song}" artist:"{artist}"',
                    f'"{song}" "{artist}"',
                    f'{song} {artist}'
                ]
                
                track_found = False
                
                for query in search_queries:
                    if track_found:
                        break
                        
                    try:
                        results = sp.search(q=query, type='track', limit=10)
                        
                        if results and results.get('tracks') and results['tracks'].get('items'):
                            # Find best match
                            for track in results['tracks']['items']:
                                if not track:
                                    continue
                                    
                                # Check if artist name matches (case insensitive)
                                artist_match = any(
                                    artist.lower() in track_artist['name'].lower() or 
                                    track_artist['name'].lower() in artist.lower()
                                    for track_artist in track.get('artists', [])
                                )
                                
                                # Also check for exact song title match
                                song_match = (
                                    song.lower() in track['name'].lower() or
                                    track['name'].lower() in song.lower()
                                )
                                
                                if artist_match or song_match:
                                    track_uris.append(track['uri'])
                                    found_tracks.append({
                                        'name': track['name'],
                                        'artist': track['artists'][0]['name'] if track.get('artists') else 'Unknown',
                                        'album': track.get('album', {}).get('name', 'Unknown'),
                                        'image': track.get('album', {}).get('images', [{}])[0].get('url') if track.get('album', {}).get('images') else None,
                                        'uri': track['uri'],
                                        'preview_url': track.get('preview_url'),
                                        'external_url': track.get('external_urls', {}).get('spotify')
                                    })
                                    track_found = True
                                    break
                    except Exception as search_error:
                        print(f"Search error for {song}: {search_error}")
                        continue
                
                if not track_found:
                    not_found.append(f"{artist} - {song}")
                    
            except Exception as e:
                print(f"Error processing {artist} - {song}: {e}")
                not_found.append(f"{artist} - {song}")
        
        print(f"Found {len(track_uris)} tracks out of {len(playlist_data)} requested")
        
        # Add tracks to playlist in smaller batches
        if track_uris:
            batch_size = 25  # Reduced batch size for better reliability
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
    try:
        code = request.args.get('code')
        if not code:
            flash('Authorization failed', 'error')
            return redirect(url_for('index'))
            
        token_info = sp_oauth.get_access_token(code)
        session['token_info'] = token_info
        return redirect(url_for('dashboard'))
    except Exception as e:
        flash(f'Login failed: {str(e)}', 'error')
        return redirect(url_for('index'))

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
        
        track_ids = [track['id'] for track in top_tracks[:30] if track.get('id')]  # Limit to 30 tracks
        if not track_ids:
            return {}
            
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
        if not data:
            return jsonify({'error': 'No data provided'}), 400
            
        mood_description = data.get('mood_description', '').strip()
        num_songs = int(data.get('num_songs', 20))
        
        if not mood_description:
            return jsonify({'error': 'Mood description is required'}), 400
            
        if num_songs < 1 or num_songs > 50:
            return jsonify({'error': 'Number of songs must be between 1 and 50'}), 400
        
        print(f"Generating playlist for mood: {mood_description}, songs: {num_songs}")
        
        # Generate playlist with Gemini AI
        playlist_data = generate_playlist_with_gemini(mood_description, num_songs)
        
        print(f"Generated {len(playlist_data)} songs")
        
        if not playlist_data:
            return jsonify({'error': 'Unable to generate playlist. Please check your internet connection and try again.'}), 500
        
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
        print(f"Error in create_playlist: {e}")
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

@app.route('/list_models')
def list_models():
    """List available Gemini models"""
    try:
        models = []
        for model in genai.list_models():
            if 'generateContent' in model.supported_generation_methods:
                models.append(model.name)
        return jsonify({'models': models})
    except Exception as e:
        return jsonify({'error': str(e)})

@app.route('/collect_data')
def collect_data():
    """Collect comprehensive user data for model training"""
    sp = get_spotify_client()
    if not sp:
        return redirect(url_for('login'))
    
    try:
        print("🎵 Starting data collection...")
        collector = SpotifyDataCollector(sp)
        
        # Collect basic data without audio features
        collector.user_data = {
            'profile': collector._get_user_profile(),
            'top_tracks_short': collector._get_top_tracks('short_term', 50),
            'top_tracks_medium': collector._get_top_tracks('medium_term', 50),
            'top_tracks_long': collector._get_top_tracks('long_term', 50),
            'top_artists_short': collector._get_top_artists('short_term', 50),
            'top_artists_medium': collector._get_top_artists('medium_term', 50),
            'top_artists_long': collector._get_top_artists('long_term', 50),
            'recent_tracks': collector._get_recent_tracks()[:100],  # Limit for faster processing
            'saved_tracks': collector._get_saved_tracks()[:100],   # Limit for faster processing
        }
        
        filename = collector.save_data()
        
        print(f"📊 Data collected successfully")
        
        # Train simple preference model
        model = SimpleUserPreferenceModel(filename)
        preferences = model.analyze_preferences()
        model.save_model()
        
        print(f"🤖 Simple model trained successfully")
        
        return jsonify({
            'success': True,
            'message': 'Data collected and model trained successfully',
            'data_summary': {
                'total_tracks': len(collector.user_data.get('top_tracks_short', [])) + 
                               len(collector.user_data.get('top_tracks_medium', [])) + 
                               len(collector.user_data.get('top_tracks_long', [])),
                'recent_tracks': len(collector.user_data.get('recent_tracks', [])),
                'saved_tracks': len(collector.user_data.get('saved_tracks', [])),
                'top_genres': len(preferences.get('genres', {}).get('top_genres', [])),
                'favorite_artists': len(preferences.get('artists', {}).get('favorite_artists', [])),
                'dominant_mood': preferences.get('track_features', {}).get('dominant_mood', 'neutral')
            }
        })
        
    except Exception as e:
        print(f"Error in data collection: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': f'Data collection failed: {str(e)}'}), 500

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

if __name__ == '__main__':
    app.run(debug=True, port=5000)

# Moodify Algorithm Optimization v1.0
