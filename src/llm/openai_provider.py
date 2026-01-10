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

    # Pricing (per 1M tokens, as of January 2026)
    PRICING = {
        "gpt-4o-mini": {"input": 0.15, "output": 0.60},
        "gpt-4o": {"input": 2.50, "output": 10.00},
        "gpt-4-turbo": {"input": 10.00, "output": 30.00},
    }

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

    def _calculate_cost(self, input_tokens: int, output_tokens: int, model: str = None) -> float:
        """
        Calculate cost for API call based on token usage.

        Args:
            input_tokens: Number of input tokens
            output_tokens: Number of output tokens
            model: Model name (defaults to self.model_name)

        Returns:
            Cost in USD
        """
        model = model or self.model_name
        pricing = self.PRICING.get(model, {"input": 2.50, "output": 10.00})  # Default to GPT-4o pricing

        input_cost = (input_tokens / 1_000_000) * pricing["input"]
        output_cost = (output_tokens / 1_000_000) * pricing["output"]

        return input_cost + output_cost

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
            search_results, source_urls = self._web_search(topic)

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

            # Calculate cost
            input_tokens = response.usage.prompt_tokens
            output_tokens = response.usage.completion_tokens
            cost = self._calculate_cost(input_tokens, output_tokens)

            print(f"[OpenAI] Research completed: {len(research_text)} characters")
            if source_urls:
                print(f"[OpenAI] Found {len(source_urls)} source URLs")
            print(f"[OpenAI] Tokens: {input_tokens} in / {output_tokens} out | Cost: ${cost:.4f}")

            return research_text.strip(), {
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "total_tokens": input_tokens + output_tokens,
                "cost": cost,
                "model": self.model_name
            }, source_urls

        except WebSearchError:
            raise
        except Exception as e:
            error_msg = f"Failed to research topic: {str(e)}"
            print(f"[OpenAI] Error: {error_msg}")
            raise WebSearchError(error_msg) from e

    def _web_search(self, query: str) -> tuple[str, list[str]]:
        """
        Perform web search using configured provider.

        Args:
            query: Search query

        Returns:
            Tuple of (formatted search results, list of source URLs)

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

    def _tavily_search(self, query: str) -> tuple[str, list[str]]:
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

            # Format results and extract URLs
            results = []
            source_urls = []
            for result in data.get('results', []):
                url_value = result.get('url', 'N/A')
                results.append(f"Title: {result.get('title', 'N/A')}")
                results.append(f"URL: {url_value}")
                results.append(f"Content: {result.get('content', 'N/A')}")
                results.append("-" * 80)

                if url_value != 'N/A':
                    source_urls.append(url_value)

            formatted_results = '\n'.join(results) if results else "No results found"
            return formatted_results, source_urls

        except Exception as e:
            raise WebSearchError(f"Tavily search failed: {str(e)}") from e

    def _serper_search(self, query: str) -> tuple[str, list[str]]:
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

            # Format results and extract URLs
            results = []
            source_urls = []
            for result in data.get('organic', []):
                url_value = result.get('link', 'N/A')
                results.append(f"Title: {result.get('title', 'N/A')}")
                results.append(f"URL: {url_value}")
                results.append(f"Snippet: {result.get('snippet', 'N/A')}")
                results.append("-" * 80)

                if url_value != 'N/A':
                    source_urls.append(url_value)

            formatted_results = '\n'.join(results) if results else "No results found"
            return formatted_results, source_urls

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
- Titles: Create 5 DIFFERENT attention-grabbing title variations, each with a different angle or approach

REMEMBER: The WRITING STYLE GUIDE above is your PRIMARY instruction. The content sources are just material to write ABOUT - but HOW you write must match the style guide EXACTLY.

OUTPUT FORMAT:
TITLE_1:
[First title variation]

TITLE_2:
[Second title variation]

TITLE_3:
[Third title variation]

TITLE_4:
[Fourth title variation]

TITLE_5:
[Fifth title variation]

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

            # Parse titles and body
            titles, body = self._parse_generated_post(generated_text)

            # Calculate cost
            input_tokens = response.usage.prompt_tokens
            output_tokens = response.usage.completion_tokens
            cost = self._calculate_cost(input_tokens, output_tokens)

            print(f"[OpenAI] Post generated - {len(titles)} titles, Body: {len(body.split())} words")
            print(f"[OpenAI] Tokens: {input_tokens} in / {output_tokens} out | Cost: ${cost:.4f}")

            return {
                'titles': titles,
                'title': titles[0] if titles else "",  # First title as default for backwards compatibility
                'body': body,
                'usage': {
                    'input_tokens': input_tokens,
                    'output_tokens': output_tokens,
                    'total_tokens': input_tokens + output_tokens,
                    'cost': cost,
                    'model': self.model_name
                }
            }

        except PostGenerationError:
            raise
        except Exception as e:
            error_msg = f"Failed to generate post: {str(e)}"
            print(f"[OpenAI] Error: {error_msg}")
            raise PostGenerationError(error_msg) from e

    def _parse_generated_post(self, generated_text: str) -> tuple[list[str], str]:
        """
        Parse generated text to extract 5 title variations and body.

        Args:
            generated_text: Raw generated text from OpenAI

        Returns:
            Tuple of (titles_list, body) where titles_list contains 5 titles

        Raises:
            PostGenerationError: If parsing fails
        """
        try:
            # Look for TITLE_1 through TITLE_5 and BODY: markers
            lines = generated_text.strip().split('\n')

            titles = []
            body = ""
            current_section = None
            current_title_num = 0

            for line in lines:
                line_stripped = line.strip()

                # Check for TITLE_N: markers (N = 1-5)
                if line_stripped.upper().startswith('TITLE_'):
                    try:
                        title_marker = line_stripped.split(':')[0]
                        title_num = int(title_marker.split('_')[1])
                        if 1 <= title_num <= 5:
                            current_section = f'title_{title_num}'
                            current_title_num = title_num
                            # Extract title from same line if present
                            title_text = ':'.join(line_stripped.split(':')[1:]).strip()
                            if title_text:
                                # Ensure we have enough slots
                                while len(titles) < title_num:
                                    titles.append("")
                                titles[title_num - 1] = title_text
                    except (IndexError, ValueError):
                        pass
                elif line_stripped.upper().startswith('BODY:'):
                    current_section = 'body'
                    # Extract body from same line if present
                    body_text = line_stripped[5:].strip()
                    if body_text:
                        body = body_text
                elif current_section and current_section.startswith('title_') and line_stripped:
                    # Add to current title if not already set
                    if current_title_num > 0 and len(titles) >= current_title_num:
                        if not titles[current_title_num - 1]:
                            titles[current_title_num - 1] = line_stripped
                    current_section = None  # Only take first line after TITLE_N:
                elif current_section == 'body':
                    body += line + '\n'

            # Clean up
            titles = [t.strip() for t in titles]
            body = body.strip()

            # Fallback: if we don't have 5 titles, try to extract from content
            if len(titles) < 5 or not all(titles):
                print("[OpenAI] Warning: Could not parse all 5 titles with markers, trying fallback")
                # Try to find any title-like content in the first few lines
                fallback_titles = []
                for line in lines[:10]:  # Check first 10 lines
                    line_stripped = line.strip()
                    if line_stripped and not line_stripped.upper().startswith('TITLE') and not line_stripped.upper().startswith('BODY'):
                        if len(line_stripped) < 200:  # Titles shouldn't be too long
                            fallback_titles.append(line_stripped)
                        if len(fallback_titles) >= 5:
                            break

                # Use fallback titles where needed
                for i in range(5):
                    if i >= len(titles) or not titles[i]:
                        if i < len(fallback_titles):
                            if i >= len(titles):
                                titles.append(fallback_titles[i])
                            else:
                                titles[i] = fallback_titles[i]
                        else:
                            # Last resort: generate generic title
                            if i >= len(titles):
                                titles.append(f"Generated Post - Variation {i+1}")
                            else:
                                titles[i] = f"Generated Post - Variation {i+1}"

            # Ensure we have exactly 5 titles
            while len(titles) < 5:
                titles.append(f"Generated Post - Variation {len(titles)+1}")
            titles = titles[:5]  # Take only first 5

            if not body:
                raise PostGenerationError("Could not extract body from generated content")

            print(f"[OpenAI] Parsed {len(titles)} titles successfully")
            for i, title in enumerate(titles, 1):
                print(f"[OpenAI]   Title {i}: {title[:60]}...")

            return titles, body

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
