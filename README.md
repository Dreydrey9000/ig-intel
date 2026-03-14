# IG Intel — Watch Instagram Videos + Scrape Profiles with Claude Code

A Claude Code skill that lets you watch and analyze Instagram videos, and scrape full Instagram profiles — all from your terminal. No API keys needed for core functionality. Just your Chrome profile logged into Instagram.

## What It Does

**Watch Mode** — Drop any Instagram reel or video post URL. Claude:
- Opens it in a real browser (Playwright)
- Downloads the video
- Extracts key frames (one every 3 seconds)
- Transcribes everything that was said
- Gives you a full breakdown: hook quality, content, editing style, what's working, what's not, and an honest rating

**Scrape Mode** — Drop any Instagram handle. Claude:
- Opens their profile
- Scrolls through every post
- Reads every caption
- Detects reels vs photos vs carousels
- Builds a full intelligence report with stats, themes, and timestamps

## Setup (5 minutes)

### 1. Install Claude Code
If you haven't already:
```bash
npm install -g @anthropic-ai/claude-code
```

### 2. Install Dependencies
```bash
# Playwright (browser automation)
pip3 install playwright
playwright install chromium

# yt-dlp (video downloader)
brew install yt-dlp

# ffmpeg (frame extraction)
brew install ffmpeg
```

### 3. Log Into Instagram
This opens a real Chrome browser. Log into your Instagram account, then close the window:
```bash
npx playwright open --user-data-dir ~/Library/Caches/ms-playwright/mcp-chrome-profile https://instagram.com
```
You only do this once. Your session persists.

### 4. Install the Skill
Copy the `ig-intel` folder to your Claude Code skills directory:
```bash
cp -r ig-intel ~/.claude/skills/ig-intel
```

### 5. (Optional) Set Up Fast Transcription
Get a free API key from [Groq Console](https://console.groq.com), then:
```bash
pip3 install groq
echo 'export GROQ_API_KEY="your-key-here"' >> ~/.zshenv
source ~/.zshenv
```
Without this, transcription falls back to local Whisper (slower but works offline).

## Usage

Open Claude Code and just talk to it:

### Watch a video
```
Watch this: https://www.instagram.com/reel/ABC123/
```
```
What do you think of this video? https://www.instagram.com/p/XYZ789/
```
```
Analyze this reel for me: [URL]
```

### Scrape a profile
```
Scrape @someuser
```
```
Read their profile: https://www.instagram.com/someuser/
```
```
What does @someuser's Instagram look like?
```

## Output

Everything saves to `/tmp/ig-intel/`:

**Videos:** `/tmp/ig-intel/videos/{video_id}/`
- `video.mp4` — the downloaded video
- `transcript.txt` — everything that was said
- `page_screenshot.png` — the Instagram page
- `frames/` — key frames from the video
- `context.json` — caption, username, date, likes
- `analysis.md` — Claude's full written analysis

**Profiles:** `/tmp/ig-intel/{handle}/`
- `profile.json` — bio, stats, name
- `posts.json` — every post with full caption
- `post_urls.json` — all post URLs
- `grid.json` — thumbnail alt text
- `screenshots/` — profile and grid screenshots
- `summary.json` — metadata

## Troubleshooting

| Problem | Fix |
|---------|-----|
| "Login required" | Run step 3 again — log into Instagram in the browser |
| yt-dlp fails | Update it: `brew upgrade yt-dlp` |
| Empty captions | Instagram changed their HTML — open an issue |
| 0 posts found | Account is private and you don't follow them |
| No transcript | Install groq-transcribe or whisper |
| ffmpeg not found | `brew install ffmpeg` |

## How It Works (No Magic)

1. **Playwright** opens Instagram in a real Chromium browser using your saved login session. Instagram thinks it's you browsing normally.
2. **yt-dlp** downloads videos using your Chrome cookies so Instagram authorizes the download.
3. **ffmpeg** extracts one screenshot every 3 seconds from the video so Claude can see what's in it.
4. **groq-transcribe** (or whisper) converts the audio to text so Claude knows what was said.
5. **Claude** reads all of the above — screenshots, transcript, caption, engagement data — and gives you an honest analysis.

No Instagram API. No third-party services. No API keys (except optional Groq for faster transcription). Just your browser session.

## Requirements

- macOS (uses Homebrew)
- Claude Code installed
- Python 3.10+
- Node.js 18+ (for Playwright)

## License

MIT — do whatever you want with it.
