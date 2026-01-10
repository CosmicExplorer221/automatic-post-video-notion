"""
LLM Provider Abstract Base Class
Defines the interface that all LLM providers must implement.
"""

from abc import ABC, abstractmethod
from typing import Dict, Optional
from enum import Enum


class Tone(Enum):
    """Supported tone options for post generation"""
    PROFESSIONAL = "professional"
    CASUAL = "casual"
    TECHNICAL = "technical"
    EDUCATIONAL = "educational"
    CONVERSATIONAL = "conversational"
    FORMAL = "formal"


class BaseLLMProvider(ABC):
    """
    Abstract base class for LLM providers.

    All LLM provider implementations (Claude, OpenAI, Gemini) must inherit
    from this class and implement all abstract methods.

    Core Rules:
    - NEVER analyze video content with LLM (token cost)
    - ALWAYS use web search to research topics
    - Comments are contextual hints only, not primary content source
    - Images/graphs CAN be analyzed for post creation
    """

    def __init__(self, api_key: str, model_name: Optional[str] = None):
        """
        Initialize LLM provider

        Args:
            api_key: API key for the LLM service
            model_name: Optional specific model name/ID to use
        """
        self.api_key = api_key
        self.model_name = model_name
        self._validate_api_key()

    def _validate_api_key(self) -> None:
        """
        Validate that API key is present and non-empty

        Raises:
            ValueError: If API key is missing or empty
        """
        if not self.api_key or not self.api_key.strip():
            raise ValueError(f"{self.__class__.__name__} requires a valid API key")

    @abstractmethod
    def research_topic(self, topic: str) -> str:
        """
        Research a topic using web search and synthesize findings.

        This method MUST use web search capabilities (not internal knowledge)
        to gather current, relevant information about the topic.

        Implementation guidance by provider:
        - Claude: Use tool_use with web search
        - OpenAI: Use function calling with Bing/Serper API
        - Gemini: Use Google Search grounding

        Args:
            topic: The topic to research (typically video title or subject)

        Returns:
            Synthesized research findings as a string

        Raises:
            Exception: If web search fails or no results found
        """
        pass

    @abstractmethod
    def analyze_image(self, image_path: str) -> str:
        """
        Analyze and describe image content (for graphs/infographics).

        Use this for static images like graphs, charts, infographics, or
        screenshots. DO NOT use for video frames (token cost).

        Args:
            image_path: Path to the image file to analyze

        Returns:
            Description of image content, including:
            - What type of visual it is (graph, chart, infographic, etc.)
            - Key data points or information presented
            - Notable trends or insights visible in the image

        Raises:
            FileNotFoundError: If image file doesn't exist
            Exception: If image analysis fails
        """
        pass

    @abstractmethod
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
        Generate a styled post from research and comments.

        The generated post should:
        1. Synthesize web research (PRIMARY source)
        2. Incorporate comment insights (SECONDARY source)
        3. Match the user's writing style from style_guide
        4. Use the specified tone
        5. Target the specified word count

        Args:
            topic: The main topic/title of the content
            research: Web research findings from research_topic()
            comments: Extracted comments from the post (contextual hints)
            style_guide: User's writing style description or example posts
            tone: Desired tone (professional, casual, technical, etc.)
            target_length: Target word count for the post body

        Returns:
            Dict with keys:
                - 'titles': List of 5 title variations (list[str])
                - 'title': First title variation (str) - for backwards compatibility
                - 'body': Generated post content (str)

        Raises:
            Exception: If post generation fails
        """
        pass

    def get_provider_name(self) -> str:
        """
        Get the name of this provider

        Returns:
            Provider name (e.g., 'Claude', 'OpenAI', 'Gemini')
        """
        return self.__class__.__name__.replace('Provider', '')

    def validate_style_guide(self, style_guide: str) -> bool:
        """
        Validate that style guide is not empty

        Args:
            style_guide: User's style guide text

        Returns:
            True if valid, False otherwise
        """
        return bool(style_guide and style_guide.strip())

    def validate_tone(self, tone: str) -> bool:
        """
        Validate that tone is a supported value

        Args:
            tone: Tone string to validate

        Returns:
            True if tone is supported, False otherwise
        """
        try:
            Tone(tone.lower())
            return True
        except (ValueError, AttributeError):
            return False

    def __repr__(self) -> str:
        """String representation of provider"""
        model_info = f", model={self.model_name}" if self.model_name else ""
        return f"{self.get_provider_name()}Provider(api_key={'***' if self.api_key else 'None'}{model_info})"


class LLMProviderError(Exception):
    """Base exception for LLM provider errors"""
    pass


class WebSearchError(LLMProviderError):
    """Raised when web search fails"""
    pass


class ImageAnalysisError(LLMProviderError):
    """Raised when image analysis fails"""
    pass


class PostGenerationError(LLMProviderError):
    """Raised when post generation fails"""
    pass
