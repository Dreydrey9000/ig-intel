---
name: ig-intel
description: >
  Watch Instagram videos and scrape full profiles using Playwright. Two modes:
  (1) WATCH — open any Instagram video/reel, screenshot it, download it, transcribe
  the audio, and give a full analysis with opinions on content, hooks, editing, and strategy.
  (2) SCRAPE — full profile intelligence: bio, stats, every post caption, reel detection,
  timestamps, alt text, and a structured report. No API keys required for core functionality —
  uses your logged-in Chrome profile. Triggers: "watch this reel", "analyze this video",
  "what do you think of this", any Instagram reel/post URL, "scrape their IG", "read their
  profile", "ig intel", "profile scraper", "what does their Instagram say", any Instagram
  handle for intelligence gathering.
---

# IG Intel — Watch Videos + Scrape Profiles

## What This Is

Two tools in one skill:

1. **WATCH** — Drop an Instagram URL. Claude opens the video, watches it (screenshots + transcription), and tells you what it thinks — content quality, hook strength, editing style, what's working, what's not.

2. **SCRAPE** — Drop a handle. Claude reads their entire profile — every post caption, bio, stats, reel detection — and builds a full intelligence report.

## How to Use

### Watch a Video
```
Watch this: https://www.instagram.com/reel/ABC123/
```
or
```
What do you think of this video? [instagram URL]
```

### Scrape a Profile
```
Scrape @daniellesmith09
```
or
```
Read their profile: https://www.instagram.com/someuser/
```

---

## WATCH Mode — How It Works

```
Instagram URL (reel or video post)
  │
  ▼
OPEN IN PLAYWRIGHT (Chrome profile — looks like a real user)
  │  Screenshot the video player
  ▼
DOWNLOAD VIDEO (yt-dlp + Chrome cookies)
  │  720p max — we need brain, not pixels
  ▼
EXTRACT KEY FRAMES (ffmpeg — 1 frame every 3 seconds)
  │  Screenshots of what's actually in the video
  ▼
TRANSCRIBE AUDIO (groq-transcribe or whisper fallback)
  │  Everything that was said, word for word
  ▼
EXTRACT PAGE CONTEXT (Playwright — caption, likes, comments, date)
  │  The metadata around the video
  ▼
OUTPUT: /tmp/ig-intel/videos/{video_id}/
  ├── video.mp4            (the downloaded video)
  ├── transcript.txt       (what was said)
  ├── page_screenshot.png  (the Instagram page)
  ├── frames/              (key frames from the video)
  │   ├── frame_00s.jpg
  │   ├── frame_03s.jpg
  │   └── ...
  ├── context.json         (caption, likes, comments, date)
  └── analysis.md          (Claude's full analysis + opinions)
```

### After Extraction, Claude Analyzes:

Claude reads ALL of the above (transcript, frames, context) and writes a full analysis covering:

1. **Hook** — First 3 seconds. Did it grab attention? How? What technique was used?
2. **Content** — What's the video actually about? What's the core message?
3. **Editing Style** — Pacing, cuts, text overlays, B-roll, transitions. What's the style?
4. **Audio** — Music, voiceover, sound effects. What's the energy?
5. **Engagement Signals** — Based on visible likes/comments/shares, how did this perform?
6. **What's Working** — Specific things that make this video effective (or not).
7. **What Could Be Better** — Honest critique. What would make this hit harder?
8. **Steal-Worthy Elements** — Tactics worth borrowing for your own content.
9. **Overall Rating** — 1-10 with reasoning.

**IMPORTANT:** Claude must give REAL opinions, not generic praise. If the hook is weak, say it's weak. If the editing is lazy, say it's lazy. The whole point is honest analysis.

---

## SCRAPE Mode — How It Works

```
@handle
  │
  ▼
LOAD PROFILE (Playwright + Chrome profile)
  │  Screenshot + bio + stats + name
  ▼
SCROLL GRID (collect ALL post URLs)
  │  Scroll until no new posts load
  ▼
DRILL INTO EVERY POST (open each one, read full caption)
  │  ~3 sec/post with polite delays to avoid blocks
  │  Extract: caption, timestamp, type (photo/reel/carousel), alt text
  ▼
OUTPUT: /tmp/ig-intel/{handle}/
  ├── profile.json       (bio, stats, name)
  ├── posts.json         (every post with full caption)
  ├── post_urls.json     (all URLs)
  ├── grid.json          (thumbnail alt text)
  ├── screenshots/       (profile + grid)
  └── summary.json       (metadata)
```

**Optional:** Add `--transcribe` to also download reels and transcribe audio. This adds ~1-2 min per reel.

---

## Running the Scripts

### Watch a video:
```bash
python3 ~/.claude/skills/ig-intel/watcher.py "https://www.instagram.com/reel/ABC123/"
```

### Scrape a profile:
```bash
python3 ~/.claude/skills/ig-intel/scraper.py daniellesmith09
python3 ~/.claude/skills/ig-intel/scraper.py daniellesmith09 --transcribe  # + reel transcription
```

Claude runs these automatically when you trigger the skill — you don't need to run them manually.

---

## Prerequisites

### 1. Playwright (required)
```bash
pip3 install playwright
playwright install chromium
```

### 2. Chrome Profile Logged Into Instagram (required)
```bash
npx playwright open --user-data-dir ~/Library/Caches/ms-playwright/mcp-chrome-profile https://instagram.com
```
Log in manually. Close the browser. You only do this once.

### 3. yt-dlp (required for WATCH mode)
```bash
brew install yt-dlp
```

### 4. ffmpeg (required for WATCH mode frame extraction)
```bash
brew install ffmpeg
```

### 5. groq-transcribe (optional but recommended — 23x faster than whisper)
Get a free API key from https://console.groq.com and set it:
```bash
echo 'export GROQ_API_KEY="your-key-here"' >> ~/.zshenv
source ~/.zshenv
```
If groq-transcribe isn't available, the watcher falls back to whisper (slower but works offline).

---

## Troubleshooting

| Problem | Fix |
|---------|-----|
| "Login required" | Open Chrome profile, log in manually (prerequisite step 2) |
| Empty captions | Instagram changed selectors — update selectors in scraper.py |
| Timeout | Increase timeout. Instagram is slow sometimes. |
| 0 posts found | Account is private and you don't follow them |
| yt-dlp fails | Update: `brew upgrade yt-dlp`. Instagram changes their video URLs often. |
| No audio in transcript | Video might be music-only or silent. Check if transcript.txt is empty. |
| ffmpeg not found | Install: `brew install ffmpeg` |

## Speed Estimates

### WATCH Mode
| Step | Time |
|------|------|
| Open + screenshot | ~5 sec |
| Download video | ~10-30 sec |
| Extract frames | ~5 sec |
| Transcribe | ~10-30 sec |
| Claude analysis | ~15 sec |
| **Total** | **~45 sec - 2 min** |

### SCRAPE Mode
| Posts | Time |
|-------|------|
| 50 | ~4 min |
| 100 | ~7 min |
| 200 | ~14 min |
| + transcribe | +1-2 min per reel |
