"""Produce one episode: narration -> visuals -> render -> (optional) upload.

Usage:
  python -m pipeline.produce EPISODE_ID                 # generate assets and render
  python -m pipeline.produce EPISODE_ID --dry-run       # no API calls: placeholder images + silent audio
  python -m pipeline.produce EPISODE_ID --upload-only --privacy private
"""
import argparse
import json
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

import os

from . import config, render, tts, visuals


def load(ep_id: str) -> tuple[dict, Path]:
    folder = config.EPISODES / ep_id
    return json.loads((folder / "episode.json").read_text()), folder


def fake_tts(episode: dict, build: Path):
    """Silent audio with evenly timed fake alignment (~2.6 words/s) for offline tests."""
    text, _ = tts.full_text(episode)
    chars, starts, ends, t = [], [], [], 0.0
    for ch in text:
        d = 0.0 if ch == " " else 0.062
        chars.append(ch); starts.append(t); ends.append(t + d); t += d if ch != " " else 0.05
    build.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-t", f"{t:.2f}",
                    "-c:a", "libmp3lame", str(build / "narration.mp3")], check=True, capture_output=True)
    (build / "alignment.json").write_text(json.dumps(
        {"characters": chars, "character_start_times_seconds": starts, "character_end_times_seconds": ends, "text": text}))


def fake_image(i: int, prompt: str, dest: Path):
    img = Image.new("RGB", (1080, 1920), (11, 30, 63))
    d = ImageDraw.Draw(img)
    d.ellipse((290, 500, 790, 1000), fill=(255, 122, 26))
    font = ImageFont.truetype(str(config.FONT_FILE), 44)
    words, line, y = prompt.split(), "", 1150
    for w in words:
        if len(line) + len(w) > 34:
            d.text((80, y), line, fill="white", font=font); y += 60; line = ""
        line += w + " "
    d.text((80, y), line, fill="white", font=font)
    d.text((80, 200), f"SEGMENT {i+1}", fill=(255, 122, 26), font=font)
    img.save(dest)


def produce(ep_id: str, dry_run: bool = False) -> Path:
    episode, folder = load(ep_id)
    build = folder / "build"
    build.mkdir(parents=True, exist_ok=True)
    al = build / "alignment.json"
    if al.exists() and json.loads(al.read_text()).get("text") != tts.full_text(episode)[0]:
        al.unlink()  # script text changed -> record the narration again
    if not (build / "alignment.json").exists():
        if dry_run and os.environ.get("DASH_TTS") != "kokoro":
            fake_tts(episode, build)
        elif os.environ.get("DASH_TTS", "kokoro") == "elevenlabs":
            tts.synthesize(episode, build)
        else:
            from . import tts_free
            tts_free.synthesize(episode, build)
    for i, seg in enumerate(episode["segments"]):
        png = build / f"seg{i:02d}.png"
        if seg.get("regen") and not dry_run:
            for x in ("", "_bg", "_dash", "_plate"):
                (build / f"seg{i:02d}{x}.png").unlink(missing_ok=True)
        if not png.exists():
            if dry_run:
                fake_image(i, seg["visual"], png)
            else:
                gen = visuals.image
                if config.IMAGE_PROVIDER == "cloudflare":
                    from . import visuals_free
                    gen = visuals_free.image
                gen(seg["visual"], png, with_dash=seg.get("dash", True))
            print(f"image {i+1}/{len(episode['segments'])} done")
        if config.ANIMATION == "layers" and seg.get("dash", True) and not dry_run:
            bg, dash, plate = (build / f"seg{i:02d}{x}.png" for x in ("_bg", "_dash", "_plate"))
            if seg.get("regen") or not (dash.exists() and plate.exists()):
                if config.IMAGE_PROVIDER == "cloudflare" and not bg.exists():
                    try:
                        from . import visuals_free
                        visuals_free.plate(png, bg)
                    except Exception as e:  # inpainting fallback inside layers.split
                        print(f"plate {i+1} failed ({e}); using inpainting")
                from . import layers
                layers.split(png, bg if bg.exists() else None, dash, plate)
                print(f"layers {i+1} done")
        if seg.get("motion") == "clip" and config.VIDEO_CLIPS == "kling" and not dry_run and not (build / f"seg{i:02d}.mp4").exists():
            visuals.clip(png, seg.get("clip_prompt", seg["visual"]), build / f"seg{i:02d}.mp4")
            print(f"clip {i+1} done")
    out = folder / "out" / f"{ep_id}.mp4"
    render.render(episode, build, out)
    print(f"rendered {out}")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("episode")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--upload-only", action="store_true")
    ap.add_argument("--upload", action="store_true", help="render, then upload")
    ap.add_argument("--privacy", default="private", choices=["private", "unlisted", "public"])
    ap.add_argument("--publish-at", default=None)
    a = ap.parse_args()
    episode, folder = load(a.episode)
    out = folder / "out" / f"{a.episode}.mp4"
    if not a.upload_only:
        out = produce(a.episode, a.dry_run)
    if a.upload or a.upload_only:
        from .upload import upload
        vid = upload(episode, out, a.privacy, a.publish_at)
        print(f"uploaded https://youtube.com/shorts/{vid}")
        (folder / "youtube_id.txt").write_text(vid)


if __name__ == "__main__":
    main()
