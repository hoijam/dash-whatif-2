"""Images and short video clips through fal.ai (queue API)."""
import base64
import time
from pathlib import Path

import requests

from . import config


def _headers():
    if not config.FAL_KEY:
        raise SystemExit("FAL_KEY is not set")
    return {"Authorization": f"Key {config.FAL_KEY}", "Content-Type": "application/json"}


def fal_run(model: str, payload: dict, timeout_s: int = 900) -> dict:
    r = requests.post(f"https://queue.fal.run/{model}", headers=_headers(), json=payload, timeout=60)
    r.raise_for_status()
    job = r.json()
    status_url, response_url = job["status_url"], job["response_url"]
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        s = requests.get(status_url, headers=_headers(), timeout=60).json()
        if s.get("status") == "COMPLETED":
            res = requests.get(response_url, headers=_headers(), timeout=60)
            res.raise_for_status()
            return res.json()
        if s.get("status") in ("FAILED", "ERROR"):
            raise RuntimeError(f"fal job failed: {s}")
        time.sleep(4)
    raise TimeoutError(f"fal job timed out: {model}")


def _download(url: str, dest: Path):
    r = requests.get(url, timeout=300)
    r.raise_for_status()
    dest.write_bytes(r.content)


def _data_uri(path: Path) -> str:
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode()


def image(prompt: str, dest: Path, with_dash: bool = True):
    """One 9:16 image. If a Dash reference exists, edit from it to keep the character consistent."""
    full = prompt
    if with_dash:
        full = f"{prompt}. The main character is {config.DASH_DESCRIPTION}"
    full = f"{full}. {config.STYLE}"
    if with_dash and config.CHARACTER_REF.exists():
        res = fal_run(config.FAL_IMAGE_EDIT_MODEL, {
            "prompt": full + ". Keep the character exactly as in the reference image.",
            "image_urls": [_data_uri(config.CHARACTER_REF)],
            "aspect_ratio": "9:16",
            "num_images": 1,
        })
    else:
        res = fal_run(config.FAL_IMAGE_MODEL, {"prompt": full, "aspect_ratio": "9:16", "num_images": 1})
    _download(res["images"][0]["url"], dest)


def clip(image_path: Path, motion_prompt: str, dest: Path):
    """5-second image-to-video clip (no audio; narration and sound are added in the edit)."""
    res = fal_run(config.FAL_VIDEO_MODEL, {
        "prompt": f"{motion_prompt}. Smooth cinematic camera motion, {config.STYLE}",
        "image_url": _data_uri(image_path),
        "duration": "5",
        "generate_audio": False,
    })
    _download(res["video"]["url"], dest)
