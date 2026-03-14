#!/usr/bin/env python3
"""
IG Video Watcher — Download, screenshot, transcribe, and analyze Instagram videos.
No API keys for core functionality. Uses your logged-in Chrome profile.

Usage:
    python3 watcher.py "https://www.instagram.com/reel/ABC123/"
    python3 watcher.py "https://www.instagram.com/p/XYZ789/"

Output: /tmp/ig-intel/videos/{video_id}/
"""

import asyncio
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime


CHROME_PROFILE = os.path.expanduser("~/Library/Caches/ms-playwright/mcp-chrome-profile")
OUTPUT_DIR = "/tmp/ig-intel/videos"


def extract_video_id(url: str) -> str:
    """Pull the shortcode from an Instagram URL."""
    match = re.search(r'/(reel|p|tv)/([A-Za-z0-9_-]+)', url)
    return match.group(2) if match else url.split('/')[-2] or "unknown"


def find_yt_dlp() -> str:
    """Find yt-dlp binary — check common locations."""
    for path in ["/opt/homebrew/bin/yt-dlp", "/usr/local/bin/yt-dlp"]:
        if os.path.exists(path):
            return path
    found = shutil.which("yt-dlp")
    if found:
        return found
    return "yt-dlp"  # hope it's in PATH


def find_ffmpeg() -> str:
    """Find ffmpeg binary."""
    for path in ["/opt/homebrew/bin/ffmpeg", "/usr/local/bin/ffmpeg"]:
        if os.path.exists(path):
            return path
    found = shutil.which("ffmpeg")
    if found:
        return found
    return "ffmpeg"


def find_groq_transcribe() -> str | None:
    """Find groq-transcribe if available."""
    found = shutil.which("groq-transcribe")
    if found:
        return found
    # Check common alias location
    alias_path = os.path.expanduser("~/.claude/skills/_youtube-execution/groq_transcribe.py")
    if os.path.exists(alias_path):
        return f"python3 {alias_path}"
    return None


def transcribe_audio(video_path: str, out_dir: str) -> str:
    """Transcribe video audio. Tries groq-transcribe first, falls back to whisper."""
    transcript_path = f"{out_dir}/transcript.txt"

    # Try groq-transcribe first (23x faster)
    groq = find_groq_transcribe()
    if groq and os.environ.get("GROQ_API_KEY"):
        print("  Transcribing with groq-transcribe...")
        try:
            if groq.startswith("python3 "):
                result = subprocess.run(
                    groq.split() + [video_path],
                    capture_output=True, text=True, timeout=120
                )
            else:
                result = subprocess.run(
                    [groq, video_path],
                    capture_output=True, text=True, timeout=120
                )
            if result.returncode == 0 and result.stdout.strip():
                with open(transcript_path, "w") as f:
                    f.write(result.stdout.strip())
                return result.stdout.strip()
        except Exception as e:
            print(f"  groq-transcribe failed ({e}), trying whisper...")

    # Fallback: whisper via mlx-whisper or openai-whisper
    for whisper_cmd in ["mlx_whisper", "whisper"]:
        if shutil.which(whisper_cmd):
            print(f"  Transcribing with {whisper_cmd}...")
            try:
                result = subprocess.run(
                    [whisper_cmd, video_path, "--model", "base", "--output_format", "txt",
                     "--output_dir", out_dir],
                    capture_output=True, text=True, timeout=300
                )
                # Whisper writes to {filename}.txt
                base = os.path.splitext(os.path.basename(video_path))[0]
                whisper_out = f"{out_dir}/{base}.txt"
                if os.path.exists(whisper_out):
                    with open(whisper_out) as f:
                        text = f.read().strip()
                    # Rename to standard name
                    os.rename(whisper_out, transcript_path)
                    return text
            except Exception as e:
                print(f"  {whisper_cmd} failed: {e}")

    print("  No transcription tool available. Install groq-transcribe or whisper.")
    with open(transcript_path, "w") as f:
        f.write("[No transcription available — install groq-transcribe or whisper]")
    return ""


def extract_frames(video_path: str, out_dir: str) -> list[str]:
    """Extract one frame every 3 seconds from the video."""
    frames_dir = f"{out_dir}/frames"
    os.makedirs(frames_dir, exist_ok=True)

    ffmpeg = find_ffmpeg()

    # Get video duration first
    probe = subprocess.run(
        [ffmpeg.replace("ffmpeg", "ffprobe"), "-v", "error", "-show_entries",
         "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", video_path],
        capture_output=True, text=True, timeout=30
    )
    duration = float(probe.stdout.strip()) if probe.stdout.strip() else 30

    # Extract frames every 3 seconds
    print(f"  Extracting frames (1 every 3s from {duration:.0f}s video)...")
    subprocess.run(
        [ffmpeg, "-i", video_path, "-vf", "fps=1/3", "-q:v", "2",
         f"{frames_dir}/frame_%03d.jpg"],
        capture_output=True, text=True, timeout=60
    )

    # Rename frames to include timestamp
    frames = sorted(f for f in os.listdir(frames_dir) if f.endswith('.jpg'))
    renamed = []
    for i, fname in enumerate(frames):
        seconds = i * 3
        new_name = f"frame_{seconds:03d}s.jpg"
        os.rename(f"{frames_dir}/{fname}", f"{frames_dir}/{new_name}")
        renamed.append(new_name)

    print(f"  Extracted {len(renamed)} frames")
    return renamed


async def watch_video(url: str):
    from playwright.async_api import async_playwright

    video_id = extract_video_id(url)
    out_dir = f"{OUTPUT_DIR}/{video_id}"
    os.makedirs(f"{out_dir}/frames", exist_ok=True)

    print(f"\n{'='*50}")
    print(f"  IG Video Watcher — {video_id}")
    print(f"  URL: {url}")
    print(f"{'='*50}\n")

    # ── STEP 1: Open in Playwright, screenshot, extract context ──
    print("[1/4] Opening video page...")
    context_data = {}

    async with async_playwright() as p:
        browser = await p.chromium.launch_persistent_context(
            user_data_dir=CHROME_PROFILE,
            headless=True,
            args=["--disable-blink-features=AutomationControlled"],
            user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        )
        page = await browser.new_page()
        await page.goto(url, wait_until="domcontentloaded", timeout=30000)
        await page.wait_for_timeout(4000)

        # Screenshot the page
        await page.screenshot(path=f"{out_dir}/page_screenshot.png")
        print("  Page screenshot saved")

        # Extract context from the page
        context_data = await page.evaluate('''() => {
            // Caption — try multiple selectors
            const captionSelectors = [
                'article div > ul > div span[dir="auto"]',
                'article span[dir="auto"]',
                'div[class*="Caption"] span',
                'h1 ~ div span[dir="auto"]',
            ];
            let caption = '';
            for (const sel of captionSelectors) {
                const el = document.querySelector(sel);
                if (el && el.textContent.length > 5) {
                    caption = el.textContent.trim();
                    break;
                }
            }

            // Username
            const usernameEl = document.querySelector('article header a[href*="/"]') ||
                              document.querySelector('a[class*="Profile"]');
            const username = usernameEl ? usernameEl.textContent.trim() : '';

            // Timestamp
            const timeEl = document.querySelector('time[datetime]');
            const timestamp = timeEl ? timeEl.getAttribute('datetime') : '';
            const timeText = timeEl ? timeEl.textContent.trim() : '';

            // Likes — Instagram hides exact counts, but try
            const likeEl = document.querySelector('section span[class*="like"]') ||
                          document.querySelector('a[href*="liked_by"] span');
            const likes = likeEl ? likeEl.textContent.trim() : '';

            // Comments count
            const commentEls = document.querySelectorAll('ul > li[role="menuitem"], ul > div > li');
            const commentCount = Math.max(0, commentEls.length - 1);  // subtract the caption

            // Is it a reel or regular post?
            const isReel = window.location.href.includes('/reel/');
            const hasVideo = !!document.querySelector('video');

            return {
                caption,
                username,
                timestamp,
                time_text: timeText,
                likes,
                comment_count: commentCount,
                is_reel: isReel,
                has_video: hasVideo,
                url: window.location.href
            };
        }''')

        await browser.close()

    print(f"  Username: @{context_data.get('username', '?')}")
    print(f"  Caption: {(context_data.get('caption', '') or '(none)')[:80]}...")
    print(f"  Posted: {context_data.get('time_text', '?')}")

    # Save context
    context_data['video_id'] = video_id
    context_data['watched_at'] = datetime.now().isoformat()
    with open(f"{out_dir}/context.json", "w") as f:
        json.dump(context_data, f, indent=2)

    # ── STEP 2: Download the video ──
    print("\n[2/4] Downloading video...")
    yt_dlp = find_yt_dlp()
    video_path = f"{out_dir}/video.mp4"

    dl_result = subprocess.run(
        [yt_dlp,
         "-f", "bestvideo[height<=720]+bestaudio/best[height<=720]/best",
         "--cookies-from-browser", "chrome",
         "--merge-output-format", "mp4",
         "-o", video_path,
         url],
        capture_output=True, text=True, timeout=120
    )

    if dl_result.returncode != 0:
        print(f"  yt-dlp failed: {dl_result.stderr[:200]}")
        # Try without format filter
        dl_result = subprocess.run(
            [yt_dlp, "--cookies-from-browser", "chrome",
             "--merge-output-format", "mp4",
             "-o", video_path, url],
            capture_output=True, text=True, timeout=120
        )

    if not os.path.exists(video_path):
        # yt-dlp sometimes adds extra extensions
        for f in os.listdir(out_dir):
            if f.startswith("video") and f.endswith((".mp4", ".webm", ".mkv")):
                actual_path = f"{out_dir}/{f}"
                if actual_path != video_path:
                    os.rename(actual_path, video_path)
                break

    if os.path.exists(video_path):
        size_mb = os.path.getsize(video_path) / (1024 * 1024)
        print(f"  Downloaded: {size_mb:.1f} MB")
    else:
        print("  Download failed — video analysis will be limited to page screenshot only")

    # ── STEP 3: Extract frames ──
    if os.path.exists(video_path):
        print("\n[3/4] Extracting key frames...")
        frames = extract_frames(video_path, out_dir)
    else:
        print("\n[3/4] Skipping frame extraction (no video file)")
        frames = []

    # ── STEP 4: Transcribe audio ──
    if os.path.exists(video_path):
        print("\n[4/4] Transcribing audio...")
        transcript = transcribe_audio(video_path, out_dir)
    else:
        print("\n[4/4] Skipping transcription (no video file)")
        transcript = ""

    # ── SUMMARY ──
    summary = {
        'video_id': video_id,
        'url': url,
        'username': context_data.get('username', ''),
        'caption': context_data.get('caption', ''),
        'transcript': transcript[:500] if transcript else '',
        'frames_extracted': len(frames),
        'video_downloaded': os.path.exists(video_path),
        'video_size_mb': round(os.path.getsize(video_path) / (1024 * 1024), 1) if os.path.exists(video_path) else 0,
        'output_dir': out_dir,
        'watched_at': datetime.now().isoformat()
    }

    with open(f"{out_dir}/summary.json", "w") as f:
        json.dump(summary, f, indent=2)

    print(f"\n{'='*50}")
    print(f"  Done! Video: {video_id}")
    print(f"  Frames: {len(frames)} | Transcript: {'yes' if transcript else 'no'}")
    print(f"  Output: {out_dir}/")
    print(f"{'='*50}")
    print(f"\n  Claude will now analyze the video and give you the full breakdown.\n")

    return summary


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python3 watcher.py <instagram-url>")
        print("Example: python3 watcher.py https://www.instagram.com/reel/ABC123/")
        sys.exit(1)

    url = sys.argv[1]
    asyncio.run(watch_video(url))
