# Setup Guide - Reddit to Notion Pipeline

## Quick Start (5 minutes)

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure API Keys

**Option A: Using .env file (Recommended)**

1. Copy the template:
   ```bash
   cp .env.example .env
   ```

2. Edit `.env` with your favorite text editor:
   ```bash
   # Windows
   notepad .env

   # Mac/Linux
   nano .env
   # or
   code .env
   ```

3. Fill in your API keys:
   ```bash
   CLAUDE_API_KEY=sk-ant-your-actual-key-here
   OPENAI_API_KEY=sk-your-actual-key-here
   GEMINI_API_KEY=your-actual-key-here
   TAVILY_API_KEY=tvly-your-actual-key-here
   NOTION_API_KEY=secret_your-actual-key-here
   NOTION_DATABASE_ID=your-database-id-here
   ```

4. Save and close

**Option B: Enter in app (Session-only)**

If you don't create a `.env` file, you can enter API keys directly in the Streamlit interface. They won't be saved between sessions.

### 3. Run the App

```bash
streamlit run src/gui/app.py
```

---

## Security Notes

✅ **Safe:** `.env` file is gitignored - your API keys will NOT be committed
✅ **Safe:** Keys are loaded from environment, never hardcoded
✅ **Safe:** Password fields mask your API keys in the UI
⚠️ **Warning:** Never commit your `.env` file to git
⚠️ **Warning:** Don't share your `.env` file with others

---

## Getting API Keys

### Claude (Anthropic)
1. Go to https://console.anthropic.com/
2. Navigate to API Keys
3. Create a new key
4. Copy the key (starts with `sk-ant-`)

### OpenAI
1. Go to https://platform.openai.com/api-keys
2. Create new secret key
3. Copy the key (starts with `sk-`)

### Gemini (Google AI)
1. Go to https://aistudio.google.com/app/apikey
2. Create API key
3. Copy the key

### Tavily Search (for OpenAI web search)
1. Go to https://tavily.com/
2. Sign up for free tier
3. Get API key from dashboard
4. Copy the key (starts with `tvly-`)

### Notion
1. Go to https://www.notion.so/my-integrations
2. Create new integration
3. Copy the Internal Integration Token (starts with `secret_`)
4. Share your database with the integration
5. Copy the database ID from the database URL:
   ```
   https://notion.so/workspace/DATABASE_ID?v=...
                              ^^^^^^^^^^^
   ```

---

## Advanced Configuration

### Default Settings

You can also set default preferences in `.env`:

```bash
# Model Selection
CLAUDE_MODEL=claude-haiku-4-5-20251001
OPENAI_MODEL=gpt-4o-mini
GEMINI_MODEL=gemini-2.5-flash

# Search Provider
SEARCH_PROVIDER=tavily

# Download Settings
DOWNLOAD_FOLDER=./downloads
```

### Multiple Environments

For different setups (dev/prod), create multiple files:

- `.env.dev` - Development keys
- `.env.prod` - Production keys

Load specific one:
```bash
cp .env.dev .env
streamlit run src/gui/app.py
```

---

## Troubleshooting

### "API key not found" error
- Check that `.env` file exists in project root
- Verify no typos in variable names
- Restart Streamlit after editing `.env`

### "✅ Loaded from .env file" not showing
- Make sure you saved the `.env` file
- Check that keys are not empty in `.env`
- Reload the app (Ctrl+C and restart)

### Keys not loading
- Ensure `.env` is in the project root (same folder as `requirements.txt`)
- Check for syntax errors in `.env` (no quotes needed around values)
- Make sure no spaces around `=` sign

### Still need help?
Check `.env.example` for the correct format.

---

## What Happens When?

| Scenario | Result |
|----------|--------|
| `.env` exists with keys | ✅ Keys auto-loaded, visible in UI with checkmark |
| `.env` missing | ⚠️ Empty fields, enter manually (session-only) |
| `.env` has some keys | ✅ Partial auto-load, fill in missing ones manually |
| You override in UI | ✅ UI value used (doesn't change `.env` file) |

---

## Security Checklist

Before committing to git:

```bash
# Verify .env is gitignored
git status

# Should NOT see:
#   .env
#   modified: .env

# Should see (if you created it):
#   Untracked files:
#     .env.example
```

If `.env` appears in `git status`:
```bash
# Remove it from git (keeps local file)
git rm --cached .env

# Make sure .gitignore contains:
# .env
# *.env
```

---

## Backup Your Keys

**Important:** Keep a backup of your `.env` file somewhere safe:
- Password manager (1Password, Bitwarden, etc.)
- Encrypted USB drive
- Secure notes app

**Don't lose your master `.env` file!**
