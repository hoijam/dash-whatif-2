"""Prototype helper: for each segment still, ask FLUX.2 klein (free Cloudflare quota) for a clean
background plate without Dash, so Dash can be animated as a separate layer."""
import sys
from pathlib import Path

from pipeline import config, visuals_free

build = Path(sys.argv[1])
for png in sorted(build.glob("seg??.png")):
    dest = png.with_name(png.stem + "_bg.png")
    if dest.exists():
        continue
    form = {
        "prompt": (None, "Remove the orange crash test dummy character completely from this image. "
                         "Show only the empty background scene behind him, same composition, same camera, "
                         "same lighting and colors. No character, no person, no text."),
        "width": (None, str(config.IMG_W)), "height": (None, str(config.IMG_H)),
        "input_image_0": (png.name, png.read_bytes(), "image/png"),
    }
    try:
        visuals_free._save(visuals_free._post(config.CF_EDIT_MODEL, files=form), dest)
        print("plate", dest.name)
    except Exception as e:  # keep going; renderer falls back to inpainting
        print("plate failed", png.name, e)
