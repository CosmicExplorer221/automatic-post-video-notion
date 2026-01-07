# Implementation Notes

## Recent Updates

### Update 2026-01-06: Claude Web Search Fix
- **Fixed:** Claude now uses native `web_search_20250305` tool instead of `extended_thinking`
- **Issue:** Previous implementation didn't actually perform web searches
- **Solution:** Added `tools=[{"type": "web_search_20250305", "name": "web_search", "max_uses": 5}]` parameter
- **Cost:** Web search costs $10 per 1,000 searches (plus token costs)
- **Requirement:** Organization admin must enable web search in Anthropic Console
- **File updated:** src/llm/claude_provider.py

### Update 2026-01-06: Claude 4.5 Models
- **Changed:** Updated all Claude model IDs to Claude 4.5 series (January 2026)
- **Old models:** claude-3-5-haiku-20241022, claude-3-5-sonnet-20241022
- **New models:** claude-haiku-4-5-20251001, claude-sonnet-4-5-20250929, claude-opus-4-5-20251101
- **Files updated:** src/llm/claude_provider.py, src/gui/app.py, IMPLEMENTATION_NOTES.md
- **Breaking change:** Old model IDs will return 404 errors

---

## Features Implemented

### 1. Model Selection Dropdown (Cost Optimization)

**Location:** `src/gui/app.py`

**What Changed:**
- Added model selection dropdown for each LLM provider in the sidebar
- Shows estimated cost per post for each model
- Defaults to cheapest model for each provider

**Model Options:**

**Claude:**
- Haiku 4.5 (claude-haiku-4-5-20251001) (~$0.01/post) - **Default** ✅
- Sonnet 4.5 (claude-sonnet-4-5-20250929) (~$0.05/post)
- Opus 4.5 (claude-opus-4-5-20251101) (~$0.15/post)

**OpenAI:**
- GPT-4o Mini (~$0.005/post) - **Default** ✅
- GPT-4o (~$0.03/post)
- GPT-4 Turbo (~$0.05/post)

**Gemini:**
- Flash 2.0 Exp (~$0.001/post) - **Default** ✅
- Flash 1.5 (~$0.001/post)
- Pro 1.5 (~$0.01/post)

**Cost Savings:**
- **80-95% cheaper** than using premium models
- Haiku quality is excellent for social media posts
- Can switch to premium models for important content

**GUI Changes:**
- Model dropdown appears under each provider's API key
- Cost estimate shown as caption: "💰 Est. cost per post: ~$0.01"
- Model name displayed in connection test results

---

### 2. Save Research & Post to Download Folder

**Location:** `src/generators/post_generator.py`

**What Changed:**
- Modified `generate_from_reddit()` method
- Automatically saves research and generated post alongside media
- Uses same prefix and timestamp as video/comments

**Files Created:**
```
downloads/
  reddit_content_20260105_163143/
    ├── reddit_content_20260105_163143.mp4
    ├── reddit_content_20260105_163143_comments.txt
    ├── reddit_content_20260105_163143_research.txt  ← NEW
    └── reddit_content_20260105_163143_post.txt      ← NEW
```

**Research File Format:**
```
================================================================================
WEB RESEARCH FINDINGS
Topic: [Video Title]
Generated: 2026-01-05 16:45:23
================================================================================

[Web search results and synthesized findings]
```

**Post File Format:**
```
================================================================================
GENERATED POST
Topic: [Video Title]
Tone: professional
Target Length: 500 words
Generated: 2026-01-05 16:45:45
================================================================================

TITLE:
[Generated Title]

================================================================================

BODY:
[Generated post body]
```

**Benefits:**
- Everything for one post stays together
- Can review research before regenerating
- Keep records of LLM findings
- Can reuse research without re-searching (saves API calls)
- Easy to audit what information was used

**Error Handling:**
- Gracefully continues if save fails (doesn't break workflow)
- Logs warning but returns successful result
- Preserves all generated content in return value

---

## How to Use

### Using Model Selection:

1. Open Streamlit GUI
2. In sidebar, expand "🤖 LLM Provider"
3. Select your provider (Claude/OpenAI/Gemini)
4. **Select model from dropdown** (defaults to cheapest)
5. See cost estimate below dropdown
6. Continue with normal workflow

**Recommendation:**
- Start with cheapest model (Haiku/Mini/Flash)
- Only upgrade if you need better quality
- Most use cases work great with cheap models

### Accessing Saved Research:

1. After generating a post, check the download folder
2. Find files with same prefix as video:
   - `*_research.txt` - Web research findings
   - `*_post.txt` - Generated post with metadata
3. Open in any text editor to review

**Use Cases:**
- Review what LLM researched
- Regenerate post with different style (reuse research)
- Share research with team
- Audit/verify information sources
- Keep records for compliance

---

## Testing

### Test Model Selection:
1. Select Claude → Choose Haiku
2. Click "Test Connections"
3. Should see: "✅ Claude connection successful (claude-haiku-3-5-20241022)"
4. Generate a post → Should use Haiku (check costs in usage dashboard)

### Test File Saving:
1. Download Reddit content
2. Generate post
3. Check `downloads/[prefix]_[timestamp]/` folder
4. Should see 4 files:
   - Video/image
   - Comments
   - Research (NEW)
   - Post (NEW)

---

## Cost Comparison

### Before (Default Sonnet):
- Single post: ~$0.05
- 100 posts: ~$5.00

### After (Default Haiku):
- Single post: ~$0.01
- 100 posts: ~$1.00

**Savings: $4.00 per 100 posts (80% reduction)** 💰

---

## Technical Details

### Code Changes:

**1. GUI (`src/gui/app.py`):**
- Lines 83-99: Added Claude model selection
- Lines 107-122: Added OpenAI model selection
- Lines 141-156: Added Gemini model selection
- Lines 186, 365, 474: Updated provider initialization to pass `model_name`

**2. Post Generator (`src/generators/post_generator.py`):**
- Line 7: Added `datetime` import
- Lines 249-303: Added research/post saving logic
- Extracts prefix and timestamp from filename
- Saves with consistent naming
- Includes metadata headers

### Filename Extraction Logic:
```python
# From: reddit_content_20260105_163143_Title.mp4
# Extract: reddit_content_20260105_163143
base_name = os.path.splitext(media_filename)[0]
parts = base_name.split('_')
prefix_timestamp = '_'.join(parts[:-1])  # Remove title part
```

---

## Future Enhancements

### Possible Additions:
1. **Research caching**: Don't re-research same topic
2. **Post versioning**: Save multiple versions with v1, v2, etc.
3. **Research summary**: Create condensed version for quick review
4. **Cost tracking**: Log actual costs per operation
5. **Model comparison**: A/B test different models on same content

---

## Rollback Instructions

If you need to revert these changes:

**Model Selection:**
1. Remove model dropdown lines in `app.py`
2. Remove `model_name` parameter from provider initializations
3. Providers will use default models

**File Saving:**
1. Remove lines 249-303 in `post_generator.py`
2. Change `result = self.generate(...)` back to `return self.generate(...)`
3. Remove `datetime` import

---

## Troubleshooting

### Claude Web Search Not Working

If Claude research returns "I cannot actually perform web searches", check:

1. **API Access**: Your organization admin must enable web search in the Anthropic Console
2. **Model Version**: Web search requires Claude 4.5+ models (Haiku/Sonnet/Opus 4.5)
3. **API Key Permissions**: Verify your API key has web search access

**Error Example:**
```
"I cannot actually perform web searches or access real-time internet information."
```

**Solution:** Contact your organization admin to enable web search, or use Gemini provider which has built-in Google Search grounding.

### Web Search Costs

- Base cost: $10 per 1,000 searches
- Plus: Standard token costs for search results
- Default limit: 5 searches per research request
- Typical cost per post: ~$0.01-0.05 (search) + ~$0.01-0.15 (model)

---

## Notes

- Model selection is stored in GUI session (not persisted)
- File saving is automatic (no configuration needed)
- Old posts don't have research/post files (only new ones)
- Research file only created if research was performed
- All changes are backward compatible

---

**Last Updated:** 2026-01-06
**Version:** 1.3.0
