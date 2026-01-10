"""
Streamlit GUI for Reddit to Notion Content Pipeline
"""

import streamlit as st
import os
import sys
from datetime import date, datetime, time as datetime_time
from pathlib import Path
from dotenv import load_dotenv
import pytz

# Load environment variables from .env file
load_dotenv()

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from src.downloaders.reddit import RedditDownloader
from src.llm import ClaudeProvider, OpenAIProvider, GeminiProvider
from src.generators import PostGenerator
from src.notion import NotionClient


# Page configuration
st.set_page_config(
    page_title="Reddit to Notion Pipeline",
    page_icon="📝",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Initialize session state
if 'download_result' not in st.session_state:
    st.session_state.download_result = None
if 'post_result' not in st.session_state:
    st.session_state.post_result = None
if 'notion_result' not in st.session_state:
    st.session_state.notion_result = None
if 'post_generation_count' not in st.session_state:
    st.session_state.post_generation_count = 0
if 'status_messages' not in st.session_state:
    st.session_state.status_messages = []
if 'post_versions' not in st.session_state:
    st.session_state.post_versions = []  # List of all generated post versions
if 'selected_version_idx' not in st.session_state:
    st.session_state.selected_version_idx = 0  # Index of selected version
if 'session_total_cost' not in st.session_state:
    st.session_state.session_total_cost = 0.0  # Track total cost this session
if 'paragraph_regen_text' not in st.session_state:
    st.session_state.paragraph_regen_text = ""  # Text selected for regeneration
if 'paragraph_regen_result' not in st.session_state:
    st.session_state.paragraph_regen_result = ""  # Regenerated text result


def add_status(message: str, status: str = "info"):
    """Add a status message with emoji"""
    emoji_map = {
        "info": "ℹ️",
        "success": "✅",
        "warning": "⚠️",
        "error": "❌",
        "pending": "⏳"
    }
    emoji = emoji_map.get(status, "•")
    st.session_state.status_messages.append(f"{emoji} {message}")


def clear_status():
    """Clear all status messages"""
    st.session_state.status_messages = []



# Header
st.title("📝 Reddit to Notion Content Pipeline")
st.markdown("---")

# ============================================================================
# SIDEBAR - SETTINGS
# ============================================================================

with st.sidebar:
    st.header("⚙️ Settings")

    # LLM Provider Settings
    with st.expander("🤖 LLM Provider", expanded=True):
        llm_provider_choice = st.selectbox(
            "Provider",
            ["Claude", "OpenAI", "Gemini"],
            help="Select which LLM to use for research and post generation"
        )

        # Provider-specific API keys and model selection
        if llm_provider_choice == "Claude":
            # Load from environment variable
            env_key = os.getenv("CLAUDE_API_KEY", "")
            claude_api_key = st.text_input(
                "Claude API Key",
                value=env_key,
                type="password",
                help="Your Anthropic API key (sk-ant-...)"
            )
            if env_key:
                st.caption("✅ Loaded from .env file")
            # Load model from environment or use default
            available_models = [
                "claude-haiku-4-5-20251001",
                "claude-sonnet-4-5-20250929",
                "claude-opus-4-5-20251101"
            ]
            env_model = os.getenv("CLAUDE_MODEL", "claude-haiku-4-5-20251001")
            default_idx = available_models.index(env_model) if env_model in available_models else 0

            claude_model = st.selectbox(
                "Model",
                available_models,
                index=default_idx,
                help="Haiku 4.5: $0.01/post (fastest, cheapest) | Sonnet 4.5: $0.05/post (balanced) | Opus 4.5: $0.15/post (most capable)"
            )
            # Show cost estimate
            cost_map = {
                "claude-haiku-4-5-20251001": "~$0.01",
                "claude-sonnet-4-5-20250929": "~$0.05",
                "claude-opus-4-5-20251101": "~$0.15"
            }
            st.caption(f"💰 Est. cost per post: {cost_map.get(claude_model, 'Unknown')}")

            # Show note about model availability
            st.caption("ℹ️ Claude 4.5 models (January 2026). Haiku recommended for cost optimization.")

        elif llm_provider_choice == "OpenAI":
            env_key = os.getenv("OPENAI_API_KEY", "")
            openai_api_key = st.text_input(
                "OpenAI API Key",
                value=env_key,
                type="password",
                help="Your OpenAI API key (sk-...)"
            )
            if env_key:
                st.caption("✅ Loaded from .env file")
            available_models = ["gpt-4o-mini", "gpt-4o", "gpt-4-turbo"]
            env_model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
            default_idx = available_models.index(env_model) if env_model in available_models else 0

            openai_model = st.selectbox(
                "Model",
                available_models,
                index=default_idx,
                help="Mini: $0.005/post (fastest, cheapest) | GPT-4o: $0.03/post (balanced) | Turbo: $0.05/post"
            )
            cost_map = {
                "gpt-4o-mini": "~$0.005",
                "gpt-4o": "~$0.03",
                "gpt-4-turbo": "~$0.05"
            }
            st.caption(f"💰 Est. cost per post: {cost_map.get(openai_model, 'Unknown')}")

            env_search_provider = os.getenv("SEARCH_PROVIDER", "tavily")
            default_search_idx = ["tavily", "serper"].index(env_search_provider) if env_search_provider in ["tavily", "serper"] else 0

            search_provider = st.selectbox(
                "Search Provider",
                ["tavily", "serper"],
                index=default_search_idx,
                help="Web search API to use"
            )

            # Load appropriate API key based on provider
            env_key = os.getenv("TAVILY_API_KEY" if search_provider == "tavily" else "SERPER_API_KEY", "")
            search_api_key = st.text_input(
                f"{search_provider.title()} API Key",
                value=env_key,
                type="password",
                help=f"API key for {search_provider.title()} search"
            )
            if env_key:
                st.caption("✅ Loaded from .env file")

        elif llm_provider_choice == "Gemini":
            env_key = os.getenv("GEMINI_API_KEY", "")
            gemini_api_key = st.text_input(
                "Gemini API Key",
                value=env_key,
                type="password",
                help="Your Google AI API key"
            )
            if env_key:
                st.caption("✅ Loaded from .env file")
            available_models = ["gemini-2.5-flash", "gemini-1.5-flash", "gemini-1.5-pro"]
            env_model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
            default_idx = available_models.index(env_model) if env_model in available_models else 0

            gemini_model = st.selectbox(
                "Model",
                available_models,
                index=default_idx,
                help="Flash 2.5: $0.001/post (fastest, cheapest) | Flash 1.5: $0.001/post | Pro 1.5: $0.01/post (better quality)"
            )
            cost_map = {
                "gemini-2.5-flash": "~$0.001",
                "gemini-1.5-flash": "~$0.001",
                "gemini-1.5-pro": "~$0.01"
            }
            st.caption(f"💰 Est. cost per post: {cost_map.get(gemini_model, 'Unknown')}")

    # Notion Settings
    with st.expander("📔 Notion", expanded=True):
        env_notion_key = os.getenv("NOTION_API_KEY", "")
        notion_api_key = st.text_input(
            "Notion API Key",
            value=env_notion_key,
            type="password",
            help="Your Notion integration secret"
        )
        if env_notion_key:
            st.caption("✅ Loaded from .env file")

        env_notion_db = os.getenv("NOTION_DATABASE_ID", "")
        notion_database_id = st.text_input(
            "Database ID",
            value=env_notion_db,
            help="The ID of your Notion database"
        )
        if env_notion_db:
            st.caption("✅ Loaded from .env file")

    # Download Settings
    with st.expander("📁 Download Settings", expanded=False):
        env_download = os.getenv("DOWNLOAD_FOLDER", "./downloads")
        download_folder = st.text_input(
            "Download Folder",
            value=env_download,
            help="Where to save downloaded media"
        )

        # Test connections
        st.markdown("---")
        if st.button("🔍 Test Connections"):
            clear_status()

            # Test LLM Provider
            try:
                if llm_provider_choice == "Claude" and claude_api_key:
                    provider = ClaudeProvider(api_key=claude_api_key, model_name=claude_model)
                    if provider.test_connection():
                        add_status(f"Claude connection successful ({claude_model})", "success")
                    else:
                        add_status("Claude connection failed", "error")
                elif llm_provider_choice == "OpenAI" and openai_api_key:
                    provider = OpenAIProvider(
                        api_key=openai_api_key,
                        model_name=openai_model,
                        search_api_key=search_api_key,
                        search_provider=search_provider
                    )
                    if provider.test_connection():
                        add_status(f"OpenAI connection successful ({openai_model})", "success")
                    else:
                        add_status("OpenAI connection failed", "error")
                elif llm_provider_choice == "Gemini" and gemini_api_key:
                    provider = GeminiProvider(api_key=gemini_api_key, model_name=gemini_model)
                    if provider.test_connection():
                        add_status(f"Gemini connection successful ({gemini_model})", "success")
                    else:
                        add_status("Gemini connection failed", "error")
            except Exception as e:
                add_status(f"LLM connection error: {str(e)}", "error")

            # Test Notion
            try:
                if notion_api_key and notion_database_id:
                    # Output to console directly (no capture)
                    print("\n" + "="*80)
                    print("TESTING NOTION CONNECTION")
                    print("="*80)

                    notion = NotionClient(
                        api_key=notion_api_key,
                        database_id=notion_database_id
                    )
                    if notion.test_connection():
                        add_status("Notion connection successful", "success")
                        # Fetch and display database properties
                        try:
                            props = notion.get_database_properties()
                            add_status(f"✅ Found {len(props)} database properties (see console for details)", "success")
                        except Exception as prop_error:
                            add_status(f"Warning: Could not fetch properties: {prop_error}", "warning")
                    else:
                        add_status("Notion connection failed", "error")

                    print("="*80 + "\n")
            except Exception as e:
                add_status(f"Notion connection error: {str(e)}", "error")

# ============================================================================
# MAIN AREA - STYLE SETTINGS
# ============================================================================

st.header("✍️ Style Settings")

col1, col2 = st.columns([3, 1])

with col1:
    default_style_guide = """Guidelines (use as a flexible recipe, not a rigid template):
- Tone: knowledgeable and confident and neutral voice. Sometimes concise, sometimes reflective.
- Hook: usually start with a short hook (4–10 words) OR a bold opening sentence. Emoji optional in the opening line.
- Length: aim ~130 words but allow range **40–200 words** depending on depth.
- Structure: choose one natural structure per post (randomize between them):
  1) Hook → 2–4 short bullet/subpoints (use arrows ↳ or short dashes) → 1-line takeaway/CTA.
  2) Hook → 2–3 short paragraphs (each 1–2 sentences) → 1-line CTA.
  3) Single short story / vignette (1 paragraph) ending with a takeaway.
- Formatting: prefer short lines and line breaks for readability. Use arrows ↳ occasionally. Use 0–3 emojis per post. Do not use hashtags.
- Content: include concrete examples, numbers, tools, or trade terms when relevant. If using a niche acronym, add a one-line plain English clarifier.
- CTA: do not end with a short invitation (question, "Thoughts?", "DM me", etc.)
- Avoid repeating exact phrasing across posts; vary hooks, verbs, and CTAs so the voice remains authentic.
- Safety: do not fabricate facts. If unsure about a number or claim, either omit it or state it as approximate.

End with any of these:
🔹 Tagline-style endings
These are short, punchy, and memorable—like something that could live on a billboard. They distill the post's essence into a single beat of meaning. Example:
    Built for function. Revered for form.

🔹 Poetic or literary close
Often rhythmic or metaphorical, using contrast, repetition, or imagery. These feel crafted rather than just written. Example:
    Infrastructure rarely earns metaphors. Hakozaki deserves one.

🔹 Reflective turn
Ends with a zoomed-out insight or truth, nudging the reader to think deeper. Example:
    Infrastructure isn't always about what's new—
    sometimes, it's about what still works.

🔹 Compression / distilled idea
These endings condense complexity into a clean, final thought. Example:
    Memory stored in chemistry. Navigation by wheel and light."""

    style_guide = st.text_area(
        "Writing Style Guide",
        value=default_style_guide,
        height=200,
        help="Describe your writing style or paste example posts for tone matching"
    )

with col2:
    tone = st.selectbox(
        "Tone",
        ["professional", "casual", "technical", "educational", "conversational", "formal"],
        help="Select the desired tone for the generated post"
    )

    # Research reuse option
    reuse_research = st.checkbox(
        "Reuse Previous Research",
        value=True,
        help="Save API costs by reusing previous research when regenerating with different style/length"
    )

    enhance_with_comments = st.checkbox(
        "Enhance Research with Comments",
        value=True,
        help="Analyze comments before web search to create more specific queries (adds ~$0.0003 per post)"
    )

    target_length = st.slider(
        "Target Length (words)",
        min_value=100,
        max_value=1000,
        value=300,
        step=50,
        help="Approximate word count for the generated post"
    )

st.markdown("---")

# ============================================================================
# CONTENT INPUT
# ============================================================================

st.header("📥 Content Input")

col1, col2 = st.columns([3, 1])

with col1:
    reddit_url = st.text_input(
        "Reddit URL",
        placeholder="https://reddit.com/r/subreddit/comments/...",
        help="Paste the Reddit post URL here"
    )

with col2:
    if st.button("🔍 Fetch Info", use_container_width=True):
        if reddit_url:
            add_status("Fetching Reddit post info...", "pending")
            # This would fetch preview info - simplified for now
            add_status("Preview feature coming soon", "info")

col1, col2, col3 = st.columns([2, 2, 1])

with col1:
    filename_prefix = st.text_input(
        "Filename Prefix",
        value="reddit_content",
        help="Prefix for downloaded files"
    )

with col2:
    publication_date = st.date_input(
        "📅 Publication Date",
        value=date.today(),
        help="Date to publish in Notion (Warsaw timezone)"
    )

with col3:
    publication_time = st.time_input(
        "🕐 Time (Warsaw)",
        value=datetime_time(7, 0),  # Default 7:00 AM
        help="Publication time in Warsaw timezone (GMT+1/+2)"
    )

analyze_media = st.checkbox(
    "Analyze media if it's an image (graphs/infographics)",
    value=False,
    help="Enable image analysis for static images (not videos)"
)

# Manual content input option
use_manual_content = st.checkbox(
    "📝 Use manual content (skip web research)",
    value=False,
    help="Provide your own content instead of automatic web research"
)

if use_manual_content:
    manual_content = st.text_area(
        "Manual Content",
        placeholder="Paste or type your content here. This will be used instead of web research to generate the post.",
        height=200,
        help="Provide the content you want the LLM to use for post generation"
    )
    if 'manual_content' not in st.session_state:
        st.session_state.manual_content = ""
    st.session_state.manual_content = manual_content
else:
    st.session_state.manual_content = ""

st.markdown("---")

# ============================================================================
# ACTIONS
# ============================================================================

st.header("🎬 Actions")

# Action buttons in columns
col1, col2, col3 = st.columns(3)

with col1:
    if st.button("⬇️ Download Media", use_container_width=True):
        if not reddit_url:
            add_status("Please enter a Reddit URL", "error")
        else:
            clear_status()
            add_status("Downloading media and extracting comments...", "pending")

            try:
                downloader = RedditDownloader(download_folder)
                result = downloader.download(
                    url=reddit_url,
                    filename_prefix=filename_prefix,
                    download_comments=True
                )

                if result['success']:
                    st.session_state.download_result = result
                    # Clear cached research when downloading new content
                    st.session_state.cached_research = None
                    add_status(f"Downloaded: {result['title']}", "success")
                    if result.get('comments_saved'):
                        add_status("Comments extracted", "success")
                    else:
                        add_status("No comments extracted", "warning")
                else:
                    add_status(f"Download failed: {result.get('error', 'Unknown error')}", "error")

            except Exception as e:
                add_status(f"Download error: {str(e)}", "error")

with col2:
    generate_disabled = st.session_state.download_result is None
    if st.button("✨ Generate Post", use_container_width=True, disabled=generate_disabled):
        if not style_guide or len(style_guide.strip()) < 20:
            add_status("Please provide a style guide (at least 20 characters)", "error")
        else:
            clear_status()
            add_status("Generating post...", "pending")

            try:
                # Initialize LLM provider
                if llm_provider_choice == "Claude":
                    if not claude_api_key:
                        add_status("Claude API key required", "error")
                        st.stop()
                    provider = ClaudeProvider(api_key=claude_api_key, model_name=claude_model)
                elif llm_provider_choice == "OpenAI":
                    if not openai_api_key or not search_api_key:
                        add_status("OpenAI and search API keys required", "error")
                        st.stop()
                    provider = OpenAIProvider(
                        api_key=openai_api_key,
                        model_name=openai_model,
                        search_api_key=search_api_key,
                        search_provider=search_provider
                    )
                elif llm_provider_choice == "Gemini":
                    if not gemini_api_key:
                        add_status("Gemini API key required", "error")
                        st.stop()
                    provider = GeminiProvider(api_key=gemini_api_key, model_name=gemini_model)

                # Generate post
                generator = PostGenerator(provider)

                # Determine research source (priority: manual > cached > web search)
                custom_research = None
                if st.session_state.manual_content and st.session_state.manual_content.strip():
                    custom_research = st.session_state.manual_content
                    add_status("Using manual content (skipping web research)...", "info")
                elif reuse_research and 'cached_research' in st.session_state:
                    custom_research = st.session_state.cached_research
                    add_status("Reusing previous research (saving API costs)...", "info")
                else:
                    add_status("Researching topic via web search...", "pending")

                result = generator.generate_from_reddit(
                    reddit_download_result=st.session_state.download_result,
                    style_guide=style_guide,
                    tone=tone,
                    target_length=target_length,
                    analyze_media=analyze_media,
                    custom_research=custom_research,  # Pass cached research if available
                    enhance_with_comments=enhance_with_comments  # Pass comment enhancement flag
                )

                # Cache the research for future regenerations
                if 'research' in result:
                    st.session_state.cached_research = result['research']

                # Track session cost
                usage = result.get('usage', {})
                total_cost = usage.get('total_cost', 0)
                if total_cost > 0:
                    st.session_state.session_total_cost += total_cost

                # Add to version history
                st.session_state.post_versions.append({
                    'result': result.copy(),
                    'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                    'style_guide': style_guide,
                    'tone': tone,
                    'target_length': target_length
                })
                st.session_state.selected_version_idx = len(st.session_state.post_versions) - 1

                st.session_state.post_result = result
                # Increment counter to force GUI refresh with new content
                st.session_state.post_generation_count += 1
                add_status(f"Post generated successfully! (Version {len(st.session_state.post_versions)})", "success")
                add_status(f"Title: {result['title']}", "info")
                add_status(f"Length: {len(result['body'].split())} words", "info")
                if total_cost > 0:
                    add_status(f"Cost: ${total_cost:.4f}", "info")

            except Exception as e:
                add_status(f"Generation error: {str(e)}", "error")

with col3:
    upload_disabled = st.session_state.post_result is None
    if st.button("☁️ Upload to Notion", use_container_width=True, disabled=upload_disabled):
        if not notion_api_key or not notion_database_id:
            add_status("Notion API key and Database ID required", "error")
        else:
            clear_status()
            add_status("Uploading to Notion...", "pending")

            try:
                # Output to console directly (no capture)
                print("\n" + "="*80)
                print("UPLOADING TO NOTION")
                print("="*80)

                notion = NotionClient(
                    api_key=notion_api_key,
                    database_id=notion_database_id
                )

                # Fetch database properties if not already fetched
                if not notion.notion_properties:
                    add_status("Fetching database schema...", "pending")
                    notion.get_database_properties()

                # Prepare media files
                media_files = []
                local_file_path = None

                if st.session_state.download_result:
                    save_path = st.session_state.download_result.get('save_path', '')
                    media_filename = st.session_state.download_result.get('media_filename', '')

                    if save_path:
                        local_file_path = save_path

                        # Collect all media files from download folder (main media + any thumbnails)
                        if media_filename and os.path.exists(os.path.join(save_path, media_filename)):
                            media_files.append(os.path.join(save_path, media_filename))
                            add_status(f"Found media: {media_filename}", "info")

                # Combine date and time into Warsaw timezone datetime
                warsaw_tz = pytz.timezone('Europe/Warsaw')
                naive_datetime = datetime.combine(publication_date, publication_time)
                publication_datetime = warsaw_tz.localize(naive_datetime)

                add_status(f"Publication datetime: {publication_datetime.strftime('%Y-%m-%d %H:%M %Z')}", "info")

                # Create Notion page
                add_status("Creating Notion page (see console for details)...", "pending")
                result = notion.create_page_from_generator_result(
                    generator_result=st.session_state.post_result,
                    source_url=reddit_url,
                    publication_date=publication_datetime,  # Pass datetime with timezone
                    media_files=media_files if media_files else None,
                    local_file_path=local_file_path,
                    upload_videos=True  # Upload both videos and images to Notion
                )

                print("="*80 + "\n")

                st.session_state.notion_result = result
                add_status("✅ Uploaded to Notion successfully!", "success")
                add_status(f"📄 Page URL: {result['url']}", "info")

            except Exception as e:
                add_status(f"Upload error: {str(e)}", "error")
                import traceback
                print(f"\n[ERROR] Upload failed:")
                print(traceback.format_exc())
                print("="*80 + "\n")

# Quick action buttons
st.markdown("---")
col1, col2 = st.columns(2)

with col1:
    if st.button("🚀 Download + Generate (Quick)", use_container_width=True):
        if not reddit_url or not style_guide or len(style_guide.strip()) < 20:
            add_status("Please provide Reddit URL and style guide", "error")
        else:
            clear_status()

            # Download
            add_status("Step 1/2: Downloading media...", "pending")
            try:
                downloader = RedditDownloader(download_folder)
                download_result = downloader.download(
                    url=reddit_url,
                    filename_prefix=filename_prefix,
                    download_comments=True
                )

                if download_result['success']:
                    st.session_state.download_result = download_result
                    # Clear cached research when downloading new content
                    st.session_state.cached_research = None
                    add_status("Downloaded successfully", "success")

                    # Generate
                    add_status("Step 2/2: Generating post...", "pending")

                    # Initialize provider
                    if llm_provider_choice == "Claude":
                        provider = ClaudeProvider(api_key=claude_api_key, model_name=claude_model)
                    elif llm_provider_choice == "OpenAI":
                        provider = OpenAIProvider(
                            api_key=openai_api_key,
                            model_name=openai_model,
                            search_api_key=search_api_key,
                            search_provider=search_provider
                        )
                    else:
                        provider = GeminiProvider(api_key=gemini_api_key, model_name=gemini_model)

                    generator = PostGenerator(provider)

                    # Use manual content if provided
                    custom_research = None
                    if st.session_state.manual_content and st.session_state.manual_content.strip():
                        custom_research = st.session_state.manual_content
                        add_status("Using manual content...", "info")

                    post_result = generator.generate_from_reddit(
                        reddit_download_result=download_result,
                        style_guide=style_guide,
                        tone=tone,
                        target_length=target_length,
                        analyze_media=analyze_media,
                        custom_research=custom_research,
                        enhance_with_comments=enhance_with_comments
                    )

                    # Track session cost
                    usage = post_result.get('usage', {})
                    total_cost = usage.get('total_cost', 0)
                    if total_cost > 0:
                        st.session_state.session_total_cost += total_cost

                    # Add to version history
                    st.session_state.post_versions.append({
                        'result': post_result.copy(),
                        'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                        'style_guide': style_guide,
                        'tone': tone,
                        'target_length': target_length
                    })
                    st.session_state.selected_version_idx = len(st.session_state.post_versions) - 1

                    st.session_state.post_result = post_result
                    # Increment counter to force GUI refresh with new content
                    st.session_state.post_generation_count += 1
                    add_status(f"Post generated successfully! (Version {len(st.session_state.post_versions)})", "success")
                    if total_cost > 0:
                        add_status(f"Cost: ${total_cost:.4f}", "info")
                else:
                    add_status(f"Download failed: {download_result.get('error')}", "error")

            except Exception as e:
                add_status(f"Error: {str(e)}", "error")

with col2:
    if st.button("🔄 Reset All", use_container_width=True):
        st.session_state.download_result = None
        st.session_state.post_result = None
        st.session_state.notion_result = None
        st.session_state.cached_research = None  # Clear cached research
        st.session_state.post_versions = []  # Clear version history
        st.session_state.selected_version_idx = 0
        st.session_state.session_total_cost = 0.0  # Reset session cost
        clear_status()
        add_status("Reset complete", "info")
        st.rerun()

st.markdown("---")

# ============================================================================
# OUTPUT
# ============================================================================

st.header("📊 Output")

# Status messages
if st.session_state.status_messages:
    st.subheader("Status")
    for msg in st.session_state.status_messages[-5:]:  # Show last 5 messages
        st.text(msg)
    st.markdown("---")

# Generated post preview with version history
if st.session_state.post_versions:
    # Display session total cost
    if st.session_state.session_total_cost > 0:
        st.info(f"💰 Session Total: **${st.session_state.session_total_cost:.4f}** ({len(st.session_state.post_versions)} generations)")

    st.subheader(f"Generated Posts ({len(st.session_state.post_versions)} versions)")

    # Version selector
    if len(st.session_state.post_versions) > 1:
        version_labels = [f"Version {i+1} ({v['timestamp']})" for i, v in enumerate(st.session_state.post_versions)]
        selected_label = st.selectbox(
            "Select version to use for Notion:",
            options=version_labels,
            index=st.session_state.selected_version_idx,
            key="version_selector"
        )
        st.session_state.selected_version_idx = version_labels.index(selected_label)

    # Get selected version
    selected_version = st.session_state.post_versions[st.session_state.selected_version_idx]
    st.session_state.post_result = selected_version['result']  # Update post_result to selected version

    # Show all versions side-by-side
    num_versions = len(st.session_state.post_versions)
    st.write("**All Versions:**")

    # Process versions in rows of 3
    for row_start in range(0, num_versions, 3):
        cols = st.columns(min(3, num_versions - row_start))
        for col_idx, version_idx in enumerate(range(row_start, min(row_start + 3, num_versions))):
            version = st.session_state.post_versions[version_idx]
            with cols[col_idx]:
                is_selected = version_idx == st.session_state.selected_version_idx
                st.markdown(f"### {'✅ ' if is_selected else ''}Version {version_idx + 1}")
                st.caption(f"Created: {version['timestamp']}")
                st.caption(f"Tone: {version['tone']}, Length: {version['target_length']}w")

                # Display cost information
                usage = version['result'].get('usage', {})
                total_cost = usage.get('total_cost', 0)
                if total_cost > 0:
                    research_cost = usage.get('research', {}).get('cost', 0) if usage.get('research') else 0
                    gen_cost = usage.get('generation', {}).get('cost', 0) if usage.get('generation') else 0
                    total_tokens = usage.get('total_tokens', 0)
                    st.caption(f"💰 ${total_cost:.4f} (R: ${research_cost:.4f} | G: ${gen_cost:.4f})")
                    st.caption(f"📊 {total_tokens:,} tokens ({usage.get('total_input_tokens', 0):,} in / {usage.get('total_output_tokens', 0):,} out)")

                # Editable title with dropdown for 5 variations + custom option
                titles = version['result'].get('titles', [])
                if titles and len(titles) > 0:
                    title_options = titles + ["✏️ Custom (edit below)"]
                    current_title = version['result'].get('title', titles[0])

                    # Find current selection
                    if current_title in titles:
                        default_idx = titles.index(current_title)
                    else:
                        default_idx = len(titles)  # Custom option

                    selected_title_option = st.selectbox(
                        "Title",
                        options=title_options,
                        index=default_idx,
                        key=f"title_select_v{version_idx}"
                    )

                    if selected_title_option == "✏️ Custom (edit below)":
                        edited_title = st.text_input(
                            "Custom title:",
                            value=current_title,
                            key=f"title_custom_v{version_idx}"
                        )
                    else:
                        edited_title = selected_title_option

                    # Update the version's title
                    st.session_state.post_versions[version_idx]['result']['title'] = edited_title
                else:
                    edited_title = st.text_input(
                        "Title:",
                        value=version['result'].get('title', ''),
                        key=f"title_v{version_idx}"
                    )
                    st.session_state.post_versions[version_idx]['result']['title'] = edited_title

                # Show body preview (editable for all versions)
                body = version['result'].get('body', '')
                edited_body = st.text_area(
                    "Body",
                    value=body,
                    height=300,
                    key=f"body_v{version_idx}",
                    help="Edit or copy this text. Changes are saved automatically."
                )
                # Update body if edited
                if edited_body != body:
                    st.session_state.post_versions[version_idx]['result']['body'] = edited_body
                st.caption(f"{len(edited_body.split())} words")

    st.markdown("---")

    # ========================================================================
    # PARAGRAPH REGENERATION SECTION
    # ========================================================================
    with st.expander("✨ Regenerate Text Selection", expanded=False):
        st.markdown("**Regenerate specific parts of your post**")
        st.caption("Copy any text from above, paste below, and regenerate with different instructions.")

        col1, col2 = st.columns([3, 1])

        with col1:
            selected_text = st.text_area(
                "Text to regenerate:",
                value=st.session_state.paragraph_regen_text,
                height=100,
                placeholder="Copy and paste text from your post here...",
                help="Select any portion of text from the generated post above"
            )
            st.session_state.paragraph_regen_text = selected_text

        with col2:
            st.markdown("**Action:**")
            regen_action = st.selectbox(
                "Choose action",
                [
                    "Rewrite (same meaning)",
                    "Make shorter",
                    "Make longer/expand",
                    "Change tone",
                    "Simplify language",
                    "Add more detail",
                    "Make more technical",
                    "Make more casual"
                ],
                label_visibility="collapsed"
            )

            # If "Change tone" selected, show tone input
            custom_instruction = ""
            if regen_action == "Change tone":
                custom_instruction = st.text_input(
                    "New tone:",
                    placeholder="e.g., casual, formal, humorous"
                )

        # Generate button
        if st.button("🔄 Generate Alternative", use_container_width=True):
            if not selected_text or len(selected_text.strip()) < 10:
                st.error("Please paste text (at least 10 characters) to regenerate")
            else:
                # Check if we have LLM provider
                if not (llm_provider_choice and
                       ((llm_provider_choice == "Claude" and claude_api_key) or
                        (llm_provider_choice == "OpenAI" and openai_api_key) or
                        (llm_provider_choice == "Gemini" and gemini_api_key))):
                    st.error("Please configure LLM provider in settings first")
                else:
                    with st.spinner("Regenerating text..."):
                        try:
                            # Initialize provider
                            if llm_provider_choice == "Claude":
                                provider = ClaudeProvider(api_key=claude_api_key, model_name=claude_model)
                            elif llm_provider_choice == "OpenAI":
                                provider = OpenAIProvider(
                                    api_key=openai_api_key,
                                    model_name=openai_model,
                                    search_api_key=search_api_key,
                                    search_provider=search_provider
                                )
                            else:
                                provider = GeminiProvider(api_key=gemini_api_key, model_name=gemini_model)

                            # Build prompt based on action
                            action_prompts = {
                                "Rewrite (same meaning)": "Rewrite the following text with the same meaning but using different words and sentence structure:",
                                "Make shorter": "Condense the following text to be more concise while keeping the main points:",
                                "Make longer/expand": "Expand the following text with more detail and elaboration:",
                                "Change tone": f"Rewrite the following text in a {custom_instruction if custom_instruction else 'different'} tone:",
                                "Simplify language": "Simplify the following text to make it easier to understand:",
                                "Add more detail": "Rewrite the following text with additional details and examples:",
                                "Make more technical": "Rewrite the following text in a more technical and precise style:",
                                "Make more casual": "Rewrite the following text in a more casual and conversational style:"
                            }

                            prompt = f"""{action_prompts[regen_action]}

Original text:
{selected_text}

Regenerated text:"""

                            # Use the provider's client directly for simple text generation
                            if llm_provider_choice == "Claude":
                                response = provider.client.messages.create(
                                    model=provider.model_name,
                                    max_tokens=len(selected_text.split()) * 3,  # Allow expansion
                                    temperature=0.7,
                                    messages=[{"role": "user", "content": prompt}]
                                )
                                regenerated = response.content[0].text.strip()

                            elif llm_provider_choice == "OpenAI":
                                response = provider.client.chat.completions.create(
                                    model=provider.model_name,
                                    messages=[{"role": "user", "content": prompt}],
                                    max_tokens=len(selected_text.split()) * 3,
                                    temperature=0.7
                                )
                                regenerated = response.choices[0].message.content.strip()

                            else:  # Gemini
                                from google.genai.types import GenerateContentConfig
                                response = provider.client.models.generate_content(
                                    model=provider.model_name,
                                    contents=prompt,
                                    config=GenerateContentConfig(
                                        temperature=0.7,
                                        max_output_tokens=len(selected_text.split()) * 3,
                                        safety_settings=provider.safety_settings,
                                    )
                                )
                                regenerated = response.text.strip()

                            st.session_state.paragraph_regen_result = regenerated
                            st.success("✅ Alternative generated!")

                        except Exception as e:
                            st.error(f"Regeneration failed: {str(e)}")

        # Show result if available
        if st.session_state.paragraph_regen_result:
            st.markdown("---")
            st.markdown("**✨ Generated Alternative:**")

            col1, col2 = st.columns([4, 1])
            with col1:
                st.text_area(
                    "Result:",
                    value=st.session_state.paragraph_regen_result,
                    height=150,
                    help="Copy this text and paste it into your post above",
                    key="regen_result_display"
                )

            with col2:
                if st.button("📋 Copy to Clipboard", help="Copy the regenerated text"):
                    st.info("Select and copy the text above")

                if st.button("🔄 Try Again", help="Regenerate with same settings"):
                    st.rerun()

                if st.button("🗑️ Clear", help="Clear regeneration results"):
                    st.session_state.paragraph_regen_text = ""
                    st.session_state.paragraph_regen_result = ""
                    st.rerun()

    st.markdown("---")

    # Action buttons for selected version
    selected_result = st.session_state.post_versions[st.session_state.selected_version_idx]['result']
    col1, col2 = st.columns(2)

    with col1:
        if st.button("💾 Save Selected Version as TXT", use_container_width=True):
            try:
                if st.session_state.download_result:
                    save_path = st.session_state.download_result.get('save_path', './drafts')
                    media_filename = st.session_state.download_result.get('media_filename', '')
                    if media_filename:
                        base_name = os.path.splitext(media_filename)[0]
                        parts = base_name.split('_')
                        prefix_timestamp = '_'.join(parts[:-1]) if len(parts) >= 3 else base_name
                    else:
                        prefix_timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                else:
                    save_path = "./drafts"
                    prefix_timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

                os.makedirs(save_path, exist_ok=True)
                post_file = os.path.join(save_path, f'{prefix_timestamp}_post_v{st.session_state.selected_version_idx + 1}.txt')

                with open(post_file, 'w', encoding='utf-8') as f:
                    f.write("=" * 80 + "\n")
                    f.write(f"GENERATED POST - VERSION {st.session_state.selected_version_idx + 1}\n")
                    f.write(f"Generated: {selected_version['timestamp']}\n")
                    f.write("=" * 80 + "\n\n")
                    f.write(f"TITLE:\n{selected_result['title']}\n\n")
                    f.write("=" * 80 + "\n\n")
                    f.write(f"BODY:\n{selected_result['body']}\n")

                add_status(f"Saved version {st.session_state.selected_version_idx + 1}: {post_file}", "success")
                st.success(f"Saved to {post_file}")
            except Exception as e:
                add_status(f"Save error: {str(e)}", "error")
                st.error(f"Error: {str(e)}")

    with col2:
        # This button uses the main "Upload to Notion" functionality
        st.write("Use '☁️ Upload to Notion' button above to upload selected version")

# Download result info
if st.session_state.download_result:
    with st.expander("📦 Download Details"):
        st.json(st.session_state.download_result)

# Notion result info
if st.session_state.notion_result:
    with st.expander("☁️ Notion Upload Details"):
        st.json(st.session_state.notion_result)

# Footer
st.markdown("---")
st.markdown(
    "<div style='text-align: center; color: gray;'>"
    "Reddit to Notion Content Pipeline | Built with Streamlit"
    "</div>",
    unsafe_allow_html=True
)
