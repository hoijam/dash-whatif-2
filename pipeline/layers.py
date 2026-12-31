"""Split a segment still into a background plate and a Dash cut-out (RGBA).

Plate: FLUX.2 klein edit "remove the character" (free Cloudflare quota), fallback OpenCV inpaint.
Cut-out: rembg BiRefNet-lite (MIT, CPU) refined by the difference between still and plate."""
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

_session = None


def _rembg_alpha(img: Image.Image) -> np.ndarray:
    global _session
    from rembg import new_session, remove
    if _session is None:
        _session = new_session("birefnet-general-lite")
    return np.asarray(remove(img, session=_session, only_mask=True), dtype=np.float32) / 255.0


def split(still: Path, plate: Path | None, out_dash: Path, out_plate: Path):
    img = Image.open(still).convert("RGB")
    rgb = np.asarray(img)
    a = _rembg_alpha(img)
    if plate and plate.exists():
        bg_img = Image.open(plate).convert("RGB").resize(img.size, Image.LANCZOS)
        # Guard: sometimes the "remove the character" edit leaves Dash in the plate (often moved or
        # rescaled), which shows up as a ghost double behind the cut-out. If the plate still has a
        # big foreground figure, throw it away and use inpainting instead.
        left = float((_rembg_alpha(bg_img) > 0.5).sum())
        if left > 0.35 * max(1.0, float((a > 0.5).sum())):
            print(f"plate {plate.name} still contains the character; using inpainting")
            plate = None
    if plate and plate.exists():
        bg = np.asarray(bg_img)
        diff = cv2.GaussianBlur(np.abs(rgb.astype(np.int16) - bg.astype(np.int16)).max(axis=2).astype(np.uint8), (9, 9), 0)
        d = (diff > 28).astype(np.uint8)
        d = cv2.morphologyEx(d, cv2.MORPH_CLOSE, np.ones((41, 41), np.uint8))
        cnts, _ = cv2.findContours(d, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        d = np.zeros_like(d)
        cv2.drawContours(d, cnts, -1, 1, thickness=cv2.FILLED)  # fill holes (dark suit vs dark space)
        d = cv2.dilate(d, np.ones((15, 15), np.uint8))
        a = a * cv2.GaussianBlur(d.astype(np.float32), (21, 21), 0)
    a = np.clip((a - 0.45) / 0.35, 0, 1)  # harden: drop semi-transparent glow/smoke
    # keep the biggest blob (Dash), drop stray glow
    m = (a > 0.5).astype(np.uint8)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(m)
    if n > 1:
        big = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
        keep = cv2.dilate((lab == big).astype(np.uint8), np.ones((9, 9), np.uint8))
        a = a * keep
    if not (plate and plate.exists()):
        hole = cv2.dilate((a > 0.1).astype(np.uint8) * 255, np.ones((25, 25), np.uint8))
        bg = cv2.inpaint(rgb, hole, 9, cv2.INPAINT_TELEA)
    Image.fromarray(np.dstack([rgb, (a * 255).astype(np.uint8)]), "RGBA").save(out_dash)
    Image.fromarray(bg).save(out_plate)
