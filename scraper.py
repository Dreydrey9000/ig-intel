#!/usr/bin/env python3
"""
IG Profile Scraper — Full Instagram profile intelligence using Playwright.
No API keys. Uses your logged-in Chrome profile. One mode: EVERYTHING.

Usage:
    python3 scraper.py daniellesmith09                # Full scrape (every caption)
    python3 scraper.py daniellesmith09 --transcribe   # + download & transcribe reels

Output: /tmp/ig-intel/{handle}/
"""

import asyncio
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime

CHROME_PROFILE = os.path.expanduser("~/Library/Caches/ms-playwright/mcp-chrome-profile")
OUTPUT_DIR = "/tmp/ig-intel"

# Multiple selectors per element — when Instagram changes their DOM, fallbacks catch it
CAPTION_SELECTORS = [
    'article div > ul > div span[dir="auto"]',
    'article span[dir="auto"]',
    'div[class*="Caption"] span',
    'h1 ~ div span[dir="auto"]',
]


def find_yt_dlp() -> str:
    """Find yt-dlp binary — check common locations."""
    for path in ["/opt/homebrew/bin/yt-dlp", "/usr/local/bin/yt-dlp"]:
        if os.path.exists(path):
            return path
    found = shutil.which("yt-dlp")
    if found:
        return found
    return "yt-dlp"


async def scrape_profile(handle: str, transcribe_reels: bool = False):
    from playwright.async_api import async_playwright

    handle = handle.lstrip("@").split("/")[-1].split("?")[0]
    out_dir = f"{OUTPUT_DIR}/{handle}"
    os.makedirs(f"{out_dir}/screenshots", exist_ok=True)

    print(f"\n{'='*50}")
    print(f"  IG Profile Scraper — @{handle}")
    print(f"  Full scrape{' + reel transcription' if transcribe_reels else ''}")
    print(f"{'='*50}\n")

    async with async_playwright() as p:
        browser = await p.chromium.launch_persistent_context(
            user_data_dir=CHROME_PROFILE,
            headless=True,
            args=["--disable-blink-features=AutomationControlled"],
            user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        )
        page = await browser.new_page()

        # ── LOAD PROFILE ──
        print("[1/3] Loading profile...")
        url = f"https://www.instagram.com/{handle}/"
        await page.goto(url, wait_until="domcontentloaded", timeout=30000)
        await page.wait_for_timeout(4000)
        await page.screenshot(path=f"{out_dir}/screenshots/profile.png")

        profile = await page.evaluate('''() => {
            const getName = () => {
                const h2 = document.querySelector('header h2');
                return h2 ? h2.textContent.trim() : '';
            };
            const getBio = () => {
                const spans = document.querySelectorAll('header section span');
                for (const s of spans) {
                    if (s.textContent.length > 3 && !s.closest('a') && !s.textContent.match(/^\\d/)) {
                        return s.textContent.trim();
                    }
                }
                return '';
            };
            const getStats = () => {
                const items = document.querySelectorAll('header section ul li');
                const stats = {};
                items.forEach(li => {
                    const text = li.textContent.trim().toLowerCase();
                    if (text.includes('post')) stats.posts = li.querySelector('span span, span')?.textContent?.trim() || '';
                    if (text.includes('follower') && !text.includes('following')) stats.followers = li.querySelector('span span, a span span')?.textContent?.trim() || '';
                    if (text.includes('following')) stats.following = li.querySelector('span span, a span span')?.textContent?.trim() || '';
                });
                return stats;
            };
            return {
                username: getName(),
                bio: getBio(),
                stats: getStats(),
                scraped_at: new Date().toISOString()
            };
        }''')

        print(f"  @{profile.get('username', handle)}")
        stats = profile.get('stats', {})
        print(f"  Posts: {stats.get('posts', '?')} | Followers: {stats.get('followers', '?')} | Following: {stats.get('following', '?')}")
        print(f"  Bio: {profile.get('bio', '(none)')[:80]}")

        # ── SCROLL GRID — COLLECT ALL POST URLS ──
        print("\n[2/3] Scrolling grid...")
        post_urls = []
        last_count = 0

        for i in range(50):  # safety limit
            new_urls = await page.evaluate('''() => {
                const links = document.querySelectorAll('a[href*="/p/"], a[href*="/reel/"]');
                return [...new Set(Array.from(links).map(a => a.href))];
            }''')
            post_urls = list(dict.fromkeys(post_urls + new_urls))

            if len(post_urls) == last_count:
                # One more try
                await page.evaluate('window.scrollBy(0, 3000)')
                await page.wait_for_timeout(3000)
                retry = await page.evaluate('''() => {
                    const links = document.querySelectorAll('a[href*="/p/"], a[href*="/reel/"]');
                    return [...new Set(Array.from(links).map(a => a.href))];
                }''')
                post_urls = list(dict.fromkeys(post_urls + retry))
                if len(post_urls) == last_count:
                    break

            last_count = len(post_urls)
            await page.evaluate('window.scrollBy(0, 2000)')
            await page.wait_for_timeout(2000)

        # Grab alt text from grid thumbnails
        grid_data = await page.evaluate('''() => {
            const posts = document.querySelectorAll('a[href*="/p/"], a[href*="/reel/"]');
            return Array.from(posts).map(a => ({
                href: a.href,
                alt: a.querySelector('img') ? a.querySelector('img').alt : '',
                is_reel: a.href.includes('/reel/')
            }));
        }''')

        await page.screenshot(path=f"{out_dir}/screenshots/grid_end.png")
        print(f"  Found {len(post_urls)} posts")

        # ── DRILL INTO EVERY POST ──
        print(f"\n[3/3] Reading every caption ({len(post_urls)} posts)...")
        posts = []
        for i, post_url in enumerate(post_urls):
            try:
                await page.goto(post_url, wait_until="domcontentloaded", timeout=20000)
                await page.wait_for_timeout(2500)

                post_data = await page.evaluate('''() => {
                    // Try multiple selectors for caption
                    const selectors = [
                        'article div > ul > div span[dir="auto"]',
                        'article span[dir="auto"]',
                        'div[class*="Caption"] span',
                        'h1 ~ div span[dir="auto"]',
                    ];
                    let caption = '';
                    for (const sel of selectors) {
                        const el = document.querySelector(sel);
                        if (el && el.textContent.length > 5) {
                            caption = el.textContent.trim();
                            break;
                        }
                    }

                    const timeEl = document.querySelector('time[datetime]');
                    const timestamp = timeEl ? timeEl.getAttribute('datetime') : '';
                    const timeText = timeEl ? timeEl.textContent.trim() : '';

                    const img = document.querySelector('article img[alt]:not([alt=""])');
                    const alt = img ? img.alt : '';

                    const isVideo = !!document.querySelector('video');

                    return { caption, timestamp, time_text: timeText, alt, is_video: isVideo };
                }''')

                post_data['url'] = post_url
                post_data['index'] = i + 1
                post_data['is_reel'] = '/reel/' in post_url
                posts.append(post_data)

                if (i + 1) % 10 == 0 or (i + 1) == len(post_urls):
                    print(f"  {i + 1}/{len(post_urls)} done")

                # Polite delay — extra pause every 5 posts to stay safe
                await page.wait_for_timeout(1500 + (1000 if (i + 1) % 5 == 0 else 0))

            except Exception as e:
                posts.append({'url': post_url, 'index': i + 1, 'error': str(e)})

        await browser.close()

    # ── SAVE ──
    print("\nSaving...")
    for fname, data in [
        ("profile.json", profile),
        ("grid.json", grid_data),
        ("post_urls.json", post_urls),
        ("posts.json", posts),
    ]:
        with open(f"{out_dir}/{fname}", "w") as f:
            json.dump(data, f, indent=2)

    # ── OPTIONAL: TRANSCRIBE REELS ──
    reel_urls = [p['url'] for p in posts if p.get('is_reel') or p.get('is_video')]
    if transcribe_reels and reel_urls:
        yt_dlp = find_yt_dlp()
        print(f"\nDownloading + transcribing {len(reel_urls)} reels...")
        os.makedirs(f"{out_dir}/reels", exist_ok=True)
        for j, reel_url in enumerate(reel_urls):
            try:
                subprocess.run(
                    [yt_dlp, "-f", "bestvideo[height<=720]+bestaudio/best",
                     "--cookies-from-browser", "chrome",
                     "-o", f"{out_dir}/reels/%(id)s.%(ext)s", reel_url],
                    capture_output=True, text=True, timeout=60
                )
                for fname in os.listdir(f"{out_dir}/reels"):
                    fpath = f"{out_dir}/reels/{fname}"
                    txt_path = fpath.rsplit('.', 1)[0] + '.txt'
                    if not os.path.exists(txt_path) and not fname.endswith('.txt'):
                        groq = shutil.which("groq-transcribe")
                        if groq:
                            subprocess.run([groq, fpath],
                                           capture_output=True, text=True, timeout=120)
                if (j + 1) % 5 == 0:
                    print(f"  {j + 1}/{len(reel_urls)} reels done")
            except Exception as e:
                print(f"  Reel {j + 1} failed: {e}")

    # ── SUMMARY ──
    summary = {
        'handle': handle,
        'profile': profile,
        'total_posts': len(post_urls),
        'captions_scraped': len([p for p in posts if p.get('caption')]),
        'reels_detected': len(reel_urls),
        'output_dir': out_dir,
        'scraped_at': datetime.now().isoformat()
    }
    with open(f"{out_dir}/summary.json", "w") as f:
        json.dump(summary, f, indent=2)

    print(f"\n{'='*50}")
    print(f"  Done! @{handle}")
    print(f"  Posts: {len(post_urls)} | Captions: {summary['captions_scraped']} | Reels: {len(reel_urls)}")
    print(f"  Output: {out_dir}/")
    print(f"{'='*50}\n")
    return summary


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python3 scraper.py <handle> [--transcribe]")
        sys.exit(1)

    handle = sys.argv[1]
    transcribe = "--transcribe" in sys.argv
    asyncio.run(scrape_profile(handle, transcribe_reels=transcribe))
