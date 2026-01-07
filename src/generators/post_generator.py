"""
Post Generator Module
Orchestrates the content creation workflow: research -> analysis -> generation.
"""

import os
from datetime import datetime
from typing import Dict, Optional, List
from pathlib import Path
from ..llm.provider import BaseLLMProvider


class PostGeneratorError(Exception):
    """Base exception for post generator errors"""
    pass


class PostGenerator:
    """
    Orchestrates the post generation workflow.

    Workflow:
    1. Research topic via web search (PRIMARY source)
    2. Optionally analyze image if media is static image
    3. Use comments as contextual hints (SECONDARY source)
    4. Generate styled post matching user preferences
    """

    def __init__(self, llm_provider: BaseLLMProvider):
        """
        Initialize PostGenerator

        Args:
            llm_provider: Instance of LLM provider (Claude, OpenAI, or Gemini)
        """
        self.llm_provider = llm_provider
        print(f"[PostGenerator] Initialized with {llm_provider.get_provider_name()}")

    def generate(
        self,
        topic: str,
        comments: str = "",
        style_guide: str = "",
        tone: str = "professional",
        target_length: int = 300,
        image_path: Optional[str] = None,
        skip_research: bool = False,
        custom_research: Optional[str] = None
    ) -> Dict[str, str]:
        """
        Generate a post with the complete workflow.

        Args:
            topic: Main topic/title to write about
            comments: Extracted comments from Reddit (contextual hints)
            style_guide: User's writing style description or examples
            tone: Desired tone (professional, casual, technical, etc.)
            target_length: Target word count for post body
            image_path: Optional path to image for analysis (graphs/infographics)
            skip_research: Skip web research step (use only topic)
            custom_research: Provide custom research instead of web search

        Returns:
            Dict with keys:
                - 'title': Generated post title
                - 'body': Generated post body
                - 'research': Research findings used (for reference)
                - 'image_analysis': Image analysis if image was provided

        Raises:
            PostGeneratorError: If generation fails at any step
        """
        try:
            print(f"\n{'='*80}")
            print(f"[PostGenerator] Starting generation workflow")
            print(f"[PostGenerator] Topic: {topic}")
            print(f"[PostGenerator] Tone: {tone}, Length: {target_length} words")
            print(f"[PostGenerator] Image: {image_path if image_path else 'None'}")
            print(f"{'='*80}\n")

            # Validate inputs
            if not topic or not topic.strip():
                raise PostGeneratorError("Topic cannot be empty")

            if not style_guide or not style_guide.strip():
                raise PostGeneratorError(
                    "Style guide cannot be empty. Provide a description of your writing style."
                )

            # Step 1: Research the topic (PRIMARY source)
            research = ""
            if custom_research:
                print("[PostGenerator] Using custom research provided")
                research = custom_research
            elif not skip_research:
                print("[PostGenerator] Step 1/3: Researching topic via web search...")
                try:
                    research = self.llm_provider.research_topic(topic)
                    print(f"[PostGenerator] Research completed: {len(research)} characters")
                except Exception as e:
                    print(f"[PostGenerator] Warning: Research failed: {str(e)}")
                    print("[PostGenerator] Continuing without web research...")
                    research = f"Topic: {topic}\n\nNo web research available. Generate content based on the topic and comments."
            else:
                print("[PostGenerator] Skipping research step as requested")
                research = f"Topic: {topic}\n\nGenerate content based on the topic and comments."

            # Step 2: Analyze image if provided (for graphs/infographics)
            image_analysis = ""
            if image_path:
                print(f"[PostGenerator] Step 2/3: Analyzing image: {image_path}")
                try:
                    if not os.path.exists(image_path):
                        print(f"[PostGenerator] Warning: Image not found: {image_path}")
                    else:
                        image_analysis = self.llm_provider.analyze_image(image_path)
                        print(f"[PostGenerator] Image analysis completed: {len(image_analysis)} characters")
                        # Append image analysis to research
                        research += f"\n\nIMAGE ANALYSIS:\n{image_analysis}"
                except Exception as e:
                    print(f"[PostGenerator] Warning: Image analysis failed: {str(e)}")
                    print("[PostGenerator] Continuing without image analysis...")
            else:
                print("[PostGenerator] Step 2/3: No image to analyze, skipping...")

            # Step 3: Generate post
            step_num = "3/3" if not skip_research else "2/2"
            print(f"[PostGenerator] Step {step_num}: Generating styled post...")

            # Prepare comments (ensure not empty for prompt)
            if not comments or not comments.strip():
                comments = "No comments available for this post."

            # Generate the post
            try:
                result = self.llm_provider.generate_post(
                    topic=topic,
                    research=research,
                    comments=comments,
                    style_guide=style_guide,
                    tone=tone,
                    target_length=target_length
                )

                title = result.get('title', '')
                body = result.get('body', '')

                if not title or not body:
                    raise PostGeneratorError("Generated post is missing title or body")

                print(f"[PostGenerator] Post generated successfully!")
                print(f"[PostGenerator] Title: '{title}'")
                print(f"[PostGenerator] Body length: {len(body.split())} words")
                print(f"\n{'='*80}\n")

                return {
                    'title': title,
                    'body': body,
                    'research': research,
                    'image_analysis': image_analysis if image_analysis else None
                }

            except Exception as e:
                error_msg = f"Post generation failed: {str(e)}"
                print(f"[PostGenerator] Error: {error_msg}")
                raise PostGeneratorError(error_msg) from e

        except PostGeneratorError:
            raise
        except Exception as e:
            error_msg = f"Unexpected error in post generation workflow: {str(e)}"
            print(f"[PostGenerator] Error: {error_msg}")
            raise PostGeneratorError(error_msg) from e

    def generate_from_reddit(
        self,
        reddit_download_result: Dict,
        style_guide: str,
        tone: str = "professional",
        target_length: int = 300,
        analyze_media: bool = False,
        custom_research: Optional[str] = None
    ) -> Dict[str, str]:
        """
        Generate post directly from Reddit download result.

        Convenience method that extracts necessary info from Reddit downloader
        output and generates a post.

        Args:
            reddit_download_result: Output from RedditDownloader.download()
            style_guide: User's writing style description or examples
            tone: Desired tone
            target_length: Target word count
            analyze_media: Whether to analyze the media file if it's an image
            custom_research: Optional pre-existing research to reuse (saves API calls)

        Returns:
            Dict with title, body, research, and optional image_analysis

        Raises:
            PostGeneratorError: If generation fails
        """
        try:
            # Extract topic from Reddit result
            topic = reddit_download_result.get('title', 'Unknown Topic')

            # Load comments if available
            comments = ""
            if reddit_download_result.get('comments_saved'):
                comment_file = reddit_download_result.get('comment_filename', '')
                save_path = reddit_download_result.get('save_path', '')

                if comment_file and save_path:
                    comment_path = os.path.join(save_path, comment_file)
                    try:
                        with open(comment_path, 'r', encoding='utf-8') as f:
                            comments = f.read()
                        print(f"[PostGenerator] Loaded comments from {comment_path}")
                    except Exception as e:
                        print(f"[PostGenerator] Warning: Could not load comments: {str(e)}")

            # Determine if we should analyze media
            image_path = None
            if analyze_media:
                media_file = reddit_download_result.get('media_filename', '')
                save_path = reddit_download_result.get('save_path', '')

                if media_file and save_path:
                    full_media_path = os.path.join(save_path, media_file)

                    # Check if it's an image (not video)
                    image_extensions = {'.jpg', '.jpeg', '.png', '.gif', '.webp'}
                    file_ext = Path(media_file).suffix.lower()

                    if file_ext in image_extensions:
                        image_path = full_media_path
                        print(f"[PostGenerator] Will analyze image: {media_file}")
                    else:
                        print(f"[PostGenerator] Media is video ({file_ext}), skipping analysis (per core rules)")

            # Generate the post
            result = self.generate(
                topic=topic,
                comments=comments,
                style_guide=style_guide,
                tone=tone,
                target_length=target_length,
                image_path=image_path,
                custom_research=custom_research  # Pass custom research if provided
            )

            # Save research and post to the same folder as download
            save_path = reddit_download_result.get('save_path', '')
            if save_path and os.path.exists(save_path):
                try:
                    # Extract prefix and timestamp from media filename or folder name
                    media_filename = reddit_download_result.get('media_filename', '')

                    # Get prefix_timestamp from media filename or folder name
                    if media_filename:
                        # Example: reddit_content_20260105_163143_Title.mp4
                        # Extract: reddit_content_20260105_163143
                        base_name = os.path.splitext(media_filename)[0]
                        parts = base_name.split('_')
                        if len(parts) >= 3:
                            # Get prefix and timestamp (first N-1 parts before title)
                            prefix_timestamp = '_'.join(parts[:-1])  # Remove title part
                        else:
                            prefix_timestamp = base_name
                    else:
                        # Fallback: use folder name
                        folder_name = os.path.basename(save_path)
                        prefix_timestamp = folder_name

                    # Save research
                    if result.get('research'):
                        research_file = os.path.join(save_path, f'{prefix_timestamp}_research.txt')
                        with open(research_file, 'w', encoding='utf-8') as f:
                            f.write("=" * 80 + "\n")
                            f.write("WEB RESEARCH FINDINGS\n")
                            f.write(f"Topic: {topic}\n")
                            f.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                            f.write("=" * 80 + "\n\n")
                            f.write(result['research'])
                        print(f"[PostGenerator] Research saved to: {research_file}")

                    # Save generated post
                    post_file = os.path.join(save_path, f'{prefix_timestamp}_post.txt')
                    with open(post_file, 'w', encoding='utf-8') as f:
                        f.write("=" * 80 + "\n")
                        f.write("GENERATED POST\n")
                        f.write(f"Topic: {topic}\n")
                        f.write(f"Tone: {tone}\n")
                        f.write(f"Target Length: {target_length} words\n")
                        f.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                        f.write("=" * 80 + "\n\n")
                        f.write(f"TITLE:\n{result['title']}\n\n")
                        f.write("=" * 80 + "\n\n")
                        f.write(f"BODY:\n{result['body']}\n")
                    print(f"[PostGenerator] Post saved to: {post_file}")

                except Exception as e:
                    print(f"[PostGenerator] Warning: Could not save research/post: {str(e)}")
                    # Don't fail the whole operation if saving fails

            return result

        except Exception as e:
            error_msg = f"Failed to generate from Reddit result: {str(e)}"
            print(f"[PostGenerator] Error: {error_msg}")
            raise PostGeneratorError(error_msg) from e

    def preview_research(self, topic: str) -> str:
        """
        Preview research results without generating the full post.

        Useful for checking what information will be used before generation.

        Args:
            topic: Topic to research

        Returns:
            Research findings

        Raises:
            PostGeneratorError: If research fails
        """
        try:
            print(f"[PostGenerator] Previewing research for: {topic}")
            research = self.llm_provider.research_topic(topic)
            print(f"[PostGenerator] Research preview completed: {len(research)} characters")
            return research

        except Exception as e:
            error_msg = f"Research preview failed: {str(e)}"
            print(f"[PostGenerator] Error: {error_msg}")
            raise PostGeneratorError(error_msg) from e

    def validate_style_guide(self, style_guide: str) -> bool:
        """
        Validate that style guide is adequate.

        Args:
            style_guide: User's style guide text

        Returns:
            True if valid, False otherwise
        """
        if not style_guide or not style_guide.strip():
            return False

        # Check minimum length (at least 20 characters for meaningful guidance)
        if len(style_guide.strip()) < 20:
            return False

        return True

    def get_provider_info(self) -> Dict[str, str]:
        """
        Get information about the current LLM provider.

        Returns:
            Dict with provider name and model
        """
        return {
            'provider': self.llm_provider.get_provider_name(),
            'model': self.llm_provider.model_name
        }


# Convenience function for simple usage
def generate_post(
    llm_provider: BaseLLMProvider,
    topic: str,
    comments: str = "",
    style_guide: str = "",
    tone: str = "professional",
    target_length: int = 300,
    image_path: Optional[str] = None
) -> Dict[str, str]:
    """
    Convenience function to generate a post.

    Args:
        llm_provider: Instance of LLM provider
        topic: Main topic/title
        comments: Extracted comments (contextual hints)
        style_guide: User's writing style
        tone: Desired tone
        target_length: Target word count
        image_path: Optional image to analyze

    Returns:
        Dict with title, body, research, and optional image_analysis
    """
    generator = PostGenerator(llm_provider)
    return generator.generate(
        topic=topic,
        comments=comments,
        style_guide=style_guide,
        tone=tone,
        target_length=target_length,
        image_path=image_path
    )
