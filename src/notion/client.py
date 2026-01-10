"""
Notion Client Module
Handles uploading media and creating pages in Notion databases.
Based on patterns from linkedin-notion-transfer/Transfer.py
"""

import os
import mimetypes
import requests
from typing import Dict, Optional, List, Union
from datetime import datetime, date
from pathlib import Path
from notion_client import Client
from notion_client.errors import APIResponseError


class NotionClientError(Exception):
    """Base exception for Notion client errors"""
    pass


class NotionUploadError(NotionClientError):
    """Raised when file upload fails"""
    pass


class NotionPageError(NotionClientError):
    """Raised when page creation fails"""
    pass


class NotionClient:
    """
    Client for interacting with Notion API.

    Features:
    - Create pages in databases
    - Add rich content (title, body, metadata)
    - Attach media files
    - Set publication dates
    - Graceful error handling with retries
    """

    def __init__(self, api_key: str, database_id: str):
        """
        Initialize Notion client

        Args:
            api_key: Notion integration API key
            database_id: Target database ID for creating pages

        Raises:
            NotionClientError: If authentication fails
        """
        if not api_key or not api_key.strip():
            raise NotionClientError("Notion API key is required")

        if not database_id or not database_id.strip():
            raise NotionClientError("Notion database ID is required")

        self.api_key = api_key
        self.database_id = database_id
        self.client = Client(auth=api_key)
        self.notion_properties: Dict[str, dict] = {}  # Cache database properties

        print(f"[Notion] Client initialized")
        print(f"[Notion] Database ID: {database_id}")

        # Fetch and cache database properties (skip during init, call explicitly when needed)
        # This avoids errors when initializing without proper credentials
        print("[Notion] Client ready. Call get_database_properties() to fetch schema.")

    def _headers_json(self) -> Dict[str, str]:
        """Build headers for Notion API requests (direct requests, not SDK)"""
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Notion-Version": "2022-06-28",
            "Content-Type": "application/json",
            "accept": "application/json",
        }

    def _notion_upload_file(self, file_path: str) -> Optional[str]:
        """
        Upload a file to Notion using the file upload API.
        Based on Transfer.py _notion_upload method.

        Args:
            file_path: Path to file to upload

        Returns:
            File upload ID if successful, None otherwise
        """
        try:
            fn = os.path.basename(file_path)
            mime = mimetypes.guess_type(fn)[0] or "application/octet-stream"

            print(f"[Notion] Uploading file: {fn} ({mime})")

            # Step 1: Create file upload
            create = requests.post(
                "https://api.notion.com/v1/file_uploads",
                headers=self._headers_json(),
                json={"filename": fn, "content_type": mime}
            )

            if create.status_code != 200:
                print(f"[Notion] Create file_upload failed: {create.status_code} {create.text}")
                return None

            file_upload_id = create.json()["id"]
            print(f"[Notion] File upload created: {file_upload_id}")

            # Step 2: Send file data
            send_hdrs = {
                "Authorization": f"Bearer {self.api_key}",
                "Notion-Version": "2022-06-28",
            }

            with open(file_path, "rb") as f:
                files = {"file": (fn, f, mime)}
                send = requests.post(
                    f"https://api.notion.com/v1/file_uploads/{file_upload_id}/send",
                    headers=send_hdrs,
                    files=files
                )

            if send.status_code != 200:
                print(f"[Notion] Send file_upload failed: {send.status_code} {send.text}")
                return None

            print(f"[Notion] File uploaded successfully: {fn}")
            return file_upload_id

        except Exception as e:
            print(f"[Notion] File upload error: {e}")
            return None

    def _attach_media_to_page(self, page_id: str, media_files: List[str], upload_videos: bool = False):
        """
        Attach media files to a Notion page.
        Based on Transfer.py _attach_media method.

        Args:
            page_id: Notion page ID
            media_files: List of local file paths
            upload_videos: Whether to upload videos to Notion (default: False, only images)
        """
        if not media_files:
            return

        image_ext = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp"}
        video_ext = {".mp4", ".webm", ".mov", ".avi", ".mkv", ".flv", ".wmv"}

        image_uploads: List[tuple] = []
        video_uploads: List[tuple] = []

        for p in media_files:
            if not os.path.exists(p):
                print(f"[Notion] File not found: {p}")
                continue

            ext = os.path.splitext(p)[1].lower()

            # Handle images
            if ext in image_ext:
                uid = self._notion_upload_file(p)
                if uid:
                    image_uploads.append((uid, p))

            # Handle videos (only if enabled)
            elif ext in video_ext:
                if upload_videos:
                    print(f"[Notion] Uploading video: {os.path.basename(p)}")
                    uid = self._notion_upload_file(p)
                    if uid:
                        video_uploads.append((uid, p))
                else:
                    print(f"[Notion] Skipping video upload (not enabled): {os.path.basename(p)}")

        all_uploads = image_uploads + video_uploads

        # Attach to "Files & media" property if available
        if all_uploads and 'Files & media' in self.notion_properties:
            if self.notion_properties['Files & media'].get('type') == 'files':
                files_payload = [
                    {
                        "type": "file_upload",
                        "file_upload": {"id": u},
                        "name": os.path.basename(p)
                    }
                    for u, p in all_uploads
                ]

                r = requests.patch(
                    f"https://api.notion.com/v1/pages/{page_id}",
                    headers=self._headers_json(),
                    json={"properties": {"Files & media": {"type": "files", "files": files_payload}}}
                )

                if r.status_code == 200:
                    print(f"[Notion] Attached {len(files_payload)} file(s) to Files & media property ({len(image_uploads)} images, {len(video_uploads)} videos)")
                else:
                    print(f"[Notion] Attach to files property failed: {r.status_code} {r.text}")

        # Append media blocks to page content
        if all_uploads:
            children = []

            # Add image blocks
            for u, _p in image_uploads:
                children.append({
                    "object": "block",
                    "type": "image",
                    "image": {
                        "type": "file_upload",
                        "file_upload": {"id": u}
                    }
                })

            # Add video blocks
            for u, _p in video_uploads:
                children.append({
                    "object": "block",
                    "type": "video",
                    "video": {
                        "type": "file_upload",
                        "file_upload": {"id": u}
                    }
                })

            if children:
                r2 = requests.patch(
                    f"https://api.notion.com/v1/blocks/{page_id}/children",
                    headers=self._headers_json(),
                    json={"children": children}
                )

                if r2.status_code == 200:
                    print(f"[Notion] Appended {len(children)} media block(s) ({len(image_uploads)} images, {len(video_uploads)} videos)")
                else:
                    print(f"[Notion] Append media blocks failed: {r2.status_code} {r2.text}")

    def create_page(
        self,
        title: str,
        body: str,
        source_url: str,
        publication_date: Optional[Union[date, datetime]] = None,
        media_file_path: Optional[str] = None,
        media_files: Optional[List[str]] = None,
        local_file_path: Optional[str] = None,
        additional_properties: Optional[Dict] = None,
        upload_videos: bool = False
    ) -> Dict:
        """
        Create a page in the Notion database with content and metadata.

        Args:
            title: Page title
            body: Post content (will be converted to Notion blocks)
            source_url: Original source URL (e.g., Reddit post)
            publication_date: Optional publication date (defaults to today)
            media_file_path: Optional single media file path (for backward compatibility)
            media_files: Optional list of media file paths to upload
            local_file_path: Optional local file path for reference
            additional_properties: Optional dict of extra properties to set
            upload_videos: Whether to upload videos to Notion (default: False, images only)

        Returns:
            Dict with page info:
                - 'page_id': Notion page ID
                - 'url': Notion page URL
                - 'success': True

        Raises:
            NotionPageError: If page creation fails
        """
        try:
            print(f"\n{'='*80}")
            print(f"[Notion] Creating page: {title}")
            print(f"[Notion] Source: {source_url}")
            print(f"[Notion] Media files: {media_files if media_files else (media_file_path if media_file_path else 'None')}")
            print(f"{'='*80}\n")

            # Set default publication date to today if not provided
            if publication_date is None:
                publication_date = date.today()

            # Build page properties
            properties = self._build_properties(
                title=title,
                source_url=source_url,
                publication_date=publication_date,
                body_text=body,  # Pass body text for "Text" field
                local_file_path=local_file_path,
                additional_properties=additional_properties
            )

            # Build page content (children blocks) - text only, media uploaded separately
            children = self._build_content_blocks(
                body=body,
                media_file_path=None  # Don't add media placeholder, will upload actual files
            )

            # Create the page
            print("[Notion] Creating page in database...")
            response = self.client.pages.create(
                parent={"database_id": self.database_id},
                properties=properties,
                children=children if children else []  # Empty list if no children
            )

            page_id = response["id"]
            page_url = response["url"]

            print(f"[Notion] Page created successfully!")
            print(f"[Notion] Page ID: {page_id}")
            print(f"[Notion] Page URL: {page_url}")

            # Detect content type from media files
            content_type = "text"
            files_to_upload = media_files or ([media_file_path] if media_file_path else [])

            if files_to_upload:
                # Check file extensions to determine content type
                video_ext = {".mp4", ".webm", ".mov", ".avi", ".mkv", ".flv", ".wmv"}
                image_ext = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp"}

                for file_path in files_to_upload:
                    ext = os.path.splitext(file_path)[1].lower()
                    if ext in video_ext:
                        content_type = "video"
                        break
                    elif ext in image_ext:
                        content_type = "picture"

                print(f"[Notion] Detected content type: {content_type}")
                print(f"[Notion] Uploading {len(files_to_upload)} media file(s)...")
                self._attach_media_to_page(page_id, files_to_upload, upload_videos=upload_videos)

            # Apply content type properties (Status, Account, Multi-select)
            self.apply_content_type_properties(
                page_id=page_id,
                content_type=content_type,
                status="Draft",  # Default to Draft
                account="main"   # Default to main account
            )

            print(f"\n{'='*80}\n")

            return {
                'success': True,
                'page_id': page_id,
                'url': page_url,
                'title': title
            }

        except APIResponseError as e:
            error_msg = f"Notion API error: {e.code} - {e.message}"
            print(f"[Notion] Error: {error_msg}")
            raise NotionPageError(error_msg) from e
        except Exception as e:
            error_msg = f"Failed to create Notion page: {str(e)}"
            print(f"[Notion] Error: {error_msg}")
            raise NotionPageError(error_msg) from e

    def _prop_patch(self, name: str, value) -> Optional[Dict]:
        """
        Build a Notion property patch for known types if property exists.
        Based on Transfer.py _prop_patch method.

        Args:
            name: Property name
            value: Value to set

        Returns:
            Property dict or None if property doesn't exist or unsupported type
        """
        if name not in self.notion_properties:
            return None

        p = self.notion_properties[name]
        t = p.get('type')

        if t == 'title':
            return {name: {"title": [{"type": "text", "text": {"content": str(value)[:2000]}}]}}
        if t == 'rich_text':
            return {name: {"rich_text": [{"type": "text", "text": {"content": str(value)}}]}}
        if t == 'url':
            return {name: {"url": str(value) if str(value).startswith("http") else None}}
        if t == 'date':
            return {name: {"date": {"start": str(value)}}}
        if t == 'select':
            return {name: {"select": {"name": str(value)}}}
        if t == 'multi_select':
            items = value if isinstance(value, list) else [str(value)]
            return {name: {"multi_select": [{"name": str(x)} for x in items]}}
        if t == 'number':
            try:
                return {name: {"number": float(value)}}
            except Exception:
                return None
        if t == 'checkbox':
            return {name: {"checkbox": bool(value)}}
        if t == 'status':
            # Status property (different from select)
            return {name: {"status": {"name": str(value)}}}

        return None

    def _build_properties(
        self,
        title: str,
        source_url: str,
        publication_date: Union[date, datetime],
        body_text: Optional[str] = None,
        local_file_path: Optional[str] = None,
        additional_properties: Optional[Dict] = None
    ) -> Dict:
        """
        Build Notion page properties with intelligent field mapping.
        Based on Transfer.py property mapping approach.

        Maps data to your database fields:
        - Title → "Title" field (or "Name")
        - Body text → "Text" field
        - Source URL → "URL" field
        - Publication date → "Date" field
        - Local path → "Comment" or similar text field

        Args:
            title: Page title
            source_url: Source URL
            publication_date: Publication date
            body_text: Post body text (optional)
            local_file_path: Local file path reference
            additional_properties: Extra properties to merge

        Returns:
            Dict of Notion properties
        """
        properties: Dict[str, dict] = {}

        print(f"\n[Notion] === Building Page Properties ===")

        # Fetch properties if not already cached
        if not self.notion_properties:
            print(f"[Notion] No cached properties, fetching from database...")
            try:
                self.get_database_properties()
            except Exception as e:
                print(f"[Notion] Warning: Could not fetch properties: {e}")
        else:
            print(f"[Notion] Using {len(self.notion_properties)} cached properties")

        # Map to database fields using _prop_patch
        # Format date/datetime appropriately for Notion
        # If datetime with timezone, use full ISO format: 2026-01-15T07:00:00+01:00
        # If date only, use date format: 2026-01-15
        if isinstance(publication_date, datetime):
            date_str = publication_date.isoformat()
        else:
            date_str = publication_date.isoformat()

        field_mappings = {
            "Title": title[:100] + "..." if len(title) > 100 else title,
            "Name": title[:100] + "..." if len(title) > 100 else title,  # Fallback
            "Text": body_text if body_text else "",  # Full text, no truncation
            "URL": source_url,
            "Date": date_str,
        }

        print(f"\n[Notion] Attempting to map fields:")
        # Apply mappings
        for field_name, field_value in field_mappings.items():
            if not field_value:  # Skip empty values
                print(f"  ❌ {field_name}: (empty, skipping)")
                continue

            if field_name in self.notion_properties:
                patch = self._prop_patch(field_name, field_value)
                if patch:
                    properties.update(patch)
                    # Show preview of value
                    preview = str(field_value)[:50] + "..." if len(str(field_value)) > 50 else str(field_value)
                    prop_type = self.notion_properties[field_name].get('type')
                    print(f"  ✅ {field_name} ({prop_type}): '{preview}'")
                else:
                    print(f"  ⚠️  {field_name}: patch failed")
            else:
                print(f"  ➖ {field_name}: not found in database schema")

        # Note: Comment field is set later in apply_content_type_properties()
        # based on content type (e.g., "video | manual→Buffer" for videos)

        # Merge additional properties
        if additional_properties:
            print(f"\n[Notion] Merging {len(additional_properties)} additional properties")
            properties.update(additional_properties)

        # Ensure we have at least a title property
        if not any(key in properties for key in ["Title", "Name"]):
            print(f"\n[Notion] No Title/Name property set, looking for title-type field...")
            # Find first title-type property
            for prop_name, prop_info in self.notion_properties.items():
                if prop_info.get('type') == 'title':
                    properties[prop_name] = {
                        "title": [{"type": "text", "text": {"content": title[:2000]}}]
                    }
                    print(f"  ✅ Using '{prop_name}' as title field")
                    break

        print(f"\n[Notion] Total properties to set: {len(properties)}")
        print(f"[Notion] Properties: {list(properties.keys())}")
        print(f"[Notion] ================================\n")

        return properties

    def _build_content_blocks(
        self,
        body: str,
        media_file_path: Optional[str] = None
    ) -> List[Dict]:
        """
        Build Notion content blocks from post body and media.

        Args:
            body: Post body text
            media_file_path: Optional path to media file

        Returns:
            List of Notion block objects
        """
        blocks = []

        # Add media file at the top if provided
        if media_file_path and os.path.exists(media_file_path):
            media_block = self._create_media_block(media_file_path)
            if media_block:
                blocks.append(media_block)

        # Convert body text to paragraph blocks
        # Split by double newlines to preserve paragraph structure
        paragraphs = body.split('\n\n')

        for para in paragraphs:
            para = para.strip()
            if not para:
                continue

            # Check if it's a heading (starts with #)
            if para.startswith('# '):
                blocks.append({
                    "object": "block",
                    "type": "heading_1",
                    "heading_1": {
                        "rich_text": [{"type": "text", "text": {"content": para[2:].strip()}}]
                    }
                })
            elif para.startswith('## '):
                blocks.append({
                    "object": "block",
                    "type": "heading_2",
                    "heading_2": {
                        "rich_text": [{"type": "text", "text": {"content": para[3:].strip()}}]
                    }
                })
            elif para.startswith('### '):
                blocks.append({
                    "object": "block",
                    "type": "heading_3",
                    "heading_3": {
                        "rich_text": [{"type": "text", "text": {"content": para[4:].strip()}}]
                    }
                })
            else:
                # Split long paragraphs if they exceed Notion's 2000 char limit per block
                if len(para) > 2000:
                    # Split into chunks
                    chunks = [para[i:i+2000] for i in range(0, len(para), 2000)]
                    for chunk in chunks:
                        blocks.append({
                            "object": "block",
                            "type": "paragraph",
                            "paragraph": {
                                "rich_text": [{"type": "text", "text": {"content": chunk}}]
                            }
                        })
                else:
                    blocks.append({
                        "object": "block",
                        "type": "paragraph",
                        "paragraph": {
                            "rich_text": [{"type": "text", "text": {"content": para}}]
                        }
                    })

        return blocks

    def _create_media_block(self, media_file_path: str) -> Optional[Dict]:
        """
        Create a Notion block for media file.

        Note: Notion requires external URLs for media. For local files,
        you'd need to upload them to a hosting service first or use
        Notion's file upload API (which has limitations).

        This implementation creates a file block with a reference.

        Args:
            media_file_path: Path to media file

        Returns:
            Notion block dict or None if file type not supported
        """
        try:
            file_ext = Path(media_file_path).suffix.lower()
            file_name = Path(media_file_path).name

            # For now, we'll create a callout block with file info
            # In production, you'd upload the file to external storage first
            return {
                "object": "block",
                "type": "callout",
                "callout": {
                    "rich_text": [
                        {
                            "type": "text",
                            "text": {
                                "content": f"📎 Media file: {file_name}\n\nLocal path: {media_file_path}"
                            }
                        }
                    ],
                    "icon": {
                        "emoji": "🎬" if file_ext in ['.mp4', '.mov', '.avi'] else "🖼️"
                    }
                }
            }

        except Exception as e:
            print(f"[Notion] Warning: Could not create media block: {str(e)}")
            return None

    def upload_file_external(
        self,
        file_path: str,
        external_url: str
    ) -> Dict:
        """
        Create a reference to an externally hosted file.

        Since Notion doesn't directly accept local file uploads via API,
        you need to host files externally (e.g., AWS S3, Cloudinary) first.

        Args:
            file_path: Local file path (for reference)
            external_url: URL where file is hosted

        Returns:
            Dict with file info
        """
        file_name = Path(file_path).name
        file_ext = Path(file_path).suffix.lower()

        return {
            'name': file_name,
            'url': external_url,
            'type': 'video' if file_ext in ['.mp4', '.mov', '.avi'] else 'image'
        }

    def test_connection(self) -> bool:
        """
        Test connection to Notion API and verify database access.

        Returns:
            True if connection successful, False otherwise
        """
        try:
            print("[Notion] Testing connection...")

            # Try to retrieve database info
            response = self.client.databases.retrieve(database_id=self.database_id)

            if response and response.get('id'):
                db_title = "Unknown"
                if 'title' in response and response['title']:
                    db_title = response['title'][0].get('plain_text', 'Unknown')

                print(f"[Notion] Connection successful!")
                print(f"[Notion] Database: {db_title}")
                return True
            else:
                print("[Notion] Connection failed: No response")
                return False

        except APIResponseError as e:
            print(f"[Notion] Connection failed: {e.code} - {e.message}")
            return False
        except Exception as e:
            print(f"[Notion] Connection failed: {str(e)}")
            return False

    def get_database_properties(self) -> Dict:
        """
        Get the schema/properties of the configured database.
        Uses direct requests like Transfer.py for better compatibility.

        Returns:
            Dict of database properties

        Raises:
            NotionClientError: If retrieval fails
        """
        try:
            print("[Notion] Fetching database properties...")
            print(f"[Notion] Using database ID: {self.database_id}")
            print(f"[Notion] API Key: {self.api_key[:20]}...{self.api_key[-4:]}")

            # Use direct requests like Transfer.py does (more reliable)
            url = f"https://api.notion.com/v1/databases/{self.database_id}"
            print(f"[Notion] Request URL: {url}")

            r = requests.get(url, headers=self._headers_json())

            print(f"[Notion] Response status: {r.status_code}")

            if r.status_code != 200:
                print(f"[Notion] Error response: {r.text}")
                if r.status_code == 401:
                    print(f"[Notion] 401 Unauthorized - API key is invalid")
                elif r.status_code == 403:
                    print(f"[Notion] 403 Forbidden - Database not shared with integration")
                    print(f"    → Open database in Notion → '...' → 'Add connections' → Select your integration")
                elif r.status_code == 404:
                    print(f"[Notion] 404 Not Found - Database ID is incorrect or database deleted")
                raise NotionClientError(f"Notion API returned {r.status_code}: {r.text}")

            info = r.json()

            # Debug: print response structure
            print(f"[Notion] Response keys: {list(info.keys())}")

            # Check if it's actually a database
            if info.get('object') != 'database':
                print(f"[Notion] WARNING: Response object type is '{info.get('object')}', expected 'database'")
                print(f"[Notion] You may have provided a page ID instead of a database ID")

            # Get database title
            db_title = "Unknown"
            if 'title' in info and info['title']:
                db_title = info['title'][0].get('plain_text', 'Unknown')
            print(f"[Notion] Database title: '{db_title}'")

            properties = info.get('properties', {})

            if not properties:
                print(f"[Notion] WARNING: No properties found in database!")
                print(f"[Notion] Full response object type: {info.get('object')}")
                print(f"[Notion] Response has these keys: {list(info.keys())}")
                print(f"\n[Notion] TROUBLESHOOTING STEPS:")
                print(f"  1. Verify Database ID is correct (should be 32 chars, no dashes)")
                print(f"  2. Make sure you're using a DATABASE ID, not a page ID")
                print(f"  3. Share your database with the integration:")
                print(f"     - Open the database in Notion")
                print(f"     - Click '...' menu → 'Add connections'")
                print(f"     - Select your integration")
                print(f"  4. Check API key has 'Read content' and 'Update content' permissions")
                print(f"\n[Notion] Database ID format check:")
                print(f"  - Length: {len(self.database_id)} chars (should be 36 with dashes or 32 without)")
                print(f"  - Format: {self.database_id}")
                return {}

            print(f"[Notion] ✅ Database properties ({len(properties)} total):")
            for prop_name, prop_info in properties.items():
                prop_type = prop_info.get('type', 'unknown')
                print(f"  - '{prop_name}': {prop_type}")

            # Cache the properties
            self.notion_properties = properties

            return properties

        except requests.exceptions.RequestException as e:
            error_msg = f"Network error: {str(e)}"
            print(f"[Notion] Error: {error_msg}")
            raise NotionClientError(error_msg) from e
        except Exception as e:
            error_msg = f"Failed to get database properties: {str(e)}"
            print(f"[Notion] Error: {error_msg}")
            import traceback
            print(f"[Notion] Traceback:\n{traceback.format_exc()}")
            raise NotionClientError(error_msg) from e

    def create_page_from_generator_result(
        self,
        generator_result: Dict,
        source_url: str,
        publication_date: Optional[Union[date, datetime]] = None,
        media_file_path: Optional[str] = None,
        media_files: Optional[List[str]] = None,
        local_file_path: Optional[str] = None,
        upload_videos: bool = False
    ) -> Dict:
        """
        Convenience method to create page from PostGenerator output.

        Args:
            generator_result: Output from PostGenerator.generate()
            source_url: Original source URL
            publication_date: Optional publication date/datetime (supports timezone-aware datetime)
            media_file_path: Optional single media file path
            media_files: Optional list of media file paths
            local_file_path: Optional local file reference
            upload_videos: Whether to upload videos to Notion

        Returns:
            Dict with page creation result
        """
        title = generator_result.get('title', 'Untitled')
        body = generator_result.get('body', '')

        return self.create_page(
            title=title,
            body=body,
            source_url=source_url,
            publication_date=publication_date,
            media_file_path=media_file_path,
            media_files=media_files,
            local_file_path=local_file_path,
            upload_videos=upload_videos
        )

    def apply_content_type_properties(
        self,
        page_id: str,
        content_type: str = "text",
        status: str = "Draft",
        account: str = "main"
    ) -> bool:
        """
        Apply content-type-specific properties to a page.
        Based on Transfer.py _apply_hardcoded_rules pattern.

        Args:
            page_id: Notion page ID
            content_type: Type of content ("video", "picture", or "text")
            status: Status to set (e.g., "Draft", "Posted")
            account: Account name (e.g., "main")

        Returns:
            True if successful, False otherwise
        """
        try:
            properties_to_set: Dict[str, dict] = {}

            print(f"\n[Notion] === Applying Content Type Properties ===")
            print(f"[Notion] Content Type: {content_type}")
            print(f"[Notion] Status: {status}")
            print(f"[Notion] Account: {account}")
            print(f"\n[Notion] Checking database schema for fields:")

            # Set Multi-select based on content type
            if "Multi-select" in self.notion_properties:
                prop_type = self.notion_properties["Multi-select"].get('type')
                print(f"  ✅ Multi-select found (type: {prop_type})")
                if prop_type == 'multi_select':
                    properties_to_set["Multi-select"] = {
                        "multi_select": [{"name": content_type}]
                    }
                    print(f"     → Setting to: [{content_type}]")
                elif prop_type == 'select':
                    properties_to_set["Multi-select"] = {
                        "select": {"name": content_type}
                    }
                    print(f"     → Setting to: {content_type}")
            else:
                print(f"  ➖ Multi-select: not found in schema")

            # Set Status
            if "Status" in self.notion_properties:
                prop_type = self.notion_properties["Status"].get('type')
                print(f"  ✅ Status found (type: {prop_type})")

                if prop_type == 'status':
                    # Get available options
                    status_options = self.notion_properties["Status"].get('status', {}).get('options', [])
                    option_names = [opt.get('name', '') for opt in status_options]
                    print(f"     Available options: {option_names}")

                    properties_to_set["Status"] = {
                        "status": {"name": status}
                    }
                    print(f"     → Setting to: {status}")
                elif prop_type == 'select':
                    # Get available options
                    select_options = self.notion_properties["Status"].get('select', {}).get('options', [])
                    option_names = [opt.get('name', '') for opt in select_options]
                    print(f"     Available options: {option_names}")

                    properties_to_set["Status"] = {
                        "select": {"name": status}
                    }
                    print(f"     → Setting to: {status}")
            else:
                print(f"  ➖ Status: not found in schema")

            # Set Account
            if "Account" in self.notion_properties:
                prop_type = self.notion_properties["Account"].get('type')
                print(f"  ✅ Account found (type: {prop_type})")

                if prop_type == 'select':
                    # Get available options
                    select_options = self.notion_properties["Account"].get('select', {}).get('options', [])
                    option_names = [opt.get('name', '') for opt in select_options]
                    print(f"     Available options: {option_names}")

                    properties_to_set["Account"] = {
                        "select": {"name": account}
                    }
                    print(f"     → Setting to: {account}")
                elif prop_type == 'multi_select':
                    properties_to_set["Account"] = {
                        "multi_select": [{"name": account}]
                    }
                    print(f"     → Setting to: [{account}]")
                elif prop_type == 'rich_text':
                    properties_to_set["Account"] = {
                        "rich_text": [{"type": "text", "text": {"content": account}}]
                    }
                    print(f"     → Setting to: {account}")
            else:
                print(f"  ➖ Account: not found in schema")

            # Set Comment field for videos (like Transfer.py does)
            if content_type == "video" and "Comment" in self.notion_properties:
                prop_type = self.notion_properties["Comment"].get('type')
                if prop_type == 'rich_text':
                    comment_text = "video | manual→Buffer"
                    properties_to_set["Comment"] = {
                        "rich_text": [{"type": "text", "text": {"content": comment_text}}]
                    }
                    print(f"  ✅ Comment found (type: {prop_type})")
                    print(f"     → Setting to: {comment_text}")

            if properties_to_set:
                print(f"\n[Notion] Updating {len(properties_to_set)} properties...")
                r = requests.patch(
                    f"https://api.notion.com/v1/pages/{page_id}",
                    headers=self._headers_json(),
                    json={"properties": properties_to_set}
                )

                if r.status_code == 200:
                    print(f"[Notion] ✅ Successfully applied content type properties")
                    print(f"[Notion] =====================================\n")
                    return True
                else:
                    print(f"[Notion] ❌ Failed to apply properties: {r.status_code}")
                    print(f"[Notion] Response: {r.text}")
                    print(f"[Notion] =====================================\n")
                    return False
            else:
                print(f"\n[Notion] ⚠️  No matching properties found to set")
                print(f"[Notion] =====================================\n")
                return True

        except Exception as e:
            print(f"[Notion] ❌ Error applying content type properties: {e}")
            print(f"[Notion] =====================================\n")
            return False

    def set_property(self, page_id: str, property_name: str, value: any) -> bool:
        """
        Set a single property on an existing Notion page.
        Automatically detects property type from database schema.

        Args:
            page_id: Notion page ID
            property_name: Name of property to set
            value: Value to set (type depends on property type)

        Returns:
            True if successful, False otherwise
        """
        if property_name not in self.notion_properties:
            print(f"[Notion] Property '{property_name}' not found in database schema")
            return False

        prop_info = self.notion_properties[property_name]
        prop_type = prop_info.get('type')

        try:
            # Build property payload based on type
            property_payload = {}

            if prop_type == 'title':
                property_payload = {
                    property_name: {
                        "title": [{"type": "text", "text": {"content": str(value)[:2000]}}]
                    }
                }
            elif prop_type == 'rich_text':
                property_payload = {
                    property_name: {
                        "rich_text": [{"type": "text", "text": {"content": str(value)}}]
                    }
                }
            elif prop_type == 'url':
                property_payload = {
                    property_name: {
                        "url": str(value) if str(value).startswith("http") else None
                    }
                }
            elif prop_type == 'date':
                property_payload = {
                    property_name: {
                        "date": {"start": str(value)}
                    }
                }
            elif prop_type == 'select':
                property_payload = {
                    property_name: {
                        "select": {"name": str(value)}
                    }
                }
            elif prop_type == 'multi_select':
                items = value if isinstance(value, list) else [str(value)]
                property_payload = {
                    property_name: {
                        "multi_select": [{"name": str(x)} for x in items]
                    }
                }
            elif prop_type == 'number':
                property_payload = {
                    property_name: {
                        "number": float(value)
                    }
                }
            elif prop_type == 'checkbox':
                property_payload = {
                    property_name: {
                        "checkbox": bool(value)
                    }
                }
            else:
                print(f"[Notion] Unsupported property type '{prop_type}' for '{property_name}'")
                return False

            # Update the page
            r = requests.patch(
                f"https://api.notion.com/v1/pages/{page_id}",
                headers=self._headers_json(),
                json={"properties": property_payload}
            )

            if r.status_code == 200:
                print(f"[Notion] Set property '{property_name}' = '{value}'")
                return True
            else:
                print(f"[Notion] Failed to set property: {r.status_code} {r.text}")
                return False

        except Exception as e:
            print(f"[Notion] Error setting property: {e}")
            return False

    def __repr__(self) -> str:
        """String representation"""
        return f"NotionClient(database_id={self.database_id[:8]}...)"
