"""
Gemini LLM Provider Implementation
Uses NEW Google GenAI SDK (google.genai) with native Google Search grounding and vision.
Migrated from deprecated google.generativeai to google.genai (GA as of May 2025).
"""

import os
from typing import Dict, Optional
from pathlib import Path
from google import genai
from google.genai.types import (
    GenerateContentConfig,
    HarmCategory,
    HarmBlockThreshold,
    SafetySetting,
    Tool,
    GoogleSearch,
)
from .provider import (
    BaseLLMProvider,
    WebSearchError,
    ImageAnalysisError,
    PostGenerationError
)


class GeminiProvider(BaseLLMProvider):
    """
    Google Gemini implementation of LLM provider.

    Features:
    - Web search using native Google Search grounding
    - Vision using Gemini's multimodal capabilities
    - Advanced post generation with style matching

    Uses the new google.genai SDK (GA since May 2025).
    """

    # Default models
    DEFAULT_MODEL = "gemini-2.5-flash"
    VISION_MODEL = "gemini-2.5-flash"

    # Pricing (per 1M tokens, as of January 2026)
    PRICING = {
        "gemini-2.5-flash": {"input": 0.10, "output": 0.40},
        "gemini-1.5-flash": {"input": 0.075, "output": 0.30},
        "gemini-1.5-pro": {"input": 1.25, "output": 5.00},
    }

    def __init__(self, api_key: str, model_name: Optional[str] = None):
        """
        Initialize Gemini provider with NEW google.genai SDK

        Args:
            api_key: Google AI API key
            model_name: Optional model override (defaults to Gemini 2.5 Flash)
        """
        super().__init__(api_key, model_name or self.DEFAULT_MODEL)

        # Initialize client with new SDK
        self.client = genai.Client(api_key=self.api_key)

        # Safety settings with BLOCK_NONE for all categories
        # Includes CIVIC_INTEGRITY which was missing before
        self.safety_settings = [
            SafetySetting(
                category=HarmCategory.HARM_CATEGORY_HATE_SPEECH,
                threshold=HarmBlockThreshold.BLOCK_NONE,
            ),
            SafetySetting(
                category=HarmCategory.HARM_CATEGORY_HARASSMENT,
                threshold=HarmBlockThreshold.BLOCK_NONE,
            ),
            SafetySetting(
                category=HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT,
                threshold=HarmBlockThreshold.BLOCK_NONE,
            ),
            SafetySetting(
                category=HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT,
                threshold=HarmBlockThreshold.BLOCK_NONE,
            ),
            SafetySetting(
                category=HarmCategory.HARM_CATEGORY_CIVIC_INTEGRITY,
                threshold=HarmBlockThreshold.BLOCK_NONE,
            ),
        ]

        print(f"[Gemini] Initialized with NEW google.genai SDK (model: {self.model_name})")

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
        pricing = self.PRICING.get(model, {"input": 0.10, "output": 0.40})  # Default to 2.5 Flash pricing

        input_cost = (input_tokens / 1_000_000) * pricing["input"]
        output_cost = (output_tokens / 1_000_000) * pricing["output"]

        return input_cost + output_cost

    def research_topic(self, topic: str) -> str:
        """
        Research topic using Google Search grounding.

        Gemini natively integrates with Google Search for grounded responses.

        Args:
            topic: Topic to research

        Returns:
            Synthesized research findings

        Raises:
            WebSearchError: If search fails
        """
        try:
            print(f"[Gemini] Researching topic with Google Search: {topic}")

            # Create research prompt
            research_prompt = f"""Research this topic using Google Search and provide comprehensive findings:

Topic: {topic}

Instructions:
1. Search for current, relevant information about this topic
2. Focus on factual information, statistics, and expert opinions
3. Identify key themes, trends, and notable discussions
4. Synthesize findings into a cohesive summary (300-500 words)
5. Include specific examples and data points where relevant

Format your response as a research summary that can be used as the primary source for creating content."""

            # Generate with grounding enabled (new SDK)
            response = self.client.models.generate_content(
                model=self.model_name,
                contents=research_prompt,
                config=GenerateContentConfig(
                    temperature=0.5,
                    max_output_tokens=2048,
                    safety_settings=self.safety_settings,
                    tools=[Tool(google_search=GoogleSearch())],  # Enable Google Search
                )
            )

            # Extract text from response
            research_text = response.text.strip() if hasattr(response, 'text') else ""

            if not research_text:
                raise WebSearchError("No research results returned from Gemini")

            # Extract source URLs from grounding metadata
            source_urls = []
            if hasattr(response, 'grounding_metadata') and response.grounding_metadata:
                try:
                    # Gemini grounding metadata structure
                    metadata = response.grounding_metadata
                    if hasattr(metadata, 'grounding_chunks'):
                        for chunk in metadata.grounding_chunks:
                            if hasattr(chunk, 'web') and hasattr(chunk.web, 'uri'):
                                source_urls.append(chunk.web.uri)
                    elif hasattr(metadata, 'web_search_queries'):
                        # Alternative: extract from search queries metadata
                        pass  # URLs not directly available here
                except Exception as e:
                    print(f"[Gemini] Warning: Could not extract source URLs: {e}")

            # Calculate cost
            usage = response.usage_metadata
            input_tokens = usage.prompt_token_count
            output_tokens = usage.candidates_token_count
            cost = self._calculate_cost(input_tokens, output_tokens)

            print(f"[Gemini] Research completed: {len(research_text)} characters")
            if source_urls:
                print(f"[Gemini] Found {len(source_urls)} source URLs")
            print(f"[Gemini] Tokens: {input_tokens} in / {output_tokens} out | Cost: ${cost:.4f}")

            return research_text, {
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "total_tokens": input_tokens + output_tokens,
                "cost": cost,
                "model": self.model_name
            }, source_urls

        except Exception as e:
            error_msg = f"Failed to research topic: {str(e)}"
            print(f"[Gemini] Error: {error_msg}")
            raise WebSearchError(error_msg) from e

    def analyze_image(self, image_path: str) -> str:
        """
        Analyze image using Gemini's multimodal capabilities.

        Args:
            image_path: Path to image file

        Returns:
            Detailed description of image content

        Raises:
            ImageAnalysisError: If analysis fails
        """
        try:
            print(f"[Gemini] Analyzing image: {image_path}")

            # Validate image exists
            if not os.path.exists(image_path):
                raise FileNotFoundError(f"Image not found: {image_path}")

            # Upload image file (new SDK method)
            uploaded_file = self.client.files.upload(path=image_path)

            # Create vision prompt
            vision_prompt = """Analyze this image in detail and describe:

1. Type of visual (graph, chart, infographic, screenshot, photo, etc.)
2. Key information or data presented
3. Notable trends, patterns, or insights visible
4. Any text or labels that provide context
5. Overall message or purpose of the image

Provide a comprehensive description that would help someone understand the image without seeing it."""

            # Generate analysis (new SDK)
            response = self.client.models.generate_content(
                model=self.model_name,
                contents=[vision_prompt, uploaded_file],
                config=GenerateContentConfig(
                    temperature=0.3,
                    max_output_tokens=2048,
                    safety_settings=self.safety_settings,
                )
            )

            # Clean up uploaded file
            try:
                self.client.files.delete(name=uploaded_file.name)
            except:
                pass  # Ignore deletion errors

            # Extract description
            description = response.text.strip() if hasattr(response, 'text') else ""

            if not description:
                raise ImageAnalysisError("No description returned from Gemini")

            print(f"[Gemini] Image analysis completed: {len(description)} characters")
            return description

        except FileNotFoundError as e:
            print(f"[Gemini] Error: {str(e)}")
            raise ImageAnalysisError(str(e)) from e
        except Exception as e:
            error_msg = f"Failed to analyze image: {str(e)}"
            print(f"[Gemini] Error: {error_msg}")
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
            print(f"[Gemini] Generating post for topic: {topic}")
            print(f"[Gemini] Target: {target_length} words, Tone: {tone}")

            # Validate inputs
            if not self.validate_style_guide(style_guide):
                raise PostGenerationError("Style guide cannot be empty")
            if not self.validate_tone(tone):
                print(f"[Gemini] Warning: Unrecognized tone '{tone}', proceeding anyway")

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

            # Generate post (new SDK)
            response = self.client.models.generate_content(
                model=self.model_name,
                contents=generation_prompt,
                config=GenerateContentConfig(
                    temperature=0.7,
                    max_output_tokens=4096,
                    safety_settings=self.safety_settings,
                )
            )

            # Extract generated text
            generated_text = response.text.strip() if hasattr(response, 'text') else ""

            if not generated_text:
                raise PostGenerationError("No content generated by Gemini")

            # Parse titles and body
            titles, body = self._parse_generated_post(generated_text)

            # Calculate cost
            usage = response.usage_metadata
            input_tokens = usage.prompt_token_count
            output_tokens = usage.candidates_token_count
            cost = self._calculate_cost(input_tokens, output_tokens)

            print(f"[Gemini] Post generated - {len(titles)} titles, Body: {len(body.split())} words")
            print(f"[Gemini] Tokens: {input_tokens} in / {output_tokens} out | Cost: ${cost:.4f}")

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
            print(f"[Gemini] Error: {error_msg}")
            raise PostGenerationError(error_msg) from e

    def _parse_generated_post(self, generated_text: str) -> tuple[list[str], str]:
        """
        Parse generated text to extract 5 title variations and body.

        Args:
            generated_text: Raw generated text from Gemini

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
                print("[Gemini] Warning: Could not parse all 5 titles with markers, trying fallback")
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

            print(f"[Gemini] Parsed {len(titles)} titles successfully")
            for i, title in enumerate(titles, 1):
                print(f"[Gemini]   Title {i}: {title[:60]}...")

            return titles, body

        except Exception as e:
            raise PostGenerationError(f"Failed to parse generated post: {str(e)}") from e

    def test_connection(self) -> bool:
        """
        Test API connection with a simple request.

        Returns:
            True if connection successful, False otherwise
        """
        # Try multiple test prompts with increasing simplicity
        test_prompts = [
            "2+2=",  # Math (most likely to work)
            "Hello",
            "Test",
        ]

        for i, prompt in enumerate(test_prompts):
            try:
                print(f"[Gemini] Connection test attempt {i+1}/{len(test_prompts)}: '{prompt}'")

                response = self.client.models.generate_content(
                    model=self.model_name,
                    contents=prompt,
                    config=GenerateContentConfig(
                        max_output_tokens=10,
                        temperature=0.1,
                        safety_settings=self.safety_settings,
                    )
                )

                # Extract text
                text = response.text.strip() if hasattr(response, 'text') else ""

                if text and len(text) > 0:
                    print(f"[Gemini] Connection test successful with NEW SDK!")
                    return True

            except Exception as e:
                error_msg = str(e)
                print(f"[Gemini] Attempt {i+1} failed: {error_msg}")

                # Check for specific error types
                if "safety" in error_msg.lower() or "blocked" in error_msg.lower():
                    print(f"[Gemini] Safety filter blocked prompt '{prompt}', trying next...")
                    continue  # Try next prompt
                elif "quota" in error_msg.lower() or "429" in error_msg:
                    print(f"[Gemini] API quota exceeded or rate limited")
                    return False
                elif "api" in error_msg.lower() and "key" in error_msg.lower():
                    print(f"[Gemini] API key may be invalid")
                    return False
                else:
                    # Unknown error, try next prompt
                    continue

        # All attempts failed
        print(f"[Gemini] Connection test failed with NEW SDK after {len(test_prompts)} attempts")
        return False
