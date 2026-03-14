# Changelog

## [2026-03-14]

### Added
- Initial release — combined IG video watcher + profile scraper in one skill
- **watcher.py**: Downloads Instagram videos, extracts key frames every 3s, transcribes audio, extracts page context (caption, likes, username, date)
- **scraper.py**: Full profile intelligence — scrolls entire grid, drills into every post, reads every caption, detects reels
- SKILL.md with dual-mode triggers (WATCH + SCRAPE) and Claude analysis framework (hook, content, editing, audio, engagement, rating)
- README.md with full setup guide for new Claude Code users (5-minute install)
- Transcription fallback chain: groq-transcribe → mlx-whisper → openai-whisper
- Anti-detection: uses real Chrome profile with saved Instagram login, polite delays between requests
- 4 fallback DOM selectors per element to survive Instagram's weekly class name changes
