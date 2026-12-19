# Dash vs. Physics – Shorts pipeline

English YouTube Shorts for the channel **Dash vs. Physics** (@DashVsPhysics): Dash the crash test dummy tries extreme what-if scenarios, with real numbers and sources.

## How an episode is made
1. `episodes/<id>/episode.json` – script, visuals per segment, title, sources, poll (written and fact-checked by Claude).
2. `python -m pipeline.produce <id>` – narration (free Kokoro-82M by default, ElevenLabs optional via DASH_TTS=elevenlabs) → fal.ai images (Nano Banana, consistent Dash reference) and 1–2 Kling clips → ffmpeg edit with karaoke captions and number badges → `episodes/<id>/out/<id>.mp4`.
3. Samuel approves the preview.
4. GitHub Action "Produce episode" with `action=upload` uploads it (private, public, or scheduled via `publish_at`), sets the AI disclosure flag and posts the sources/vote comment.

Offline test without API keys: `python -m pipeline.produce <id> --dry-run`.

## Secrets (GitHub → Settings → Secrets and variables → Actions)
`CF_ACCOUNT_ID`, `CF_API_TOKEN` (Cloudflare Workers AI, free images), `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN`.
Optional paid upgrades: `FAL_KEY` (+ variables `DASH_IMAGES=fal`, `DASH_VIDEO=kling`), `ELEVENLABS_API_KEY` (+ `DASH_TTS=elevenlabs`).

Voice: free Kokoro-82M (Apache-2.0), repo variable `DASH_KOKORO_VOICE` picks the voice (default `am_michael`).

## Rules
- Original visuals only, licensed music only (assets/music), no real people, no gore, no advice on health/money/law.
- Every fact needs a source in `sources`.
- Nothing goes public without Samuel's OK during the first two weeks.
