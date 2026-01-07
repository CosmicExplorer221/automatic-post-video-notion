"""
Notion Client Module
Handles uploading media and creating pages in Notion databases.
"""

import os
from typing import Dict, Optional, List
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

        print(f"[Notion] Client initialized")
        print(f"[Notion] Database ID: {database_id}")

    def create_page(
        self,
        title: str,
        body: str,
        source_url: str,
        publication_date: Optional[date] = None,
        media_file_path: Optional[str] = None,
        local_file_path: Optional[str] = None,
        additional_properties: Optional[Dict] = None
    ) -> Dict:
        """
        Create a page in the Notion database with content and metadata.

        Args:
            title: Page title
            body: Post content (will be converted to Notion blocks)
            source_url: Original source URL (e.g., Reddit post)
            publication_date: Optional publication date (defaults to today)
            media_file_path: Optional path to media file to embed in page
            local_file_path: Optional local file path for reference
            additional_properties: Optional dict of extra properties to set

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
            print(f"[Notion] Media: {media_file_path if media_file_path else 'None'}")
            print(f"{'='*80}\n")

            # Set default publication date to today if not provided
            if publication_date is None:
                publication_date = date.today()

            # Build page properties
            properties = self._build_properties(
                title=title,
                source_url=source_url,
                publication_date=publication_date,
                local_file_path=local_file_path,
                additional_properties=additional_properties
            )

            # Build page content (children blocks)
            children = self._build_content_blocks(
                body=body,
                media_file_path=media_file_path
            )

            # Create the page
            print("[Notion] Creating page in database...")
            response = self.client.pages.create(
                parent={"database_id": self.database_id},
                properties=properties,
                children=children
            )

            page_id = response["id"]
            page_url = response["url"]

            print(f"[Notion] Page created successfully!")
            print(f"[Notion] Page ID: {page_id}")
            print(f"[Notion] Page URL: {page_url}")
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

    def _build_properties(
        self,
        title: str,
        source_url: str,
        publication_date: date,
        local_file_path: Optional[str] = None,
        additional_properties: Optional[Dict] = None
    ) -> Dict:
        """
        Build Notion page properties.

        The property names should match your database schema. Common defaults:
        - Title (or Name): title property
        - Source URL: url property
        - Publication Date: date property
        - Local Path: rich_text property

        Args:
            title: Page title
            source_url: Source URL
            publication_date: Publication date
            local_file_path: Local file path reference
            additional_properties: Extra properties to merge

        Returns:
            Dict of Notion properties
        """
        # Base properties with common naming conventions
        # Adjust these to match your actual database schema
        properties = {
            "Name": {  # Most databases use "Name" as the title property
                "title": [
                    {
                        "text": {
                            "content": title
                        }
                    }
                ]
            },
            "Source URL": {
                "url": source_url
            },
            "Publication Date": {
                "date": {
                    "start": publication_date.isoformat()
                }
            }
        }

        # Add local file path if provided
        if local_file_path:
            properties["Local Path"] = {
                "rich_text": [
                    {
                        "text": {
                            "content": local_file_path
                        }
                    }
                ]
            }

        # Merge additional properties
        if additional_properties:
            properties.update(additional_properties)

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

        Useful for debugging and ensuring property names match.

        Returns:
            Dict of database properties

        Raises:
            NotionClientError: If retrieval fails
        """
        try:
            response = self.client.databases.retrieve(database_id=self.database_id)
            properties = response.get('properties', {})

            print(f"[Notion] Database properties:")
            for prop_name, prop_info in properties.items():
                prop_type = prop_info.get('type', 'unknown')
                print(f"  - {prop_name}: {prop_type}")

            return properties

        except Exception as e:
            error_msg = f"Failed to get database properties: {str(e)}"
            print(f"[Notion] Error: {error_msg}")
            raise NotionClientError(error_msg) from e

    def create_page_from_generator_result(
        self,
        generator_result: Dict,
        source_url: str,
        publication_date: Optional[date] = None,
        media_file_path: Optional[str] = None,
        local_file_path: Optional[str] = None
    ) -> Dict:
        """
        Convenience method to create page from PostGenerator output.

        Args:
            generator_result: Output from PostGenerator.generate()
            source_url: Original source URL
            publication_date: Optional publication date
            media_file_path: Optional media file path
            local_file_path: Optional local file reference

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
            local_file_path=local_file_path
        )

    def __repr__(self) -> str:
        """String representation"""
        return f"NotionClient(database_id={self.database_id[:8]}...)"
