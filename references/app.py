from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import yt_dlp
import os
import re
import json
import subprocess
import sys
from datetime import datetime
import requests
from bs4 import BeautifulSoup

app = Flask(__name__)
CORS(app)  # Enable CORS for all routes

def check_ffmpeg():
    """Check if FFmpeg is available"""
    try:
        result = subprocess.run(['ffmpeg', '-version'], 
                              stdout=subprocess.PIPE, 
                              stderr=subprocess.PIPE, 
                              check=True)
        return True
    except (subprocess.CalledProcessError, FileNotFoundError):
        return False

def extract_reddit_comments_api(url, filename_prefix, save_path, timestamp):
    """Extract using Reddit JSON API"""
    try:
        print(f"🔍 Trying Reddit JSON API: {url}")
        
        # Convert URL to JSON API format
        if url.endswith('/'):
            json_url = url.rstrip('/') + '.json'
        else:
            json_url = url + '.json'
        
        headers = {
            'User-Agent': 'RedditCommentExtractor/1.0'
        }
        
        response = requests.get(json_url, headers=headers, timeout=30)
        response.raise_for_status()
        
        data = response.json()
        
        # Extract post info
        post_data = data[0]['data']['children'][0]['data']
        post_title = post_data.get('title', 'Unknown Title')
        post_author = post_data.get('author', 'Unknown Author')
        
        # Extract comments
        comments_data = data[1]['data']['children'] if len(data) > 1 else []
        
        # Create the comment text file
        comment_text_file = os.path.join(save_path, f'{filename_prefix}_{timestamp}_comments.txt')
        
        with open(comment_text_file, 'w', encoding='utf-8') as f:
            # Write header
            f.write("=" * 80 + "\n")
            f.write(f"REDDIT COMMENTS EXPORT\n")
            f.write(f"Post Title: {post_title}\n")
            f.write(f"Posted by: {post_author}\n")
            f.write(f"URL: {url}\n")
            f.write(f"Extracted: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write("=" * 80 + "\n\n")
            
            if comments_data:
                def extract_comment_text(comment_data, level=0):
                    if comment_data.get('kind') != 't1':  # Not a comment
                        return []
                    
                    data = comment_data.get('data', {})
                    author = data.get('author', '[deleted]')
                    body = data.get('body', '[deleted]')
                    score = data.get('score', 0)
                    
                    indent = "  " * level
                    comment_lines = []
                    
                    if body != '[deleted]' and body.strip():
                        comment_lines.append(f"{indent}Author: {author} (Score: {score})")
                        comment_lines.append(f"{indent}{body}")
                        comment_lines.append("")
                    
                    # Process replies
                    replies = data.get('replies', {})
                    if isinstance(replies, dict) and 'data' in replies:
                        for reply in replies['data'].get('children', []):
                            comment_lines.extend(extract_comment_text(reply, level + 1))
                    
                    return comment_lines
                
                all_comment_lines = []
                for comment in comments_data:
                    all_comment_lines.extend(extract_comment_text(comment))
                
                if all_comment_lines:
                    f.write("COMMENTS:\n")
                    f.write("-" * 80 + "\n\n")
                    f.write('\n'.join(all_comment_lines))
                    f.write(f"\n\nTotal comments processed: {len(comments_data)}\n")
                else:
                    f.write("No readable comments found.\n")
            else:
                f.write("No comments found in this post.\n")
        
        print(f"✅ Comments saved to: {comment_text_file}")
        return True, f"{filename_prefix}_{timestamp}_comments.txt"
        
    except Exception as e:
        error_msg = f"JSON API extraction failed: {str(e)}"
        print(f"❌ {error_msg}")
        return False, error_msg

def extract_reddit_comments_html(url, filename_prefix, save_path, timestamp):
    """Fallback: Extract Reddit comments directly from HTML"""
    try:
        print(f"🔍 Extracting Reddit comments from HTML: {url}")
        
        # Ensure URL format
        if not url.endswith('/'):
            url = url + '/'
            
        # Set headers to mimic a real browser
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
        }
        
        print(f"📥 Fetching Reddit page: {url}")
        response = requests.get(url, headers=headers, timeout=30)
        response.raise_for_status()
        
        # Parse HTML
        soup = BeautifulSoup(response.content, 'html.parser')
        
        # Get post title
        post_title = "Unknown Title"
        title_element = soup.find('h1') or soup.find('title')
        if title_element:
            post_title = title_element.get_text().strip()
            post_title = re.sub(r' : r/\w+', '', post_title)
            post_title = re.sub(r' - Reddit$', '', post_title)
        
        # Extract all text content (like manual copy-paste)
        # Remove script and style elements
        for script in soup(["script", "style"]):
            script.decompose()
        
        # Get text content
        text_content = soup.get_text()
        
        # Clean up the text
        lines = text_content.split('\n')
        cleaned_lines = []
        
        for line in lines:
            line = line.strip()
            # Skip empty lines and navigation elements
            if len(line) > 3 and not line.lower().startswith(('reddit', 'sort by', 'view all', 'log in', 'sign up')):
                cleaned_lines.append(line)
        
        # Create the comment text file
        comment_text_file = os.path.join(save_path, f'{filename_prefix}_{timestamp}_comments.txt')
        
        with open(comment_text_file, 'w', encoding='utf-8') as f:
            # Write header
            f.write("=" * 80 + "\n")
            f.write(f"REDDIT CONTENT EXPORT (HTML)\n")
            f.write(f"Post Title: {post_title}\n")
            f.write(f"URL: {url}\n")
            f.write(f"Extracted: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write("=" * 80 + "\n\n")
            
            if cleaned_lines:
                f.write("EXTRACTED CONTENT (like copy-paste):\n")
                f.write("-" * 80 + "\n\n")
                f.write('\n'.join(cleaned_lines))
            else:
                f.write("No content could be extracted from this page.\n")
        
        print(f"✅ Content saved to: {comment_text_file}")
        return True, f"{filename_prefix}_{timestamp}_comments.txt"
        
    except Exception as e:
        error_msg = f"HTML extraction failed: {str(e)}"
        print(f"❌ {error_msg}")
        return False, error_msg

def extract_and_save_comments(url, filename_prefix, save_path, timestamp):
    """Extract Reddit comments - tries JSON API first, then HTML"""
    try:
        # Only process Reddit URLs for comments
        if 'reddit.com' not in url:
            print("Comment extraction only supported for Reddit URLs")
            return False, "Comment extraction only supported for Reddit URLs"

        print(f"🔍 Extracting Reddit comments: {url}")

        # Try JSON API first (cleaner data)
        success, result = extract_reddit_comments_api(url, filename_prefix, save_path, timestamp)
        if success:
            return success, result

        print("🔄 JSON API failed, trying HTML extraction...")

        # Fallback to HTML scraping (like manual copy-paste)
        success, result = extract_reddit_comments_html(url, filename_prefix, save_path, timestamp)
        return success, result

    except Exception as e:
        error_msg = f"Failed to extract comments: {str(e)}"
        print(f"❌ {error_msg}")
        return False, error_msg

def extract_and_save_transcript(url, filename_prefix, save_path, timestamp):
    """Extract video transcript/subtitles and save as plain text"""
    try:
        print(f"📝 Extracting transcript: {url}")

        # Configure yt-dlp for transcript extraction
        ydl_opts = {
            'writesubtitles': True,
            'writeautomaticsub': True,
            'subtitleslangs': ['en'],
            'skip_download': True,
            'subtitlesformat': 'vtt',
            'quiet': True,
            'no_warnings': True,
        }

        transcript_lines = []
        video_title = "Unknown"

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            video_title = info.get('title', 'Unknown')

            # Try to get English subtitles
            subtitles = info.get('subtitles', {})
            automatic_captions = info.get('automatic_captions', {})

            subtitle_data = None
            subtitle_source = None

            # Prefer manual subtitles over auto-generated
            if 'en' in subtitles and subtitles['en']:
                subtitle_data = subtitles['en'][0]
                subtitle_source = "Manual Subtitles"
            elif 'en' in automatic_captions and automatic_captions['en']:
                subtitle_data = automatic_captions['en'][0]
                subtitle_source = "Auto-Generated"

            if not subtitle_data:
                print("⚠️ No English transcript available for this video")
                return False, "No English transcript available"

            # Download the subtitle file
            subtitle_url = subtitle_data.get('url')
            if subtitle_url:
                print(f"📥 Downloading transcript from: {subtitle_source}")
                response = requests.get(subtitle_url, timeout=30)
                response.raise_for_status()

                vtt_content = response.text

                # Check if this is an M3U8 playlist (segmented subtitles)
                if vtt_content.strip().startswith('#EXTM3U'):
                    print("📦 Detected segmented subtitles (M3U8), downloading all segments...")

                    # Parse M3U8 to get segment URLs
                    base_url = subtitle_url.rsplit('/', 1)[0] + '/'
                    segment_urls = []

                    for line in vtt_content.split('\n'):
                        line = line.strip()
                        # Find segment files (usually .vtt files)
                        if line and not line.startswith('#') and (line.endswith('.vtt') or 'segment' in line):
                            # Construct full URL
                            if line.startswith('http'):
                                segment_urls.append(line)
                            else:
                                segment_urls.append(base_url + line)

                    print(f"📥 Found {len(segment_urls)} subtitle segments, downloading...")

                    # Download and parse each segment
                    for i, segment_url in enumerate(segment_urls):
                        try:
                            print(f"  → Segment {i+1}/{len(segment_urls)}")
                            seg_response = requests.get(segment_url, timeout=30)
                            seg_response.raise_for_status()

                            # Parse this segment's VTT content
                            for line in seg_response.text.split('\n'):
                                line = line.strip()
                                # Skip VTT headers, timestamps, and empty lines
                                if (line and
                                    not line.startswith('WEBVTT') and
                                    not line.startswith('Kind:') and
                                    not line.startswith('Language:') and
                                    not '-->' in line and
                                    not line.isdigit() and
                                    not line.startswith('NOTE')):
                                    # Clean up VTT tags
                                    clean_line = re.sub(r'<[^>]+>', '', line)
                                    if clean_line and clean_line not in transcript_lines:
                                        transcript_lines.append(clean_line)
                        except Exception as seg_error:
                            print(f"  ⚠️ Failed to download segment {i+1}: {seg_error}")
                            continue

                    print(f"✅ Successfully processed {len(segment_urls)} segments")

                else:
                    # Single VTT file - parse it directly
                    for line in vtt_content.split('\n'):
                        line = line.strip()
                        # Skip VTT headers, timestamps, and empty lines
                        if (line and
                            not line.startswith('WEBVTT') and
                            not line.startswith('Kind:') and
                            not line.startswith('Language:') and
                            not '-->' in line and
                            not line.isdigit() and
                            not line.startswith('NOTE')):
                            # Clean up VTT tags
                            clean_line = re.sub(r'<[^>]+>', '', line)
                            if clean_line:
                                transcript_lines.append(clean_line)

        # Save transcript to file
        transcript_file = os.path.join(save_path, f'{filename_prefix}_{timestamp}_transcript.txt')

        with open(transcript_file, 'w', encoding='utf-8') as f:
            # Write header
            f.write("=" * 80 + "\n")
            f.write(f"VIDEO TRANSCRIPT\n")
            f.write(f"Title: {video_title}\n")
            f.write(f"URL: {url}\n")
            f.write(f"Source: {subtitle_source}\n")
            f.write(f"Extracted: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write("=" * 80 + "\n\n")

            if transcript_lines:
                f.write('\n'.join(transcript_lines))
                f.write(f"\n\n--- End of Transcript ---\n")
            else:
                f.write("No transcript text could be extracted.\n")

        print(f"✅ Transcript saved to: {transcript_file}")
        return True, f"{filename_prefix}_{timestamp}_transcript.txt"

    except Exception as e:
        error_msg = f"Transcript extraction failed: {str(e)}"
        print(f"❌ {error_msg}")
        return False, error_msg

def get_smart_format(url):
    """Get the best format string based on the URL platform"""
    if 'reddit.com' in url or 'v.redd.it' in url:
        return 'best'
    elif 'youtube.com' in url or 'youtu.be' in url:
        return 'best[height<=1080]+bestaudio/best[height<=720]+bestaudio/best'
    else:
        return 'best'

def download_specific_format(url, filename_prefix, save_path, format_id, combo_format, download_comments=False, download_transcript=True):
    """Download with user-specified format"""
    try:
        # Create save directory if it doesn't exist
        os.makedirs(save_path, exist_ok=True)

        # Clean filename prefix (remove invalid characters)
        filename_prefix = re.sub(r'[<>:"/\\|?*]', '_', filename_prefix)

        # Add timestamp to make filename unique
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        # Detect platform
        if 'reddit.com' in url or 'v.redd.it' in url:
            platform = 'Reddit'
        elif 'youtube.com' in url or 'youtu.be' in url:
            platform = 'YouTube'
        else:
            platform = 'Generic'

        print(f"Specific format download from {platform}: {url}")
        print(f"Requested format_id: '{format_id}', combo_format: '{combo_format}'")
        print(f"Download comments: {download_comments}, Download transcript: {download_transcript}")

        # Extract comments first if requested (Reddit only)
        comments_saved = False
        comment_filename = None
        if download_comments and platform == 'Reddit':
            print("🔍 Extracting comments before video download...")
            comments_saved, comment_result = extract_and_save_comments(url, filename_prefix, save_path, timestamp)
            if comments_saved:
                comment_filename = comment_result
                print(f"✅ Comments extracted: {comment_filename}")
            else:
                print(f"⚠️ Comment extraction failed: {comment_result}")

        # Extract transcript if requested
        transcript_saved = False
        transcript_filename = None
        if download_transcript:
            print("📝 Extracting transcript...")
            transcript_saved, transcript_result = extract_and_save_transcript(url, filename_prefix, save_path, timestamp)
            if transcript_saved:
                transcript_filename = transcript_result
                print(f"✅ Transcript extracted: {transcript_filename}")
            else:
                print(f"⚠️ Transcript extraction failed: {transcript_result}")
        
        # Determine the actual format string to use
        if combo_format:
            format_string = combo_format
            is_audio_only = False
        elif format_id.startswith('audio_'):
            format_string = 'bestaudio/best'
            is_audio_only = True
        else:
            format_string = format_id
            is_audio_only = False
        
        print(f"Using format string: '{format_string}', is_audio_only: {is_audio_only}")
        
        # Configure yt-dlp options
        ydl_opts = {
            'outtmpl': os.path.join(save_path, f'{filename_prefix}_{timestamp}_%(title)s.%(ext)s'),
            'format': format_string,
            'noplaylist': True,
            'ignoreerrors': False,
            'no_warnings': False,
        }
        
        # Special handling for audio-only downloads
        if format_id.startswith('audio_') or 'audio' in format_id.lower():
            ydl_opts['postprocessors'] = [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': 'mp3',
                'preferredquality': '192',
            }]
            is_audio_only = True
        
        # Add platform-specific options
        if platform == 'Reddit':
            ydl_opts.update({
                'extractorwait': 5,
                'retries': 3,
            })
        
        # Download the video
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)
                video_title = info.get('title', 'Unknown')
                duration = info.get('duration', 0)
                
                print(f"🎬 Video: '{video_title}' - attempting download with specific format")
                ydl.download([url])
                print(f"✅ Download successful with format: '{format_string}'")
                
        except yt_dlp.utils.DownloadError as e:
            error_msg = str(e)
            print(f"❌ Specific format failed: {error_msg}")
            
            if 'Requested format is not available' in error_msg:
                print("🔄 Trying fallback format...")
                if platform == 'Reddit':
                    fallback_format = 'bestaudio/best' if is_audio_only else 'bestvideo+bestaudio/best'
                else:
                    fallback_format = 'bestaudio' if is_audio_only else 'best'
                
                ydl_opts['format'] = fallback_format
                with yt_dlp.YoutubeDL(ydl_opts) as ydl_fallback:
                    ydl_fallback.download([url])
                
                format_string = fallback_format + " (fallback)"
            else:
                raise e
        
        # Find the downloaded file
        downloaded_files = []
        for file in os.listdir(save_path):
            if file.startswith(f'{filename_prefix}_{timestamp}') and not file.endswith('_comments.txt'):
                downloaded_files.append(file)
        
        if downloaded_files:
            actual_filename = downloaded_files[0]
        else:
            safe_title = re.sub(r'[<>:"/\\|?*]', '_', video_title)[:50]
            actual_filename = f'{filename_prefix}_{timestamp}_{safe_title}.mp4'
        
        return {
            'success': True,
            'message': f'Successfully downloaded: {video_title}',
            'filename': actual_filename,
            'duration': f'{duration//60}:{duration%60:02d}' if duration else 'Unknown',
            'save_path': save_path,
            'platform': platform,
            'has_audio': 'audio_only' if is_audio_only else True,
            'format_used': format_string,
            'format_id': format_id,
            'comments_saved': comments_saved,
            'comment_filename': comment_filename,
            'transcript_saved': transcript_saved,
            'transcript_filename': transcript_filename
        }
        
    except Exception as e:
        error_msg = str(e)
        print(f"💥 Specific format download failed: {error_msg}")
        return {
            'success': False, 
            'error': f'Download failed: {error_msg}'
        }

def download_video_smart(url, filename_prefix, save_path, use_smart_format=True, download_comments=False, download_transcript=True):
    """Unified download function with smart format detection"""
    try:
        # Create save directory if it doesn't exist
        os.makedirs(save_path, exist_ok=True)

        # Clean filename prefix (remove invalid characters)
        filename_prefix = re.sub(r'[<>:"/\\|?*]', '_', filename_prefix)

        # Add timestamp to make filename unique
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        # Detect platform and prepare URL
        original_url = url
        if 'reddit.com' in url or 'v.redd.it' in url:
            platform = 'Reddit'
            if '/comments/' in url and not url.endswith('/'):
                url = url.rstrip('/') + '/'
        elif 'youtube.com' in url or 'youtu.be' in url:
            platform = 'YouTube'
        else:
            platform = 'Generic'

        print(f"Smart downloading from {platform}: {original_url}")
        if url != original_url:
            print(f"Modified URL: {url}")
        print(f"Download comments: {download_comments}, Download transcript: {download_transcript}")

        # Extract comments first if requested (Reddit only)
        comments_saved = False
        comment_filename = None
        if download_comments and platform == 'Reddit':
            print("🔍 Extracting comments before video download...")
            comments_saved, comment_result = extract_and_save_comments(url, filename_prefix, save_path, timestamp)
            if comments_saved:
                comment_filename = comment_result
                print(f"✅ Comments extracted: {comment_filename}")
            else:
                print(f"⚠️ Comment extraction failed: {comment_result}")

        # Extract transcript if requested
        transcript_saved = False
        transcript_filename = None
        if download_transcript:
            print("📝 Extracting transcript...")
            transcript_saved, transcript_result = extract_and_save_transcript(url, filename_prefix, save_path, timestamp)
            if transcript_saved:
                transcript_filename = transcript_result
                print(f"✅ Transcript extracted: {transcript_filename}")
            else:
                print(f"⚠️ Transcript extraction failed: {transcript_result}")
        
        # Configure yt-dlp options
        base_ydl_opts = {
            'outtmpl': os.path.join(save_path, f'{filename_prefix}_{timestamp}_%(title)s.%(ext)s'),
            'noplaylist': True,
            'ignoreerrors': False,
            'no_warnings': False,
        }
        
        # Platform-specific options
        if platform == 'Reddit':
            base_ydl_opts.update({
                'extractorwait': 5,
                'retries': 3,
            })
        
        # Define format attempts based on platform
        if platform == 'Reddit':
            format_attempts = [
                'bestvideo+bestaudio/best',
                'best[height<=720]',
                'best[height<=480]',
                'best',
                'worst',
            ]
        elif platform == 'YouTube':
            if use_smart_format:
                format_attempts = [
                    'best[height<=1080]+bestaudio/best[height<=720]+bestaudio/best',
                    'best[height<=720]+bestaudio/best',
                    'best',
                    'worst',
                ]
            else:
                format_attempts = ['best', 'worst']
        else:
            format_attempts = ['best', 'worst']
        
        # Try to get video info first
        video_title = 'Unknown'
        duration = 0
        try:
            info_opts = base_ydl_opts.copy()
            info_opts['quiet'] = True
            
            with yt_dlp.YoutubeDL(info_opts) as ydl:
                info = ydl.extract_info(url, download=False)
                video_title = info.get('title', 'Unknown')
                duration = info.get('duration', 0)
                
        except Exception as e:
            print(f"Could not get video info: {e}")
        
        # Actually download with progressive fallback
        download_success = False
        last_error = None
        successful_format = None
        
        for i, attempt_format in enumerate(format_attempts):
            if download_success:
                break
                
            try:
                print(f"--- Attempt {i+1}/{len(format_attempts)}: format '{attempt_format}' ---")
                
                ydl_opts = base_ydl_opts.copy()
                ydl_opts['format'] = attempt_format
                
                with yt_dlp.YoutubeDL(ydl_opts) as ydl_attempt:
                    ydl_attempt.download([url])
                
                download_success = True
                successful_format = attempt_format
                print(f"✅ SUCCESS! Downloaded with format: '{attempt_format}'")
                break
                
            except yt_dlp.utils.DownloadError as e:
                error_msg = str(e)
                print(f"❌ Format '{attempt_format}' failed: {error_msg}")
                last_error = error_msg
                continue
                
            except Exception as e:
                error_msg = str(e)
                print(f"❌ Unexpected error with format '{attempt_format}': {error_msg}")
                last_error = error_msg
                continue
        
        if not download_success:
            tried_formats = ', '.join(format_attempts)
            raise Exception(f"All format attempts failed for {platform} video. Tried: {tried_formats}. Last error: {last_error}")
        
        # Find the downloaded file
        downloaded_files = []
        try:
            for file in os.listdir(save_path):
                if file.startswith(f'{filename_prefix}_{timestamp}') and not file.endswith('_comments.txt'):
                    downloaded_files.append(file)
        except Exception as e:
            print(f"Error listing download directory: {e}")
        
        if downloaded_files:
            actual_filename = downloaded_files[0]
        else:
            safe_title = re.sub(r'[<>:"/\\|?*]', '_', video_title)[:50]
            actual_filename = f'{filename_prefix}_{timestamp}_{safe_title}.mp4'
        
        return {
            'success': True,
            'message': f'Successfully downloaded: {video_title}',
            'filename': actual_filename,
            'duration': f'{duration//60}:{duration%60:02d}' if duration else 'Unknown',
            'save_path': save_path,
            'platform': platform,
            'has_audio': True,
            'format_used': successful_format,
            'comments_saved': comments_saved,
            'comment_filename': comment_filename,
            'transcript_saved': transcript_saved,
            'transcript_filename': transcript_filename
        }
        
    except Exception as e:
        error_msg = str(e)
        print(f"💥 COMPLETE DOWNLOAD FAILURE: {error_msg}")
        
        if 'No video formats found' in error_msg:
            helpful_msg = "This URL doesn't contain a video, or the video is not accessible."
        elif 'Unsupported URL' in error_msg:
            helpful_msg = "This URL is not supported. Try copying the direct Reddit post URL."
        elif 'HTTP Error 403' in error_msg:
            helpful_msg = "Access forbidden - the video might be private or region-restricted."
        elif 'HTTP Error 404' in error_msg:
            helpful_msg = "Video not found - it might have been deleted."
        else:
            helpful_msg = error_msg
        
        return {
            'success': False, 
            'error': helpful_msg
        }

# Serve the HTML file
@app.route('/')
def index():
    return send_from_directory('.', 'index.html')

@app.route('/api/status', methods=['GET'])
def status():
    """Simple status check endpoint"""
    return jsonify({
        'success': True,
        'message': 'Video Downloader API with Transcripts and Comments is running',
        'endpoints': ['/api/download', '/api/smart-download', '/api/formats', '/api/info'],
        'features': ['video_download', 'video_transcripts', 'reddit_comments_simple', 'batch_processing']
    })

@app.route('/api/download', methods=['POST'])
def download_video():
    try:
        data = request.json
        url = data.get('url', '').strip()
        filename_prefix = data.get('filename', 'video').strip()
        save_path = data.get('savePath', './downloads').strip()
        format_id = data.get('format_id', 'best_combined').strip()
        combo_format = data.get('combo_format', '')
        download_comments = data.get('downloadComments', False)
        download_transcript = data.get('downloadTranscript', True)

        if not url:
            return jsonify({'success': False, 'error': 'URL is required'})

        if not filename_prefix:
            return jsonify({'success': False, 'error': 'Filename prefix is required'})

        print(f"Download request: format_id='{format_id}', combo_format='{combo_format}', comments={download_comments}, transcript={download_transcript}")

        # Handle specific format selection vs smart download
        if format_id in ['best_combined', 'simple_best'] or not format_id:
            result = download_video_smart(url, filename_prefix, save_path, use_smart_format=True, download_comments=download_comments, download_transcript=download_transcript)
        else:
            result = download_specific_format(url, filename_prefix, save_path, format_id, combo_format, download_comments, download_transcript)

        return jsonify(result)

    except Exception as e:
        return jsonify({'success': False, 'error': f'An unexpected error occurred: {str(e)}'})

@app.route('/api/smart-download', methods=['POST'])
def smart_download():
    """Smart download endpoint for turbo mode"""
    try:
        data = request.json
        url = data.get('url', '').strip()
        filename_prefix = data.get('filename', 'video').strip()
        save_path = data.get('savePath', './downloads').strip()
        download_comments = data.get('downloadComments', False)
        download_transcript = data.get('downloadTranscript', True)

        if not url:
            return jsonify({'success': False, 'error': 'URL is required'})

        if not filename_prefix:
            return jsonify({'success': False, 'error': 'Filename prefix is required'})

        print(f"Smart download request: comments={download_comments}, transcript={download_transcript}")

        result = download_video_smart(url, filename_prefix, save_path, use_smart_format=True, download_comments=download_comments, download_transcript=download_transcript)
        return jsonify(result)

    except Exception as e:
        return jsonify({'success': False, 'error': f'Smart download failed: {str(e)}'})

@app.route('/api/info', methods=['POST'])
def get_video_info():
    """Get video information without downloading"""
    try:
        data = request.json
        url = data.get('url', '').strip()
        
        if not url:
            return jsonify({'success': False, 'error': 'URL is required'})
        
        ydl_opts = {
            'quiet': True,
            'no_warnings': True,
        }
        
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            
            return jsonify({
                'success': True,
                'title': info.get('title', 'Unknown'),
                'duration': info.get('duration', 0),
                'uploader': info.get('uploader', 'Unknown'),
                'view_count': info.get('view_count', 0),
                'description': info.get('description', '')[:200] + '...' if info.get('description') else '',
                'platform': 'Reddit' if 'reddit.com' in url else 'YouTube' if 'youtube.com' in url or 'youtu.be' in url else 'Unknown'
            })
            
    except Exception as e:
        return jsonify({'success': False, 'error': f'Could not get video info: {str(e)}'})

@app.route('/api/formats', methods=['POST'])
def get_available_formats():
    """Get available video formats for a specific URL"""
    try:
        data = request.json
        url = data.get('url', '').strip()
        
        if not url:
            return jsonify({'success': False, 'error': 'URL is required'})
        
        ydl_opts = {
            'quiet': True,
            'no_warnings': True,
        }
        
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            formats = info.get('formats', [])
            
            # Process and organize formats
            video_audio_formats = []
            video_only_formats = []
            audio_only_formats = []
            
            seen_qualities = set()
            
            for f in formats:
                ext = f.get('ext', 'unknown')
                vcodec = f.get('vcodec', 'none')
                acodec = f.get('acodec', 'none')
                height = f.get('height')
                width = f.get('width')
                fps = f.get('fps')
                filesize = f.get('filesize')
                format_id = f.get('format_id', 'unknown')
                
                # Create readable filesize
                size_text = "Unknown size"
                if filesize:
                    if filesize > 1024*1024*1024:
                        size_text = f"{filesize/(1024*1024*1024):.1f} GB"
                    elif filesize > 1024*1024:
                        size_text = f"{filesize/(1024*1024):.1f} MB"
                    else:
                        size_text = f"{filesize/1024:.1f} KB"
                
                # Formats with both video and audio
                if vcodec != 'none' and acodec != 'none' and height:
                    quality_key = f"{height}p_audio"
                    if quality_key not in seen_qualities:
                        seen_qualities.add(quality_key)
                        
                        fps_text = f" {fps}fps" if fps else ""
                        video_audio_formats.append({
                            'format_id': format_id,
                            'quality': f"{height}p",
                            'resolution': f"{width}x{height}" if width else f"?x{height}",
                            'ext': ext,
                            'fps': fps,
                            'filesize': filesize,
                            'size_text': size_text,
                            'description': f"🎬 {height}p{fps_text} with Audio ({ext.upper()}) - {size_text}",
                            'type': 'video_audio',
                            'has_audio': True,
                            'exact_format': format_id
                        })
                
                # Video-only formats
                elif vcodec != 'none' and acodec == 'none' and height:
                    quality_key = f"{height}p_video"
                    if quality_key not in seen_qualities:
                        seen_qualities.add(quality_key)
                        
                        fps_text = f" {fps}fps" if fps else ""
                        video_only_formats.append({
                            'format_id': format_id,
                            'quality': f"{height}p",
                            'resolution': f"{width}x{height}" if width else f"?x{height}",
                            'ext': ext,
                            'fps': fps,
                            'filesize': filesize,
                            'size_text': size_text,
                            'description': f"📺 {height}p{fps_text} + Best Audio ({ext.upper()}) - {size_text}",
                            'type': 'video_plus_audio',
                            'has_audio': False,
                            'combo_format': f"{format_id}+bestaudio",
                            'exact_format': format_id
                        })
                
                # Audio-only formats
                elif acodec != 'none' and vcodec == 'none':
                    abr = f.get('abr', 0)
                    if abr:
                        audio_only_formats.append({
                            'format_id': f"audio_{format_id}",
                            'quality': f"audio_{abr}k",
                            'bitrate': abr,
                            'ext': ext,
                            'filesize': filesize,
                            'size_text': size_text,
                            'description': f"🎵 Audio Only {abr}kbps ({ext.upper()}) - {size_text}",
                            'type': 'audio',
                            'has_audio': True,
                            'exact_format': format_id
                        })
            
            # Sort formats
            video_audio_formats.sort(key=lambda x: int(x.get('quality', '0p')[:-1]), reverse=True)
            video_only_formats.sort(key=lambda x: int(x.get('quality', '0p')[:-1]), reverse=True)
            audio_only_formats.sort(key=lambda x: x.get('bitrate', 0), reverse=True)
            
            # Combine formats
            all_formats = video_audio_formats + video_only_formats + audio_only_formats[:3]
            
            # Add "best" options at the beginning
            final_formats = [
                {
                    'format_id': 'best_combined',
                    'quality': 'best',
                    'description': '🏆 Best Quality (Smart Detection)',
                    'type': 'auto',
                    'combo_format': get_smart_format(url)
                },
                {
                    'format_id': 'simple_best', 
                    'quality': 'best',
                    'description': '⭐ Simple Best (Most Compatible)',
                    'type': 'auto',
                    'combo_format': 'best'
                }
            ] + all_formats
            
            # Mark audio-only formats
            for fmt in final_formats:
                if fmt.get('type') == 'audio' or 'audio' in fmt.get('format_id', '').lower():
                    fmt['is_audio_only'] = True
                else:
                    fmt['is_audio_only'] = False
            
            return jsonify({
                'success': True,
                'formats': final_formats,
                'title': info.get('title', 'Unknown'),
                'duration': info.get('duration', 0),
                'platform': 'Reddit' if 'reddit.com' in url else 'YouTube' if 'youtube.com' in url or 'youtu.be' in url else 'Unknown'
            })
            
    except Exception as e:
        return jsonify({'success': False, 'error': f'Could not get formats: {str(e)}'})

if __name__ == '__main__':
    # Create downloads folder if it doesn't exist
    os.makedirs('./downloads', exist_ok=True)
    
    print("🎥 Enhanced Video Downloader Server Starting...")
    print("📁 Default download folder: ./downloads")
    print("💬 Reddit comment extraction: ENABLED")
    print("📝 Video transcript extraction: ENABLED (default: ON, English)")

    # Check FFmpeg availability
    if check_ffmpeg():
        print("✅ FFmpeg detected - Video+Audio merging available")
    else:
        print("⚠️  FFmpeg not found - Some video+audio combinations may not work")
        print("   Install FFmpeg for best results:")
        print("   • Windows: Download from ffmpeg.org")
        print("   • Mac: brew install ffmpeg")
        print("   • Linux: sudo apt install ffmpeg")

    print("🌐 Access the app at: http://localhost:5000")
    print("📡 API endpoints available:")
    print("   • /api/status (status check)")
    print("   • /api/smart-download (turbo mode with transcripts & comments)")
    print("   • /api/download (single downloads with transcripts & comments)")
    print("   • /api/formats (format detection)")
    print("   • /api/info (video information)")
    print("⚠️  Press Ctrl+C to stop the server")
    print()
    
    app.run(debug=True, host='0.0.0.0', port=5000)