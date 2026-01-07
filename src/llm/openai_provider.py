"""
OpenAI LLM Provider Implementation
Uses OpenAI SDK with function calling for web search and vision capabilities.
"""

import os
import base64
from typing import Dict, Optional
from pathlib import Path
import json
import requests
from openai import OpenAI
from .provider import (
    BaseLLMProvider,
    WebSearchError,
    ImageAnalysisError,
    PostGenerationError
)


class OpenAIProvider(BaseLLMProvider):
    """
    OpenAI implementation of LLM provider.

    Features:
    - Web search using function calling with Tavily/Serper API
    - Vision using GPT-4 Vision
    - Advanced post generation with style matching
    """

    # Default models
    DEFAULT_MODEL = "gpt-4o"
    VISION_MODEL = "gpt-4o"

    def __init__(
        self,
        api_key: str,
        model_name: Optional[str] = None,
        search_api_key: Optional[str] = None,
        search_provider: str = "tavily"
    ):
        """
        Initialize OpenAI provider

        Args:
            api_key: OpenAI API key
            model_name: Optional model override (defaults to GPT-4o)
            search_api_key: API key for web search (Tavily or Serper)
            search_provider: Search provider to use ('tavily' or 'serper')
        """
        super().__init__(api_key, model_name or self.DEFAULT_MODEL)
        self.client = OpenAI(api_key=self.api_key)
        self.search_api_key = search_api_key
        self.search_provider = search_provider.lower()

        # Validate search provider
        if self.search_provider not in ['tavily', 'serper']:
            raise ValueError(f"Unsupported search provider: {search_provider}")

    def research_topic(self, topic: str) -> str:
        """
        Research topic using web search via function calling.

        Uses Tavily or Serper API for web search, then synthesizes findings.

        Args:
            topic: Topic to research

        Returns:
            Synthesized research findings

        Raises:
            WebSearchError: If search fails
        """
        try:
            print(f"[OpenAI] Researching topic: {topic}")

            if not self.search_api_key:
                raise WebSearchError(
                    f"{self.search_provider.title()} API key required for web search. "
                    "Provide search_api_key when initializing OpenAIProvider."
                )

            # Perform web search
            search_results = self._web_search(topic)

            if not search_results:
                raise WebSearchError("No search results found")

            # Use GPT to synthesize findings
            synthesis_prompt = f"""Research topic: {topic}

Web search results:
{search_results}

Based on these search results, provide a comprehensive research summary (300-500 words) that:
1. Synthesizes the key information and findings
2. Highlights important statistics and data points
3. Identifies main themes and trends
4. Includes specific examples where relevant
5. Organizes information in a coherent narrative

Focus on factual, current information that would be valuable for creating content."""

            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=[
                    {
                        "role": "system",
                        "content": "You are a research assistant that synthesizes web search results into comprehensive, well-organized summaries."
                    },
                    {
                        "role": "user",
                        "content": synthesis_prompt
                    }
                ],
                temperature=0.5,
                max_tokens=2048
            )

            research_text = response.choices[0].message.content

            if not research_text or not research_text.strip():
                raise WebSearchError("No research summary generated")

            print(f"[OpenAI] Research completed: {len(research_text)} characters")
            return research_text.strip()

        except WebSearchError:
            raise
        except Exception as e:
            error_msg = f"Failed to research topic: {str(e)}"
            print(f"[OpenAI] Error: {error_msg}")
            raise WebSearchError(error_msg) from e

    def _web_search(self, query: str) -> str:
        """
        Perform web search using configured provider.

        Args:
            query: Search query

        Returns:
            Formatted search results

        Raises:
            WebSearchError: If search fails
        """
        try:
            if self.search_provider == 'tavily':
                return self._tavily_search(query)
            elif self.search_provider == 'serper':
                return self._serper_search(query)
            else:
                raise WebSearchError(f"Unknown search provider: {self.search_provider}")

        except Exception as e:
            raise WebSearchError(f"Web search failed: {str(e)}") from e

    def _tavily_search(self, query: str) -> str:
        """Search using Tavily API"""
        try:
            url = "https://api.tavily.com/search"
            payload = {
                "api_key": self.search_api_key,
                "query": query,
                "search_depth": "advanced",
                "max_results": 5
            }

            response = requests.post(url, json=payload, timeout=30)
            response.raise_for_status()
            data = response.json()

            # Format results
            results = []
            for result in data.get('results', []):
                results.append(f"Title: {result.get('title', 'N/A')}")
                results.append(f"URL: {result.get('url', 'N/A')}")
                results.append(f"Content: {result.get('content', 'N/A')}")
                results.append("-" * 80)

            return '\n'.join(results) if results else "No results found"

        except Exception as e:
            raise WebSearchError(f"Tavily search failed: {str(e)}") from e

    def _serper_search(self, query: str) -> str:
        """Search using Serper API"""
        try:
            url = "https://google.serper.dev/search"
            headers = {
                "X-API-KEY": self.search_api_key,
                "Content-Type": "application/json"
            }
            payload = {
                "q": query,
                "num": 5
            }

            response = requests.post(url, json=payload, headers=headers, timeout=30)
            response.raise_for_status()
            data = response.json()

            # Format results
            results = []
            for result in data.get('organic', []):
                results.append(f"Title: {result.get('title', 'N/A')}")
                results.append(f"URL: {result.get('link', 'N/A')}")
                results.append(f"Snippet: {result.get('snippet', 'N/A')}")
                results.append("-" * 80)

            return '\n'.join(results) if results else "No results found"

        except Exception as e:
            raise WebSearchError(f"Serper search failed: {str(e)}") from e

    def analyze_image(self, image_path: str) -> str:
        """
        Analyze image using GPT-4 Vision.

        Args:
            image_path: Path to image file

        Returns:
            Detailed description of image content

        Raises:
            ImageAnalysisError: If analysis fails
        """
        try:
            print(f"[OpenAI] Analyzing image: {image_path}")

            # Validate image exists
            if not os.path.exists(image_path):
                raise FileNotFoundError(f"Image not found: {image_path}")

            # Read and encode image
            with open(image_path, 'rb') as f:
                image_data = base64.b64encode(f.read()).decode('utf-8')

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

            # Call GPT-4 Vision
            response = self.client.chat.completions.create(
                model=self.VISION_MODEL,
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "text",
                                "text": vision_prompt
                            },
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:{media_type};base64,{image_data}"
                                }
                            }
                        ]
                    }
                ],
                max_tokens=2048
            )

            description = response.choices[0].message.content

            if not description or not description.strip():
                raise ImageAnalysisError("No description returned from OpenAI")

            print(f"[OpenAI] Image analysis completed: {len(description)} characters")
            return description.strip()

        except FileNotFoundError as e:
            print(f"[OpenAI] Error: {str(e)}")
            raise ImageAnalysisError(str(e)) from e
        except Exception as e:
            error_msg = f"Failed to analyze image: {str(e)}"
            print(f"[OpenAI] Error: {error_msg}")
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
            print(f"[OpenAI] Generating post for topic: {topic}")
            print(f"[OpenAI] Target: {target_length} words, Tone: {tone}")

            # Validate inputs
            if not self.validate_style_guide(style_guide):
                raise PostGenerationError("Style guide cannot be empty")
            if not self.validate_tone(tone):
                print(f"[OpenAI] Warning: Unrecognized tone '{tone}', proceeding anyway")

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

            # Call OpenAI for generation
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=[
                    {
                        "role": "system",
                        "content": "You are an expert content writer who creates engaging posts that match specific writing styles."
                    },
                    {
                        "role": "user",
                        "content": generation_prompt
                    }
                ],
                temperature=0.7,
                max_tokens=4096
            )

            generated_text = response.choices[0].message.content

            if not generated_text or not generated_text.strip():
                raise PostGenerationError("No content generated by OpenAI")

            # Parse title and body
            title, body = self._parse_generated_post(generated_text)

            print(f"[OpenAI] Post generated - Title: {len(title)} chars, Body: {len(body.split())} words")

            return {
                'title': title,
                'body': body
            }

        except PostGenerationError:
            raise
        except Exception as e:
            error_msg = f"Failed to generate post: {str(e)}"
            print(f"[OpenAI] Error: {error_msg}")
            raise PostGenerationError(error_msg) from e

    def _parse_generated_post(self, generated_text: str) -> tuple[str, str]:
        """
        Parse generated text to extract title and body.

        Args:
            generated_text: Raw generated text from OpenAI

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
                    title_text = line_stripped[6:].strip()
                    if title_text:
                        title = title_text
                elif line_stripped.upper().startswith('BODY:'):
                    current_section = 'body'
                    body_text = line_stripped[5:].strip()
                    if body_text:
                        body = body_text
                elif current_section == 'title' and line_stripped:
                    title = line_stripped
                    current_section = None
                elif current_section == 'body':
                    body += line + '\n'

            # Clean up
            title = title.strip()
            body = body.strip()

            # Fallback: if no markers found, try simple split
            if not title or not body:
                print("[OpenAI] Warning: Could not parse with markers, trying fallback")
                parts = generated_text.strip().split('\n\n', 1)
                if len(parts) == 2:
                    title = parts[0].strip()
                    body = parts[1].strip()
                else:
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
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=[{"role": "user", "content": "Hi"}],
                max_tokens=10
            )
            return response.choices[0].message.content is not None
        except Exception as e:
            print(f"[OpenAI] Connection test failed: {str(e)}")
            return False
