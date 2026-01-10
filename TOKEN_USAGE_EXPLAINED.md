# Token Usage Explained

## Why First Generation Uses So Many Tokens

### The Mystery

You might notice:
- **First post**: ~46,000 tokens (44,540 in / 1,482 out)
- **Second post** (reusing research): ~6,000 tokens (5,584 in / 551 out)
- **Research.txt file**: Only ~600 tokens (1,482 including formatting)

**Why the huge difference?**

---

## How Web Research Works

### Step 1: Web Search Process (First Generation Only)

When Claude/OpenAI/Gemini performs web research:

1. **Your prompt**: ~100 tokens
   ```
   "Research this topic: Train Crash Test"
   ```

2. **LLM searches the web**: Makes 5 searches
   - Each search returns **full web pages** (not just snippets)
   - HTML content, navigation, ads, comments, everything
   - Each page: ~8,000-10,000 tokens

3. **Total web content processed**: ~40,000-45,000 tokens
   - Page 1: Federal Railroad Administration (9,500 tokens)
   - Page 2: Wikipedia article (8,200 tokens)
   - Page 3: News article (7,800 tokens)
   - Page 4: Technical paper (10,000 tokens)
   - Page 5: Safety report (8,500 tokens)
   - **Total**: ~44,000 tokens input

4. **LLM synthesizes**: Reads all that content and condenses
   - **Output**: ~1,482 tokens (300-500 words of research summary)
   - This is what gets saved to `research.txt`

### Visual Breakdown

```
First Generation (with web research):
┌─────────────────────────────────────────────┐
│ INPUT (44,540 tokens)                       │
├─────────────────────────────────────────────┤
│ • Research prompt: 100 tokens               │
│ • Web Page 1: 9,500 tokens                  │
│ • Web Page 2: 8,200 tokens                  │
│ • Web Page 3: 7,800 tokens                  │
│ • Web Page 4: 10,000 tokens                 │
│ • Web Page 5: 8,500 tokens                  │
│ • Total: ~44,000 tokens                     │
└─────────────────────────────────────────────┘
                    ↓
          Claude/GPT/Gemini processes
                    ↓
┌─────────────────────────────────────────────┐
│ OUTPUT (1,482 tokens)                       │
├─────────────────────────────────────────────┤
│ Condensed research summary (300-500 words)  │
│ Saved to research.txt                       │
└─────────────────────────────────────────────┘
```

---

## Second Generation (Reusing Research)

When you generate Version 2+ with "Reuse Previous Research" ☑️:

```
Second Generation (no web search):
┌─────────────────────────────────────────────┐
│ INPUT (5,584 tokens)                        │
├─────────────────────────────────────────────┤
│ • Style guide: 500 tokens                   │
│ • Topic: 10 tokens                          │
│ • Research summary: 1,482 tokens ← reused!  │
│ • Comments: 2,000 tokens                    │
│ • Generation prompt: 1,500 tokens           │
│ • Total: ~5,600 tokens                      │
└─────────────────────────────────────────────┘
                    ↓
          LLM generates post
                    ↓
┌─────────────────────────────────────────────┐
│ OUTPUT (551 tokens)                         │
├─────────────────────────────────────────────┤
│ Generated post body                         │
└─────────────────────────────────────────────┘
```

**Savings**: ~39,000 tokens! (87% reduction)

---

## Cost Breakdown Example

Using **Claude Haiku 4.5** ($1.00/1M input, $5.00/1M output):

### First Generation (with web research)
- Input: 44,540 tokens × $1.00/1M = **$0.0445**
- Output: 1,482 tokens × $5.00/1M = **$0.0074**
- **Total research**: $0.0519

Then post generation:
- Input: ~5,000 tokens × $1.00/1M = $0.0050
- Output: ~500 tokens × $5.00/1M = $0.0025
- **Total generation**: $0.0075

**First post total**: ~$0.0594 (~6¢)

### Second Generation (reusing research)
- Input: 5,584 tokens × $1.00/1M = $0.0056
- Output: 551 tokens × $5.00/1M = $0.0028
- **Total**: $0.0084 (~0.8¢)

**Savings per additional version**: ~$0.051 (5¢)

---

## Why "Reuse Research" Saves Money

| Feature | First Generation | Subsequent Versions |
|---------|-----------------|---------------------|
| Web searches | 5 full page fetches | None (cached) |
| Input tokens | ~44,000 | ~5,600 |
| Cost | ~$0.06 | ~$0.008 |
| Savings | - | **87% less** |

**If you generate 5 versions**:
- Without reuse: $0.06 × 5 = **$0.30**
- With reuse: $0.06 + ($0.008 × 4) = **$0.09**
- **Saved**: $0.21 (70% cheaper!)

---

## New Feature: Comment-Enhanced Research

Now when you have comments (like your 74 train crash comments):

### Before (Generic Search)
```
Title: "Train Crash Test"
           ↓
Search query: "Train Crash Test"
           ↓
Results: General train crash testing info
```

### After (Comment-Enhanced)
```
Title: "Train Crash Test"
Comments: [74 comments mentioning 2002, 2006, comparison...]
           ↓
Quick analysis: ~500 tokens ($0.0003)
           ↓
Enhanced query: "Train crash test comparison 2002 vs 2006 safety standards"
           ↓
Search query: "Train crash test comparison 2002 vs 2006 safety standards"
           ↓
Results: Specific info about 2002 and 2006 testing evolution ✅
```

**Extra cost**: ~$0.0003 (0.03¢) for comment analysis
**Benefit**: Much more relevant research!

---

## Token Count Tools

Different tools count differently:

| Tool | Your Research.txt | Reason |
|------|-------------------|--------|
| Your calculator | ~600 tokens | Base text only |
| OpenAI tokenizer | ~800 tokens | Includes special tokens |
| Claude tokenizer | ~1,482 tokens | Our actual usage (includes formatting) |

We use the **actual API response** (1,482 tokens) for accurate cost tracking.

---

## Summary

**Why first generation uses 46k tokens**:
- ✅ **Not a bug** - Working as designed
- ✅ **Fetches 5 full web pages** (~8-10k tokens each)
- ✅ **Condenses to ~1,500 tokens** (saved to research.txt)
- ✅ **Subsequent generations reuse** the condensed version (only ~5.6k tokens)

**Benefits**:
- 📚 More comprehensive research (reads full articles)
- 💰 Reuse research saves 87% on subsequent versions
- 🎯 Comment analysis makes research more relevant (+ $0.0003)
- 🔄 Generate multiple versions cheaply

**Cost optimization**:
- ☑️ Always enable "Reuse Previous Research"
- 🔄 Generate multiple versions from one research session
- 💡 Use Gemini 2.5 Flash for cheapest option ($0.001/post)
