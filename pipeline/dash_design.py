"""Generate Dash character candidates (free, Cloudflare). Samuel picks one -> assets/character/dash_reference.png"""
from pathlib import Path

from . import config, visuals_free

POSES = [
    "full body character sheet of Dash standing front view, arms relaxed, friendly smile, plain light grey studio background",
    "full body character sheet of Dash, three-quarter view, giving a thumbs up, plain light grey studio background",
    "full body character sheet of Dash in a white space suit with helmet visor open, plain light grey studio background",
    "full body character sheet of Dash looking surprised with hands on his helmet, plain light grey studio background",
]

if __name__ == "__main__":
    out = config.ASSETS / "character" / "candidates"
    out.mkdir(parents=True, exist_ok=True)
    for i, p in enumerate(POSES, 1):
        visuals_free.image(p, out / f"dash-{i}.png", with_dash=True)
        print(f"candidate {i} done")
