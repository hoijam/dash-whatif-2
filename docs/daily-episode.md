# Daily Dash Short – runbook (standing approval from Samuel, 2026-12-25)

Samuel approved: develop, edit and upload ONE Short every day without asking. Goal: 100,000 views
by ~2027-01-24. No bought/fake views, no spam, stay free (Cloudflare free quota, Kokoro, GitHub Actions).

1. **Data (yt-audit, yt-retention, yt-comment, yt-viral)** – Windsor `get_data` (connector `youtube`):
   per-video `views, engaged_views, average_view_percentage, likes, shares` since 2026-12-01; retention
   (`elapsed_video_time_ratio, audience_watch_ratio`, filter `video eq <id>`) for the newest Short;
   comments (`comment_video_id, comment_text`). Lean topics/hooks toward what performs.
2. **Topic (yt-plan)** – next category in the rotation space → scale/body → Earth/physics → tech (see
   TOPICS.md); must not overlap any earlier episode. Prefer the categories with the best data.
3. **Script (yt-script, yt-shorts, yt-edit)** – clone github.com/Jakeschincariol/youtube-agent-skill;
   score ≥5 hooks with `yt-script/hookscore.py` (aim ≥ 65). Rules: "Dash" in the FIRST sentence;
   2nd sentence escalates (no backstory – retention cliff at 5–10 s); 95–110 words (~38 s); one fact
   per sentence, every number sourced; "Now the twist." beat; ends with a question (loop);
   "don't try this" for anything dangerous. Every visual starts with "One single Dash";
   bright light on Dash; for badge scenes "small Dash in the lower third, space above his head".
4. **Package & SEO (yt-package, yt-seo; yt-chapters n/a for Shorts)** – ≥8 titles through
   `yt-package/title.py`, pick 100/100; `hook_text` ≤3 words, different from the title; description
   first two lines contain the 3 search queries; ≤15 tags incl. "Dash vs Physics"; hashtags start
   with #DashVsPhysics.
5. **Render** – commit `episodes/NNN-slug/episode.json` on branch claude/project-thread-4utfxz,
   dispatch `produce.yml` (action=render). If a run stays "queued" >10 min, dispatch again.
6. **Check** – fetch `previews` branch, contact sheet every 2 s: Dash orange + white helmet in every
   scene, exactly one Dash, face not under a badge, no ghost doubles/holes, 1080×1920, < 60 s.
   Fix with `"regen": true` on the bad segments and re-render (max 2 rounds).
7. **Upload** – make sure the release asset `ep-NNN-slug` `updated_at` matches the last good run
   (stale runs can overwrite it). Windsor `youtube_upload_video`: account 154727, public,
   category 28, made_for_kids false, description from `pipeline.upload.description()`.
   Windsor allows 1 upload per day (reset 09:00 Berlin).
8. **Wrap up** – set status published + youtube_id, TOPICS.md, commit, copy the mp4 to
   /mnt/project-files/dash-pipeline/, update project memory, post the youtube.com/shorts/<id> link.
