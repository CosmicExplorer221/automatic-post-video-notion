"""
Reddit Media Downloader
Downloads videos/images from Reddit and extracts comments.
Preserves: JSON API + HTML fallback, URL normalization, User-Agent headers, timestamp filenames.
"""

import os
import re
import json
import subprocess
from datetime import datetime
from typing import Dict, Tuple, Optional
import requests
from bs4 import BeautifulSoup
import yt_dlp


class RedditDownloader:
    """Downloads Reddit videos/images and extracts comments"""

    def __init__(self, download_path: str = './downloads'):
        """
        Initialize RedditDownloader

        Args:
            download_path: Base directory for downloads
        """
        self.download_path = download_path
        os.makedirs(self.download_path, exist_ok=True)

    @staticmethod
    def check_ffmpeg() -> bool:
        """Check if FFmpeg is available for audio merging"""
        try:
            subprocess.run(
                ['ffmpeg', '-version'],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=True
            )
            return True
        except (subprocess.CalledProcessError, FileNotFoundError):
            return False

    def download(
        self,
        url: str,
        filename_prefix: str = 'reddit',
        download_comments: bool = True
    ) -> Dict:
        """
        Download Reddit media (video/image) and optionally extract comments

        Args:
            url: Reddit post URL
            filename_prefix: User-defined prefix for downloaded files
            download_comments: Whether to extract and save comments

        Returns:
            Dict with success status, filenames, and metadata
        """
        try:
            # Clean filename prefix (remove invalid characters)
            filename_prefix = re.sub(r'[<>:"/\\|?*]', '_', filename_prefix)

            # Add timestamp to make filename unique
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

            # Create subdirectory for this download
            save_path = os.path.join(
                self.download_path,
                f'{filename_prefix}_{timestamp}'
            )
            os.makedirs(save_path, exist_ok=True)

            # Normalize URL - add trailing slash for /comments/ URLs
            original_url = url
            if '/comments/' in url and not url.endswith('/'):
                url = url.rstrip('/') + '/'

            print(f"Downloading from Reddit: {original_url}")
            if url != original_url:
                print(f"Normalized URL: {url}")

            # Extract comments if requested
            comments_saved = False
            comment_filename = None
            if download_comments:
                print("Extracting comments...")
                comments_saved, comment_result = self._extract_and_save_comments(
                    url, filename_prefix, save_path, timestamp
                )
                if comments_saved:
                    comment_filename = comment_result
                    print(f"Comments extracted: {comment_filename}")
                else:
                    print(f"Comment extraction failed: {comment_result}")

            # Download media
            print("Downloading media...")
            media_result = self._download_media_smart(
                url, filename_prefix, save_path, timestamp
            )

            if not media_result['success']:
                return media_result

            # Combine results
            return {
                'success': True,
                'message': f"Successfully downloaded: {media_result['title']}",
                'media_filename': media_result['filename'],
                'title': media_result['title'],
                'duration': media_result.get('duration', 'N/A'),
                'save_path': save_path,
                'comments_saved': comments_saved,
                'comment_filename': comment_filename,
                'format_used': media_result.get('format_used', 'unknown')
            }

        except Exception as e:
            error_msg = str(e)
            print(f"Download failed: {error_msg}")
            return {
                'success': False,
                'error': f'Download failed: {error_msg}'
            }

    def _extract_and_save_comments(
        self,
        url: str,
        filename_prefix: str,
        save_path: str,
        timestamp: str
    ) -> Tuple[bool, str]:
        """
        Extract Reddit comments - tries JSON API first, then HTML fallback

        Args:
            url: Reddit post URL
            filename_prefix: Prefix for comment file
            save_path: Directory to save comments
            timestamp: Timestamp string for filename

        Returns:
            Tuple of (success: bool, result: str)
        """
        try:
            if 'reddit.com' not in url:
                return False, "Comment extraction only supported for Reddit URLs"

            print(f"Extracting Reddit comments: {url}")

            # Try JSON API first (cleaner data)
            success, result = self._extract_reddit_comments_api(
                url, filename_prefix, save_path, timestamp
            )
            if success:
                return success, result

            print("JSON API failed, trying HTML extraction...")

            # Fallback to HTML scraping
            success, result = self._extract_reddit_comments_html(
                url, filename_prefix, save_path, timestamp
            )
            return success, result

        except Exception as e:
            error_msg = f"Failed to extract comments: {str(e)}"
            print(f"Error: {error_msg}")
            return False, error_msg

    def _extract_reddit_comments_api(
        self,
        url: str,
        filename_prefix: str,
        save_path: str,
        timestamp: str
    ) -> Tuple[bool, str]:
        """Extract comments using Reddit JSON API"""
        try:
            print(f"Trying Reddit JSON API: {url}")

            # Convert URL to JSON API format
            if url.endswith('/'):
                json_url = url.rstrip('/') + '.json'
            else:
                json_url = url + '.json'

            # Critical: Use specific User-Agent for Reddit API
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

            # Create comment text file
            comment_text_file = os.path.join(
                save_path,
                f'{filename_prefix}_{timestamp}_comments.txt'
            )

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
                        """Recursively extract comment text with nested replies"""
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

            print(f"Comments saved: {comment_text_file}")
            return True, f"{filename_prefix}_{timestamp}_comments.txt"

        except Exception as e:
            error_msg = f"JSON API extraction failed: {str(e)}"
            print(f"Error: {error_msg}")
            return False, error_msg

    def _extract_reddit_comments_html(
        self,
        url: str,
        filename_prefix: str,
        save_path: str,
        timestamp: str
    ) -> Tuple[bool, str]:
        """Fallback: Extract Reddit comments from HTML"""
        try:
            print(f"Extracting Reddit comments from HTML: {url}")

            # Ensure URL format
            if not url.endswith('/'):
                url = url + '/'

            # Set headers to mimic a real browser
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
                'Accept-Language': 'en-US,en;q=0.5',
            }

            print(f"Fetching Reddit page: {url}")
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
                if len(line) > 3 and not line.lower().startswith(
                    ('reddit', 'sort by', 'view all', 'log in', 'sign up')
                ):
                    cleaned_lines.append(line)

            # Create comment text file
            comment_text_file = os.path.join(
                save_path,
                f'{filename_prefix}_{timestamp}_comments.txt'
            )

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

            print(f"Content saved: {comment_text_file}")
            return True, f"{filename_prefix}_{timestamp}_comments.txt"

        except Exception as e:
            error_msg = f"HTML extraction failed: {str(e)}"
            print(f"Error: {error_msg}")
            return False, error_msg

    def _download_media_smart(
        self,
        url: str,
        filename_prefix: str,
        save_path: str,
        timestamp: str
    ) -> Dict:
        """
        Download media with smart format detection and fallbacks

        Args:
            url: Reddit post URL
            filename_prefix: Prefix for media file
            save_path: Directory to save media
            timestamp: Timestamp string for filename

        Returns:
            Dict with success status and file info
        """
        try:
            # Configure yt-dlp options
            base_ydl_opts = {
                'outtmpl': os.path.join(
                    save_path,
                    f'{filename_prefix}_{timestamp}_%(title)s.%(ext)s'
                ),
                'noplaylist': True,
                'ignoreerrors': False,
                'no_warnings': False,
                'extractorwait': 5,
                'retries': 3,
            }

            # Define format attempts with progressive fallback
            format_attempts = [
                'bestvideo+bestaudio/best',
                'best[height<=720]',
                'best[height<=480]',
                'best',
                'worst',
            ]

            # Get video info first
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

            # Download with progressive fallback
            download_success = False
            last_error = None
            successful_format = None

            for i, attempt_format in enumerate(format_attempts):
                if download_success:
                    break

                try:
                    print(f"Attempt {i+1}/{len(format_attempts)}: format '{attempt_format}'")

                    ydl_opts = base_ydl_opts.copy()
                    ydl_opts['format'] = attempt_format

                    with yt_dlp.YoutubeDL(ydl_opts) as ydl_attempt:
                        ydl_attempt.download([url])

                    download_success = True
                    successful_format = attempt_format
                    print(f"SUCCESS! Downloaded with format: '{attempt_format}'")
                    break

                except yt_dlp.utils.DownloadError as e:
                    error_msg = str(e)
                    print(f"Format '{attempt_format}' failed: {error_msg}")
                    last_error = error_msg
                    continue

                except Exception as e:
                    error_msg = str(e)
                    print(f"Unexpected error with format '{attempt_format}': {error_msg}")
                    last_error = error_msg
                    continue

            if not download_success:
                tried_formats = ', '.join(format_attempts)
                raise Exception(
                    f"All format attempts failed. Tried: {tried_formats}. "
                    f"Last error: {last_error}"
                )

            # Find the downloaded file
            downloaded_files = []
            try:
                for file in os.listdir(save_path):
                    if (file.startswith(f'{filename_prefix}_{timestamp}') and
                        not file.endswith('_comments.txt')):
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
                'title': video_title,
                'duration': f'{duration//60}:{duration%60:02d}' if duration else 'Unknown',
                'format_used': successful_format,
            }

        except Exception as e:
            error_msg = str(e)
            print(f"Download failed: {error_msg}")

            # Provide helpful error messages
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


# Convenience function for simple usage
def download_reddit_media(
    url: str,
    filename_prefix: str = 'reddit',
    download_path: str = './downloads',
    download_comments: bool = True
) -> Dict:
    """
    Convenience function to download Reddit media

    Args:
        url: Reddit post URL
        filename_prefix: User-defined prefix for downloaded files
        download_path: Base directory for downloads
        download_comments: Whether to extract and save comments

    Returns:
        Dict with success status, filenames, and metadata
    """
    downloader = RedditDownloader(download_path)
    return downloader.download(url, filename_prefix, download_comments)
