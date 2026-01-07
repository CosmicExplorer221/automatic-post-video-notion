"""
Claude LLM Provider Implementation
Uses Anthropic SDK with native web search tool and vision capabilities.
Requires Claude 4.5+ models for web search support.
"""

import os
import base64
from typing import Dict, Optional
from pathlib import Path
import anthropic
from .provider import (
    BaseLLMProvider,
    WebSearchError,
    ImageAnalysisError,
    PostGenerationError
)


class ClaudeProvider(BaseLLMProvider):
    """
    Claude implementation of LLM provider.

    Features:
    - Web search using Claude's native web_search_20250305 tool (Claude 4.5+)
    - Vision for image analysis
    - Advanced post generation with style matching
    """

    # Default models (as of January 2026)
    DEFAULT_MODEL = "claude-haiku-4-5-20251001"  # Claude 4.5 Haiku - Cheapest, great quality
    VISION_MODEL = "claude-sonnet-4-5-20250929"  # Claude 4.5 Sonnet - Best for vision

    def __init__(self, api_key: str, model_name: Optional[str] = None):
        """
        Initialize Claude provider

        Args:
            api_key: Anthropic API key
            model_name: Optional model override (defaults to Sonnet 4.5)
        """
        super().__init__(api_key, model_name or self.DEFAULT_MODEL)
        self.client = anthropic.Anthropic(api_key=self.api_key)

    def research_topic(self, topic: str) -> str:
        """
        Research topic using Claude's native web search tool.

        Uses Claude's web_search_20250305 tool to gather and
        synthesize current information about the topic. Claude will
        automatically perform web searches as needed (max 5 searches).

        Args:
            topic: Topic to research (typically video title)

        Returns:
            Synthesized research findings with citations

        Raises:
            WebSearchError: If search fails
        """
        try:
            print(f"[Claude] Researching topic: {topic}")
            print(f"[Claude] Web search enabled (max 5 searches, $10/1000 searches)")

            # Create prompt for research
            research_prompt = f"""Research this topic using web search and provide comprehensive findings:

Topic: {topic}

Instructions:
1. Search the web for current, relevant information about this topic
2. Focus on factual information, statistics, and expert opinions
3. Identify key themes, trends, and notable discussions
4. Synthesize findings into a cohesive summary (300-500 words)
5. Include specific examples and data points where relevant

Format your response as a research summary that can be used as the primary source for creating content."""

            # Call Claude with web search enabled
            response = self.client.messages.create(
                model=self.model_name,
                max_tokens=4096,
                messages=[{
                    "role": "user",
                    "content": research_prompt
                }],
                # Enable web search tool (Claude 4.5+)
                tools=[{
                    "type": "web_search_20250305",
                    "name": "web_search",
                    "max_uses": 5  # Limit searches to control costs
                }]
            )

            # Extract research content
            research_text = ""
            for block in response.content:
                if block.type == "text":
                    research_text += block.text

            if not research_text.strip():
                raise WebSearchError("No research results returned from Claude")

            print(f"[Claude] Research completed: {len(research_text)} characters")
            return research_text.strip()

        except anthropic.APIError as e:
            error_msg = f"Anthropic API error during research: {str(e)}"
            print(f"[Claude] Error: {error_msg}")

            # Check if error is related to web search permissions
            if "web_search" in str(e).lower() or "tool" in str(e).lower():
                print(f"[Claude] HINT: Web search may not be enabled for your organization.")
                print(f"[Claude] Solution: Ask admin to enable in Console, or use Gemini provider.")

            raise WebSearchError(error_msg) from e
        except Exception as e:
            error_msg = f"Failed to research topic: {str(e)}"
            print(f"[Claude] Error: {error_msg}")
            raise WebSearchError(error_msg) from e

    def analyze_image(self, image_path: str) -> str:
        """
        Analyze image using Claude's vision capability.

        Args:
            image_path: Path to image file

        Returns:
            Detailed description of image content

        Raises:
            ImageAnalysisError: If analysis fails
        """
        try:
            print(f"[Claude] Analyzing image: {image_path}")

            # Validate image exists
            if not os.path.exists(image_path):
                raise FileNotFoundError(f"Image not found: {image_path}")

            # Read and encode image
            with open(image_path, 'rb') as f:
                image_data = base64.standard_b64encode(f.read()).decode('utf-8')

            # Detect image format
            image_ext = Path(image_path).suffix.lower()
            media_type_map = {
                '.jpg': 'image/jpeg',
                '.jpeg': 'image/jpeg',
                '.png': 'image/png',
                '.gif': 'image/gif',
                '.webp': 'image/webp'
            }
            media_type = media_type_map.get(image_ext, 'image/jpeg')

            # Create vision prompt
            vision_prompt = """Analyze this image in detail and describe:

1. Type of visual (graph, chart, infographic, screenshot, photo, etc.)
2. Key information or data presented
3. Notable trends, patterns, or insights visible
4. Any text or labels that provide context
5. Overall message or purpose of the image

Provide a comprehensive description that would help someone understand the image without seeing it."""

            # Call Claude with vision
            response = self.client.messages.create(
                model=self.VISION_MODEL,
                max_tokens=2048,
                messages=[{
                    "role": "user",
                    "content": [
                        {
                            "type": "image",
                            "source": {
                                "type": "base64",
                                "media_type": media_type,
                                "data": image_data
                            }
                        },
                        {
                            "type": "text",
                            "text": vision_prompt
                        }
                    ]
                }]
            )

            # Extract description
            description = ""
            for block in response.content:
                if block.type == "text":
                    description += block.text

            if not description.strip():
                raise ImageAnalysisError("No description returned from Claude")

            print(f"[Claude] Image analysis completed: {len(description)} characters")
            return description.strip()

        except FileNotFoundError as e:
            print(f"[Claude] Error: {str(e)}")
            raise ImageAnalysisError(str(e)) from e
        except anthropic.APIError as e:
            error_msg = f"Anthropic API error during image analysis: {str(e)}"
            print(f"[Claude] Error: {error_msg}")
            raise ImageAnalysisError(error_msg) from e
        except Exception as e:
            error_msg = f"Failed to analyze image: {str(e)}"
            print(f"[Claude] Error: {error_msg}")
            raise ImageAnalysisError(error_msg) from e

    def generate_post(
        self,
        topic: str,
        research: str,
        comments: str,
        style_guide: str,
        tone: str,
        target_length: int
    ) -> Dict[str, str]:
        """
        Generate styled post using research and comments.

        Args:
            topic: Main topic/title
            research: Web research findings (PRIMARY source)
            comments: Extracted comments (SECONDARY/contextual)
            style_guide: User's writing style description or examples
            tone: Desired tone
            target_length: Target word count

        Returns:
            Dict with 'title' and 'body' keys

        Raises:
            PostGenerationError: If generation fails
        """
        try:
            print(f"[Claude] Generating post for topic: {topic}")
            print(f"[Claude] Target: {target_length} words, Tone: {tone}")

            # Validate inputs
            if not self.validate_style_guide(style_guide):
                raise PostGenerationError("Style guide cannot be empty")
            if not self.validate_tone(tone):
                print(f"[Claude] Warning: Unrecognized tone '{tone}', proceeding anyway")

            # Build comprehensive prompt with STYLE GUIDE FIRST
            generation_prompt = f"""You are a professional content writer. Your PRIMARY task is to follow the WRITING STYLE GUIDE EXACTLY.

=== MANDATORY WRITING STYLE GUIDE (FOLLOW PRECISELY) ===
{style_guide}

CRITICAL FORMATTING RULES - YOU MUST OBEY THESE:
1. **STRUCTURE**: If the guide specifies numbered structure options (like "1)", "2)", "3)"), you MUST pick ONE and follow its EXACT format:
   - If it says "Hook → bullets → CTA", you MUST use actual bullet points or arrows (↳ or -)
   - If it says "Hook → paragraphs → CTA", each paragraph MUST be the specified sentence count
   - If it says "single paragraph story", write EXACTLY one paragraph
2. **WORD COUNT**: If the guide specifies a word count range (e.g., "40-200 words"), stay WITHIN that range
3. **FORMATTING ELEMENTS**: If the guide mentions arrows (↳), bullets (-), emojis, line breaks - USE THEM as specified
4. **CTA/TAKEAWAY**: If the guide requires a CTA or takeaway line, END with one (not in the middle)
5. **TONE & VOICE**: Match the exact tone described (concise, reflective, neutral, etc.)

REMEMBER: Words like "flexible" or "recipe" in the guide mean flexible CONTENT, NOT flexible STRUCTURE. The structure format is MANDATORY.

EXAMPLES OF CORRECT STRUCTURE FORMATTING:
- If choosing "Hook → bullets → CTA" structure:
  Your hook here.

  ↳ First bullet point here
  ↳ Second bullet point here
  ↳ Third bullet point here

  Final CTA or takeaway line here.

- If choosing "Hook → paragraphs → CTA" structure:
  Your hook here.

  First paragraph with 1-2 sentences. Second sentence if needed.

  Second paragraph with 1-2 sentences. Maybe another sentence.

  Final CTA line here.

- If choosing "single paragraph story" structure:
  Your complete story in one paragraph with all details flowing naturally, ending with the takeaway or lesson learned.

NOW, based on the style guide structure options above, pick ONE structure and use it EXACTLY.

=== CONTENT SOURCES ===

TOPIC: {topic}

WEB RESEARCH (Use as primary factual source):
{research}

REDDIT COMMENTS (Use for context and angles only):
{comments}

=== GENERATION REQUIREMENTS ===
- Tone: {tone}
- Target word count: {target_length} words (RESPECT the range in style guide if specified)
- Content: Base on web research findings, use comments for interesting angles
- Title: Create attention-grabbing title matching the style guide

REMEMBER: The WRITING STYLE GUIDE above is your PRIMARY instruction. The content sources are just material to write ABOUT - but HOW you write must match the style guide EXACTLY.

OUTPUT FORMAT:
TITLE:
[Your title here]

BODY:
[Your post body here - MUST follow style guide formatting]

Generate the post now, following the style guide precisely."""

            # Call Claude for generation
            response = self.client.messages.create(
                model=self.model_name,
                max_tokens=8192,
                temperature=0.7,  # Slightly creative
                messages=[{
                    "role": "user",
                    "content": generation_prompt
                }]
            )

            # Extract generated content
            generated_text = ""
            for block in response.content:
                if block.type == "text":
                    generated_text += block.text

            if not generated_text.strip():
                raise PostGenerationError("No content generated by Claude")

            # Parse title and body
            title, body = self._parse_generated_post(generated_text)

            print(f"[Claude] Post generated - Title: {len(title)} chars, Body: {len(body.split())} words")

            return {
                'title': title,
                'body': body
            }

        except anthropic.APIError as e:
            error_msg = f"Anthropic API error during post generation: {str(e)}"
            print(f"[Claude] Error: {error_msg}")
            raise PostGenerationError(error_msg) from e
        except PostGenerationError:
            raise
        except Exception as e:
            error_msg = f"Failed to generate post: {str(e)}"
            print(f"[Claude] Error: {error_msg}")
            raise PostGenerationError(error_msg) from e

    def _parse_generated_post(self, generated_text: str) -> tuple[str, str]:
        """
        Parse generated text to extract title and body.

        Args:
            generated_text: Raw generated text from Claude

        Returns:
            Tuple of (title, body)

        Raises:
            PostGenerationError: If parsing fails
        """
        try:
            # Look for TITLE: and BODY: markers
            lines = generated_text.strip().split('\n')

            title = ""
            body = ""
            current_section = None

            for line in lines:
                line_stripped = line.strip()

                if line_stripped.upper().startswith('TITLE:'):
                    current_section = 'title'
                    # Extract title from same line if present
                    title_text = line_stripped[6:].strip()
                    if title_text:
                        title = title_text
                elif line_stripped.upper().startswith('BODY:'):
                    current_section = 'body'
                    # Extract body from same line if present
                    body_text = line_stripped[5:].strip()
                    if body_text:
                        body = body_text
                elif current_section == 'title' and line_stripped:
                    title = line_stripped
                    current_section = None  # Only take first line after TITLE:
                elif current_section == 'body':
                    body += line + '\n'

            # Clean up
            title = title.strip()
            body = body.strip()

            # Fallback: if no markers found, try simple split
            if not title or not body:
                print("[Claude] Warning: Could not parse with markers, trying fallback")
                parts = generated_text.strip().split('\n\n', 1)
                if len(parts) == 2:
                    title = parts[0].strip()
                    body = parts[1].strip()
                else:
                    # Last resort: use topic as title, all text as body
                    title = "Generated Post"
                    body = generated_text.strip()

            if not title:
                raise PostGenerationError("Could not extract title from generated content")
            if not body:
                raise PostGenerationError("Could not extract body from generated content")

            return title, body

        except Exception as e:
            raise PostGenerationError(f"Failed to parse generated post: {str(e)}") from e

    def test_connection(self) -> bool:
        """
        Test API connection with a simple request.

        Returns:
            True if connection successful, False otherwise
        """
        try:
            response = self.client.messages.create(
                model=self.model_name,
                max_tokens=10,
                messages=[{
                    "role": "user",
                    "content": "Hi"
                }]
            )
            return response.content is not None
        except Exception as e:
            print(f"[Claude] Connection test failed: {str(e)}")
            return False
