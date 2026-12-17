"""Free images through Cloudflare Workers AI (10,000 free Neurons per day, ~50+ images/day)."""
import base64
import time
from pathlib import Path

import requests

from . import config


def _url(model: str) -> str:
    if not (config.CF_ACCOUNT_ID and config.CF_API_TOKEN):
        raise SystemExit("CF_ACCOUNT_ID / CF_API_TOKEN are not set")
    return f"https://api.cloudflare.com/client/v4/accounts/{config.CF_ACCOUNT_ID}/ai/run/{model}"


def _save(resp: requests.Response, dest: Path):
    if resp.headers.get("content-type", "").startswith("image/"):
        dest.write_bytes(resp.content)
        return
    data = resp.json()
    img = (data.get("result") or {}).get("image") or data.get("image")
    if not img:
        raise RuntimeError(f"no image in response: {str(data)[:300]}")
    dest.write_bytes(base64.b64decode(img.split(",")[-1]))


def _post(model: str, **kw) -> requests.Response:
    for attempt in range(4):
        r = requests.post(_url(model), headers={"Authorization": f"Bearer {config.CF_API_TOKEN}"}, timeout=180, **kw)
        if r.status_code in (429, 500, 502, 503, 504):
            time.sleep(10 * (attempt + 1))
            continue
        if not r.ok:
            raise RuntimeError(f"Cloudflare {model} {r.status_code}: {r.text[:400]}")
        return r
    raise RuntimeError(f"Cloudflare {model}: still failing after retries")


def image(prompt: str, dest: Path, with_dash: bool = True):
    full = prompt
    if with_dash:
        full = f"{prompt}. The main character is {config.DASH_DESCRIPTION}"
    full = f"{full}. {config.STYLE}"
    ref = config.CHARACTER_REF
    form = {"prompt": (None, full[:2000]), "width": (None, str(config.IMG_W)), "height": (None, str(config.IMG_H))}
    if with_dash and ref.exists():
        form["prompt"] = (None, (full + ". Keep the character exactly as in the reference image.")[:2000])
        form["input_image_0"] = (ref.name, ref.read_bytes(), "image/png")
    try:
        r = _post(config.CF_EDIT_MODEL, files=form)
    except RuntimeError as e:
        print(f"klein failed ({e}); falling back to FLUX.1 schnell without reference")
        r = _post(config.CF_TEXT_MODEL, json={"prompt": full[:2000], "steps": 8})
    _save(r, dest)


def plate(still: Path, dest: Path):
    """Same scene without Dash (FLUX.2 klein edit), used as the background layer for animation."""
    form = {
        "prompt": (None, "Remove the orange crash test dummy character completely from this image. "
                         "Show only the empty background scene behind him, same composition, same camera, "
                         "same lighting and colors. No character, no person, no text."),
        "width": (None, str(config.IMG_W)), "height": (None, str(config.IMG_H)),
        "input_image_0": (still.name, still.read_bytes(), "image/png"),
    }
    _save(_post(config.CF_EDIT_MODEL, files=form), dest)
