# Reddit to Notion Content Pipeline

## Overview
CLI + GUI tool that downloads Reddit videos/images, extracts comments, researches topics via LLM with web search, generates styled posts matching user preferences, and stores everything in Notion.

## Tech Stack
- Python 3.11+
- yt-dlp (Reddit video/image download)
- requests + BeautifulSoup (Reddit comments via JSON API + HTML fallback)
- LangChain or direct API calls for multi-LLM support
- Notion SDK for Python
- Streamlit for GUI

## Project Structure
```
/src
  /downloaders
    reddit.py         # Video/image download + comment extraction
    __init__.py
  /llm
    provider.py       # Abstract base class for LLM providers
    claude_provider.py
    openai_provider.py
    gemini_provider.py
    __init__.py
  /generators
    post_generator.py # Creates styled posts from research + comments
    __init__.py
  /notion
    client.py         # Upload media + posts, set dates
    __init__.py
  /gui
    app.py            # Streamlit interface
    __init__.py
/reference
  app.py              # Working Flask app - USE AS REFERENCE
/downloads            # Video/image storage with user prefixes
config.yaml           # API keys, Notion DB ID, defaults
requirements.txt
main.py               # CLI entry point
```

## Reference Implementation
See `/reference/app.py` for working Reddit download logic:
- Lines 27-115: Reddit JSON API comment extraction - PRIMARY METHOD
- Lines 116-190: HTML fallback when JSON API fails
- Lines 192-216: Orchestrator that tries JSON then HTML
- Lines 361-368: Smart format detection per platform
- Lines 370-520: Format-specific download with fallbacks
- Lines 522+: Smart download with comments + transcript extraction

### Critical Patterns to Preserve
1. **Reddit URL normalization**: Add trailing slash for `/comments/` URLs
2. **User-Agent headers**: Required for Reddit API (`RedditCommentExtractor/1.0`)
3. **Filename format**: `{user_prefix}_{timestamp}_{title}.{ext}`
4. **FFmpeg check**: Before any audio merging operations
5. **Dual extraction**: JSON API first, HTML scrape as fallback
6. **Format fallbacks**: When specific format unavailable, fall back gracefully

## Core Rules

### Downloads
- Support both videos AND images from Reddit
- User provides filename prefix via GUI
- Store in `/downloads/{prefix}_{timestamp}_{title}/`
- Extract comments to `_comments.txt` alongside media

### LLM Integration
- NEVER analyze video content with LLM (token cost)
- ALWAYS use web search to research the topic (video title)
- Comments = contextual hints only, not primary content source
- If media is an image/graph, LLM can analyze it for post creation

### Post Generation
- Style defined by user in GUI (text area + tone dropdown + length slider)
- Style is NOT stored in files - passed as system context to LLM
- Title generated from video title + web research findings
- Post body synthesizes: web research (primary) + comment insights (secondary)

### Notion Integration
- Upload media file (video or image)
- Create page with: title, generated post content, source URL
- User selects publication date via date picker
- Store reference to local file path

## GUI Requirements (Streamlit)
```
┌────────────────────────────────────────────────────────────┐
│ Reddit to Notion Content Pipeline                          │
├────────────────────────────────────────────────────────────┤
│ SETTINGS (collapsible)                                     │
│ ├─ LLM Provider: [Claude ▼] API Key: [••••••••]           │
│ ├─ Notion: API Key: [••••••••] Database ID: [________]    │
│ └─ Download Folder: [./downloads]                          │
├────────────────────────────────────────────────────────────┤
│ STYLE SETTINGS                                             │
│ ├─ [Text area: Describe your writing style or paste       │
│ │   example posts here for tone matching...]              │
│ ├─ Tone: [Professional ▼]                                 │
│ └─ Target Length: [===●===] 300 words                     │
├────────────────────────────────────────────────────────────┤
│ CONTENT INPUT                                              │
│ ├─ Reddit URL: [________________________________] [Fetch] │
│ ├─ Preview: [Thumbnail] Title: "Example Video Title"      │
│ ├─ Filename Prefix: [my_content_]                         │
│ └─ Notion Date: [📅 2025-01-15]                           │
├────────────────────────────────────────────────────────────┤
│ ACTIONS                                                    │
│ ├─ [Download Media] [Extract Comments] [Research Topic]   │
│ ├─ [Generate Post] [Preview Post]                         │
│ └─ [Upload to Notion]                                      │
├────────────────────────────────────────────────────────────┤
│ OUTPUT                                                     │
│ ├─ Status: ✅ Downloaded | ✅ Comments | ⏳ Researching   │
│ ├─ Generated Post Preview:                                 │
│ │   [Editable text area with generated content]           │
│ └─ [Copy to Clipboard] [Save Draft] [Upload to Notion]    │
└────────────────────────────────────────────────────────────┘
```

## Config File Structure (config.yaml)
```yaml
llm:
  provider: claude  # claude | openai | gemini
  claude_api_key: ""
  openai_api_key: ""
  gemini_api_key: ""

notion:
  api_key: ""
  database_id: ""

defaults:
  download_folder: "./downloads"
  filename_prefix: "reddit_"
  post_length: 300
  tone: "professional"

style:
  # User-defined at runtime, not stored here
  # This section reserved for future presets
```

## LLM Provider Requirements
Each provider must implement:
```python
class BaseLLMProvider(ABC):
    @abstractmethod
    def research_topic(self, topic: str) -> str:
        """Web search + synthesize findings about topic"""
        pass
    
    @abstractmethod
    def analyze_image(self, image_path: str) -> str:
        """Describe image content (for graphs/infographics)"""
        pass
    
    @abstractmethod
    def generate_post(self, 
                      topic: str,
                      research: str, 
                      comments: str,
                      style_guide: str,
                      tone: str,
                      target_length: int) -> dict:
        """Returns {'title': str, 'body': str}"""
        pass
```

### Web Search Implementation
- Claude: Use tool_use with web search
- OpenAI: Use function calling with Bing/Serper API
- Gemini: Use Google Search grounding

## Current Focus
Initial setup - Reddit downloader module based on reference implementation

## Development Sequence
1. ✅ Project structure created
2. ⬜ Reddit downloader (port from reference)
3. ⬜ LLM provider abstraction
4. ⬜ Post generator
5. ⬜ Notion integration
6. ⬜ Streamlit GUI
7. ⬜ End-to-end testing

## Error Handling
- Network failures: Retry 3x with exponential backoff
- Reddit rate limits: Respect 429 responses, wait and retry
- LLM failures: Fall back to next provider if configured
- Notion upload failures: Save locally, queue for retry
- Always preserve downloaded media even if post generation fails