"""
Streamlit GUI for Reddit to Notion Content Pipeline
"""

import streamlit as st
import os
import sys
from datetime import date, datetime
from pathlib import Path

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
            claude_api_key = st.text_input(
                "Claude API Key",
                type="password",
                help="Your Anthropic API key (sk-ant-...)"
            )
            claude_model = st.selectbox(
                "Model",
                [
                    "claude-haiku-4-5-20251001",
                    "claude-sonnet-4-5-20250929",
                    "claude-opus-4-5-20251101"
                ],
                index=0,  # Default to Haiku 4.5 (cheapest, newest)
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
            openai_api_key = st.text_input(
                "OpenAI API Key",
                type="password",
                help="Your OpenAI API key (sk-...)"
            )
            openai_model = st.selectbox(
                "Model",
                [
                    "gpt-4o-mini",
                    "gpt-4o",
                    "gpt-4-turbo"
                ],
                index=0,  # Default to mini (cheapest)
                help="Mini: $0.005/post (fastest, cheapest) | GPT-4o: $0.03/post (balanced) | Turbo: $0.05/post"
            )
            cost_map = {
                "gpt-4o-mini": "~$0.005",
                "gpt-4o": "~$0.03",
                "gpt-4-turbo": "~$0.05"
            }
            st.caption(f"💰 Est. cost per post: {cost_map.get(openai_model, 'Unknown')}")

            search_provider = st.selectbox(
                "Search Provider",
                ["tavily", "serper"],
                help="Web search API to use"
            )
            search_api_key = st.text_input(
                f"{search_provider.title()} API Key",
                type="password",
                help=f"API key for {search_provider.title()} search"
            )

        elif llm_provider_choice == "Gemini":
            gemini_api_key = st.text_input(
                "Gemini API Key",
                type="password",
                help="Your Google AI API key"
            )
            gemini_model = st.selectbox(
                "Model",
                [
                    "gemini-2.5-flash",
                    "gemini-1.5-flash",
                    "gemini-1.5-pro"
                ],
                index=0,  # Default to 2.5 Flash (cheapest/fastest)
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
        notion_api_key = st.text_input(
            "Notion API Key",
            type="password",
            help="Your Notion integration secret"
        )
        notion_database_id = st.text_input(
            "Database ID",
            help="The ID of your Notion database"
        )

    # Download Settings
    with st.expander("📁 Download Settings", expanded=False):
        download_folder = st.text_input(
            "Download Folder",
            value="./downloads",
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
                    notion = NotionClient(
                        api_key=notion_api_key,
                        database_id=notion_database_id
                    )
                    if notion.test_connection():
                        add_status("Notion connection successful", "success")
                    else:
                        add_status("Notion connection failed", "error")
            except Exception as e:
                add_status(f"Notion connection error: {str(e)}", "error")

# ============================================================================
# MAIN AREA - STYLE SETTINGS
# ============================================================================

st.header("✍️ Style Settings")

col1, col2 = st.columns([3, 1])

with col1:
    style_guide = st.text_area(
        "Writing Style Guide",
        height=150,
        placeholder="""Describe your writing style or paste example posts here...

Example:
- I write in a conversational, engaging tone
- Short paragraphs (2-3 sentences)
- Use rhetorical questions
- Include real-world examples
- Professional but approachable""",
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

col1, col2 = st.columns(2)

with col1:
    filename_prefix = st.text_input(
        "Filename Prefix",
        value="reddit_content",
        help="Prefix for downloaded files"
    )

with col2:
    publication_date = st.date_input(
        "📅 Notion Publication Date",
        value=date.today(),
        help="Date to set in Notion page"
    )

analyze_media = st.checkbox(
    "Analyze media if it's an image (graphs/infographics)",
    value=False,
    help="Enable image analysis for static images (not videos)"
)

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

                # Check if we should reuse existing research
                custom_research = None
                if reuse_research and 'cached_research' in st.session_state:
                    custom_research = st.session_state.cached_research
                    add_status("Reusing previous research (saving API costs)...", "info")
                else:
                    add_status("Researching topic...", "pending")

                result = generator.generate_from_reddit(
                    reddit_download_result=st.session_state.download_result,
                    style_guide=style_guide,
                    tone=tone,
                    target_length=target_length,
                    analyze_media=analyze_media,
                    custom_research=custom_research  # Pass cached research if available
                )

                # Cache the research for future regenerations
                if 'research' in result:
                    st.session_state.cached_research = result['research']

                st.session_state.post_result = result
                # Increment counter to force GUI refresh with new content
                st.session_state.post_generation_count += 1
                add_status("Post generated successfully!", "success")
                add_status(f"Title: {result['title']}", "info")
                add_status(f"Length: {len(result['body'].split())} words", "info")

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
                notion = NotionClient(
                    api_key=notion_api_key,
                    database_id=notion_database_id
                )

                # Prepare media file path
                media_file_path = None
                local_file_path = None
                if st.session_state.download_result:
                    save_path = st.session_state.download_result.get('save_path', '')
                    media_filename = st.session_state.download_result.get('media_filename', '')

                    if save_path and media_filename:
                        media_file_path = os.path.join(save_path, media_filename)
                        local_file_path = save_path

                # Create Notion page
                result = notion.create_page_from_generator_result(
                    generator_result=st.session_state.post_result,
                    source_url=reddit_url,
                    publication_date=publication_date,
                    media_file_path=media_file_path,
                    local_file_path=local_file_path
                )

                st.session_state.notion_result = result
                add_status("Uploaded to Notion successfully!", "success")
                add_status(f"Page URL: {result['url']}", "info")

            except Exception as e:
                add_status(f"Upload error: {str(e)}", "error")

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
                    post_result = generator.generate_from_reddit(
                        reddit_download_result=download_result,
                        style_guide=style_guide,
                        tone=tone,
                        target_length=target_length,
                        analyze_media=analyze_media
                    )

                    st.session_state.post_result = post_result
                    # Increment counter to force GUI refresh with new content
                    st.session_state.post_generation_count += 1
                    add_status("Post generated successfully!", "success")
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

# Generated post preview
if st.session_state.post_result:
    st.subheader("Generated Post Preview")

    # Editable title (key changes on each generation to force refresh)
    edited_title = st.text_input(
        "Title",
        value=st.session_state.post_result.get('title', ''),
        key=f"edited_title_{st.session_state.post_generation_count}"
    )

    # Editable body (key changes on each generation to force refresh)
    edited_body = st.text_area(
        "Body",
        value=st.session_state.post_result.get('body', ''),
        height=400,
        key=f"edited_body_{st.session_state.post_generation_count}"
    )

    # Update session state with edits
    if edited_title != st.session_state.post_result.get('title'):
        st.session_state.post_result['title'] = edited_title
    if edited_body != st.session_state.post_result.get('body'):
        st.session_state.post_result['body'] = edited_body

    # Action buttons
    col1, col2, col3 = st.columns(3)

    with col1:
        if st.button("📋 Copy to Clipboard"):
            # Note: Actual clipboard copy requires additional JS/library
            st.info("Copy functionality requires browser extension or additional setup")

    with col2:
        if st.button("💾 Save Draft"):
            try:
                draft_dir = "./drafts"
                os.makedirs(draft_dir, exist_ok=True)

                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                draft_file = os.path.join(draft_dir, f"draft_{timestamp}.txt")

                with open(draft_file, 'w', encoding='utf-8') as f:
                    f.write(f"Title: {edited_title}\n\n")
                    f.write(edited_body)

                add_status(f"Draft saved: {draft_file}", "success")
                st.success(f"Saved to {draft_file}")
            except Exception as e:
                add_status(f"Save error: {str(e)}", "error")

    with col3:
        if st.button("☁️ Upload to Notion (from preview)"):
            if not notion_api_key or not notion_database_id:
                add_status("Notion credentials required", "error")
            else:
                try:
                    notion = NotionClient(
                        api_key=notion_api_key,
                        database_id=notion_database_id
                    )

                    result = notion.create_page(
                        title=edited_title,
                        body=edited_body,
                        source_url=reddit_url,
                        publication_date=publication_date
                    )

                    st.session_state.notion_result = result
                    add_status("Uploaded!", "success")
                    st.success(f"Published: {result['url']}")
                except Exception as e:
                    add_status(f"Upload error: {str(e)}", "error")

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
