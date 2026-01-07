# Reddit to Notion Content Pipeline

Automated tool that downloads Reddit videos/images, extracts comments, researches topics via LLM with web search, generates styled posts, and publishes to Notion.

## Features

- 📥 **Download**: Reddit videos/images with automatic comment extraction
- 🔍 **Research**: Web search via Claude/OpenAI/Gemini for current information
- ✍️ **Generate**: AI-powered posts matching your writing style
- 📔 **Publish**: Automatic upload to Notion with metadata
- 🖥️ **GUI**: User-friendly Streamlit interface
- 🤖 **Multi-LLM**: Support for Claude, OpenAI, and Gemini

---

## Prerequisites

### Required Software
- **Python 3.11 or higher** ([Download](https://www.python.org/downloads/))
- **FFmpeg** (for video processing)
  - Windows: Download from [ffmpeg.org](https://ffmpeg.org/download.html)
  - Mac: `brew install ffmpeg`
  - Linux: `sudo apt install ffmpeg`

### Required API Keys

You need at least ONE LLM provider:

1. **Claude** (Recommended - easiest setup)
   - Sign up: https://console.anthropic.com/
   - Get API key from Settings → API Keys
   - No additional search API needed ✅

2. **OpenAI** (Requires search API)
   - Sign up: https://platform.openai.com/
   - Get API key from API Keys section
   - **PLUS** one of:
     - Tavily API: https://tavily.com/
     - Serper API: https://serper.dev/

3. **Gemini** (Google's LLM)
   - Sign up: https://ai.google.dev/
   - Get API key from Google AI Studio
   - Uses native Google Search (no extra API needed) ✅

4. **Notion** (Required for publishing)
   - Create integration: https://www.notion.so/my-integrations
   - Click "New integration" → Name it → Get API key
   - Share your database with the integration
   - Copy database ID from URL: `https://notion.so/{database_id}?v=...`

---

## Installation

### Step 1: Clone or Download the Project

```bash
cd path/to/2026_Automatic_Post_Video_Notion
```

### Step 2: Create Virtual Environment (Recommended)

**Windows:**
```bash
python -m venv venv
venv\Scripts\activate
```

**Mac/Linux:**
```bash
python3 -m venv venv
source venv/bin/activate
```

### Step 3: Install Dependencies

```bash
pip install -r requirements.txt
```

This installs:
- `yt-dlp` - Reddit video/image downloader
- `anthropic` - Claude API
- `openai` - OpenAI API
- `google-generativeai` - Gemini API
- `notion-client` - Notion integration
- `streamlit` - Web GUI
- `beautifulsoup4`, `requests`, `pyyaml` - Supporting libraries

### Step 4: Verify FFmpeg Installation

```bash
ffmpeg -version
```

If this fails, install FFmpeg (see Prerequisites).

---

## Configuration

### Option 1: Using the GUI (Easiest)

All configuration is done through the Streamlit interface - no config files needed!

### Option 2: Using config.yaml (Optional)

Create or edit `config.yaml` in the project root:

```yaml
llm:
  provider: claude  # claude | openai | gemini
  claude_api_key: "sk-ant-..."
  openai_api_key: "sk-..."
  openai_search_api_key: "tvly-..."  # For Tavily
  openai_search_provider: "tavily"  # tavily | serper
  gemini_api_key: "AI..."

notion:
  api_key: "secret_..."
  database_id: "abc123..."

defaults:
  download_folder: "./downloads"
  filename_prefix: "reddit_"
  post_length: 300
  tone: "professional"
```

---

## Running the Program

### Launch the Streamlit GUI

**Method 1 (Recommended):**
```bash
streamlit run src/gui/app.py
```

**Method 2:**
```bash
python -m streamlit run src/gui/app.py
```

The app will open automatically in your browser at `http://localhost:8501`

---

## Using the Program

### Quick Start Guide

#### 1. **Configure Settings** (Sidebar)

Click on the sidebar sections to expand:

**🤖 LLM Provider:**
- Select provider: Claude (recommended), OpenAI, or Gemini
- Enter your API key
- For OpenAI: Also enter search provider and search API key

**📔 Notion:**
- Enter Notion API key (from https://www.notion.so/my-integrations)
- Enter Database ID (from your Notion database URL)

**Click "Test Connections"** to verify everything works! ✅

#### 2. **Set Your Writing Style**

In the main area:
- Describe your writing style in the text area, for example:
  ```
  I write in a conversational, engaging tone:
  - Short paragraphs (2-3 sentences)
  - Use questions to engage readers
  - Include real-world examples
  - Professional but approachable
  ```
- Select tone: professional, casual, technical, etc.
- Set target length: 300 words (or your preference)

#### 3. **Input Reddit Content**

- Paste Reddit URL (e.g., `https://reddit.com/r/technology/comments/...`)
- Set filename prefix (e.g., `tech_news`)
- Choose publication date for Notion
- (Optional) Check "Analyze media" if it's an image/graph

#### 4. **Execute the Workflow**

**Option A - Step by Step:**
1. Click "⬇️ Download Media" → Wait for completion
2. Click "✨ Generate Post" → Wait for AI to create post
3. Review and edit the generated post
4. Click "☁️ Upload to Notion"

**Option B - Quick Mode:**
1. Click "🚀 Download + Generate (Quick)"
2. Wait for both download and generation
3. Review and upload

#### 5. **Review and Edit**

- See the generated post in the Output section
- Edit title and body directly in the text areas
- Click "💾 Save Draft" to save locally
- Click "☁️ Upload to Notion" when ready

### Status Messages

Watch the status section for real-time updates:
- ⏳ = In progress
- ✅ = Success
- ❌ = Error
- ⚠️ = Warning
- ℹ️ = Information

---

## Complete Workflow Example

### Scenario: Create post from Reddit video about AI

1. **Open the app**: `streamlit run src/gui/app.py`

2. **Configure (first time only)**:
   - Sidebar → LLM Provider → Select "Claude"
   - Enter Claude API key: `sk-ant-api03-...`
   - Sidebar → Notion → Enter API key and Database ID
   - Click "Test Connections" → See ✅ for both

3. **Set style**:
   ```
   I write technical content in an accessible way:
   - Explain complex topics simply
   - Use analogies and real-world examples
   - Include data and sources
   - Conversational but informative
   ```
   - Tone: "educational"
   - Target: 500 words

4. **Input**:
   - Reddit URL: `https://reddit.com/r/artificial/comments/xyz123/...`
   - Prefix: `ai_trends`
   - Date: Today

5. **Execute**:
   - Click "🚀 Download + Generate (Quick)"
   - Wait ~30-60 seconds

6. **Review**:
   - See generated title and post
   - Edit if needed
   - Click "☁️ Upload to Notion"

7. **Done!** ✅
   - Post is now in your Notion database
   - Click the URL to view in Notion

---

## Notion Database Setup

### Create a Notion Database

1. Go to Notion → Create new page
2. Type `/database` → Select "Database - Full page"
3. Add these properties (click "+ New property"):
   - **Name** (Title) - Already exists ✅
   - **Source URL** (URL property)
   - **Publication Date** (Date property)
   - **Local Path** (Text property) - Optional

### Share with Integration

1. Click "Share" in top-right
2. Click "Invite"
3. Select your integration
4. Database ID is in URL: `https://notion.so/{this-part}?v=...`

---

## Troubleshooting

### "Module not found" errors

**Solution:**
```bash
# Make sure virtual environment is activated
# Windows:
venv\Scripts\activate

# Mac/Linux:
source venv/bin/activate

# Reinstall dependencies
pip install -r requirements.txt
```

### "FFmpeg not found"

**Solution:**
- Install FFmpeg (see Prerequisites)
- Make sure it's in your system PATH
- Test: `ffmpeg -version`

### "Claude/OpenAI/Gemini connection failed"

**Solution:**
- Verify API key is correct (no extra spaces)
- Check you have credits/billing set up
- For OpenAI: Ensure search API key is also correct
- Try the "Test Connections" button

### "Notion upload failed"

**Solution:**
- Verify Database ID is correct (from URL)
- Ensure database is shared with integration
- Check property names match (see Notion Database Setup)
- Try: Click "Share" → Re-add integration

### "Download failed" for Reddit

**Solution:**
- Verify URL is correct (use full URL)
- Check if video is still available
- Try a different Reddit post
- Update yt-dlp: `pip install --upgrade yt-dlp`

### "Style guide too short"

**Solution:**
- Must be at least 20 characters
- Provide a meaningful description of your writing style
- Example provided in the GUI placeholder

### GUI won't start

**Solution:**
```bash
# Try alternative launch method
python -m streamlit run src/gui/app.py

# Or specify full path
streamlit run "C:\path\to\src\gui\app.py"
```

### "No module named 'src'"

**Solution:**
```bash
# Make sure you're in the project root directory
cd path/to/2026_Automatic_Post_Video_Notion

# Then run
streamlit run src/gui/app.py
```

---

## Advanced Usage

### Running from Command Line (No GUI)

You can use the modules programmatically:

```python
from src.downloaders.reddit import RedditDownloader
from src.llm import ClaudeProvider
from src.generators import PostGenerator
from src.notion import NotionClient
from datetime import date

# Download
downloader = RedditDownloader("./downloads")
reddit_result = downloader.download(
    url="https://reddit.com/r/technology/comments/...",
    filename_prefix="my_post"
)

# Generate
claude = ClaudeProvider(api_key="sk-ant-...")
generator = PostGenerator(claude)

style = "I write conversationally with short paragraphs..."
post = generator.generate_from_reddit(
    reddit_download_result=reddit_result,
    style_guide=style,
    tone="professional",
    target_length=500
)

# Publish
notion = NotionClient(api_key="secret_...", database_id="abc...")
result = notion.create_page_from_generator_result(
    generator_result=post,
    source_url="https://reddit.com/...",
    publication_date=date.today()
)

print(f"Published: {result['url']}")
```

### Batch Processing Multiple URLs

Create a script to process multiple Reddit posts:

```python
urls = [
    "https://reddit.com/r/tech/comments/1/...",
    "https://reddit.com/r/tech/comments/2/...",
    "https://reddit.com/r/tech/comments/3/...",
]

for url in urls:
    # Download, generate, upload
    # ... (use code from above)
```

---

## Project Structure

```
2026_Automatic_Post_Video_Notion/
├── src/
│   ├── downloaders/
│   │   └── reddit.py          # Reddit download + comment extraction
│   ├── llm/
│   │   ├── provider.py        # Base LLM interface
│   │   ├── claude_provider.py # Claude implementation
│   │   ├── openai_provider.py # OpenAI implementation
│   │   └── gemini_provider.py # Gemini implementation
│   ├── generators/
│   │   └── post_generator.py  # Post generation orchestration
│   ├── notion/
│   │   └── client.py          # Notion API integration
│   └── gui/
│       └── app.py             # Streamlit web interface
├── downloads/                  # Downloaded media (created automatically)
├── drafts/                     # Saved drafts (created automatically)
├── config.yaml                 # Optional configuration
├── requirements.txt            # Python dependencies
├── CLAUDE.md                   # Project specifications
└── README.md                   # This file
```

---

## Tips for Best Results

### Writing Style Guide
- **Be specific**: Instead of "casual", say "casual but informative, like explaining to a friend"
- **Give examples**: Paste actual posts you've written in your style
- **Include structure**: Mention paragraph length, use of questions, etc.

### Tone Selection
- **Professional**: Business, formal, authoritative
- **Casual**: Friendly, conversational, approachable
- **Technical**: Precise, detailed, data-driven
- **Educational**: Teaching, explaining, informative
- **Conversational**: Natural, engaging, personal

### Target Length
- **Short (100-200)**: Social media posts, quick updates
- **Medium (300-500)**: Blog posts, articles
- **Long (600-1000)**: In-depth analysis, tutorials

### Reddit URL Tips
- Use full URL (not shortened)
- Works best with posts that have text/comments
- Videos and images both supported
- Some subreddits may have restrictions

---

## Security Notes

- **API Keys**: Never commit API keys to Git
- **Notion Integration**: Only grant necessary permissions
- **Downloaded Files**: Stored locally, not uploaded anywhere except Notion
- **Credentials**: Streamlit doesn't save credentials between sessions

---

## Support

- **Issues**: Report bugs or request features on GitHub
- **Documentation**: See `CLAUDE.md` for detailed specifications
- **API Documentation**:
  - Claude: https://docs.anthropic.com/
  - OpenAI: https://platform.openai.com/docs
  - Gemini: https://ai.google.dev/docs
  - Notion: https://developers.notion.com/

---

## License

This project is for personal use. Check individual API provider terms for usage limitations.

---

**Happy Content Creating! 🚀**
