"""Upload a finished Short to YouTube (resumable upload) and post the sources comment."""
import json
from pathlib import Path

import requests

from . import config


def access_token() -> str:
    for k in ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN"):
        if not getattr(config, k):
            raise SystemExit(f"{k} is not set")
    r = requests.post("https://oauth2.googleapis.com/token", data={
        "client_id": config.YT_CLIENT_ID,
        "client_secret": config.YT_CLIENT_SECRET,
        "refresh_token": config.YT_REFRESH_TOKEN,
        "grant_type": "refresh_token",
    }, timeout=60)
    r.raise_for_status()
    return r.json()["access_token"]


def description(episode: dict) -> str:
    lines = [episode.get("description", "").strip(), ""]
    if episode.get("poll"):
        lines += [episode["poll"], ""]
    if episode.get("sources"):
        lines.append("Sources:")
        lines += [f"- {s['title']}: {s['url']}" for s in episode["sources"]]
        lines.append("")
    lines.append(config.AI_NOTE)
    tags = list(episode.get("hashtags", ["#whatif", "#science", "#dash"]))
    if config.CHANNEL_TAG.lower() not in (t.lower() for t in tags):
        tags.insert(0, config.CHANNEL_TAG)
    tags = " ".join(tags)
    lines += ["", tags]
    return "\n".join(lines)[:4900]


def upload(episode: dict, video: Path, privacy: str = "private", publish_at: str | None = None) -> str:
    token = access_token()
    status = {
        "privacyStatus": "private" if publish_at else privacy,
        "selfDeclaredMadeForKids": False,
        "containsSyntheticMedia": True,
        "embeddable": True,
    }
    if publish_at:
        status["publishAt"] = publish_at  # RFC 3339, e.g. 2026-12-06T18:00:00+01:00
    meta = {
        "snippet": {
            "title": episode["title"][:100],
            "description": description(episode),
            "tags": episode.get("tags", [])[:15],
            "categoryId": config.YT_CATEGORY,
            "defaultLanguage": "en",
            "defaultAudioLanguage": "en",
        },
        "status": status,
    }
    init = requests.post(
        "https://www.googleapis.com/upload/youtube/v3/videos",
        params={"uploadType": "resumable", "part": "snippet,status"},
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=UTF-8",
                 "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(video.stat().st_size)},
        data=json.dumps(meta), timeout=60)
    init.raise_for_status()
    with video.open("rb") as f:
        put = requests.put(init.headers["Location"], data=f,
                           headers={"Authorization": f"Bearer {token}", "Content-Type": "video/mp4"}, timeout=1800)
    put.raise_for_status()
    video_id = put.json()["id"]

    if episode.get("comment"):
        c = requests.post("https://www.googleapis.com/youtube/v3/commentThreads", params={"part": "snippet"},
                          headers={"Authorization": f"Bearer {token}"},
                          json={"snippet": {"videoId": video_id,
                                            "topLevelComment": {"snippet": {"textOriginal": episode["comment"]}}}},
                          timeout=60)
        if not c.ok:
            print(f"Comment not posted ({c.status_code}): {c.text[:300]}")
    return video_id
