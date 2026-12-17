"""Assemble narration, visuals and captions into a 1080x1920 Short with ffmpeg."""
import json
import re
import subprocess
from pathlib import Path

from . import config
from .tts import full_text

W, H, FPS = config.WIDTH, config.HEIGHT, config.FPS


def sh(cmd: list[str]):
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)


def audio_duration(path: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(path)],
        capture_output=True, text=True, check=True)
    return float(out.stdout.strip())


def words_from_alignment(align: dict) -> list[dict]:
    chars, starts, ends = align["characters"], align["character_start_times_seconds"], align["character_end_times_seconds"]
    words, cur = [], None
    for i, ch in enumerate(chars):
        if ch.isspace():
            if cur:
                words.append(cur)
                cur = None
            continue
        if cur is None:
            cur = {"text": ch, "start": starts[i], "end": ends[i], "i": i}
        else:
            cur["text"] += ch
            cur["end"] = ends[i]
    if cur:
        words.append(cur)
    return words


def caption_chunks(words: list[dict], max_words: int = 3) -> list[list[dict]]:
    chunks, cur = [], []
    for w in words:
        cur.append(w)
        if len(cur) >= max_words or re.search(r"[.,!?;:…]$", w["text"]):
            chunks.append(cur)
            cur = []
    if cur:
        chunks.append(cur)
    return chunks


def ts(t: float) -> str:
    t = max(t, 0)
    h, rem = divmod(t, 3600)
    m, s = divmod(rem, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


def ass_escape(s: str) -> str:
    return s.replace("\\", "").replace("{", "(").replace("}", ")")


def build_ass(episode: dict, words: list[dict], seg_times: list[tuple[float, float]], dest: Path):
    # Colours are &HAABBGGRR. Orange = #FF7A1A, navy = #0B1E3F.
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Caption,{config.FONT_NAME},92,&H001A7AFF,&H00FFFFFF,&H00000000,&H80000000,0,0,0,0,100,100,0,0,1,7,3,2,80,80,640,1
Style: Badge,{config.FONT_NAME},96,&H00FFFFFF,&H00FFFFFF,&H001A7AFF,&H001A7AFF,0,0,0,0,100,100,0,0,3,22,0,8,80,80,130,1
Style: Hook,{config.FONT_NAME},78,&H00FFFFFF,&H00FFFFFF,&H003F1E0B,&H003F1E0B,0,0,0,0,100,100,0,0,3,20,0,8,70,70,130,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = []
    # Karaoke captions: each word turns orange as it is spoken.
    for chunk in caption_chunks(words):
        start, end = chunk[0]["start"], chunk[-1]["end"] + 0.08
        parts = []
        for w in chunk:
            dur_cs = max(1, int(round((w["end"] - w["start"]) * 100)))
            parts.append(f"{{\\kf{dur_cs}}}{ass_escape(w['text'].upper())}")
        lines.append(f"Dialogue: 1,{ts(start)},{ts(end)},Caption,,0,0,0,,{{\\fad(40,0)}}" + " ".join(parts))
    # Number badges per segment ("Rechnung im Bild").
    for seg, (s, e) in zip(episode["segments"], seg_times):
        if seg.get("overlay"):
            lines.append(f"Dialogue: 2,{ts(s + 0.15)},{ts(e)},Badge,,0,0,0,,{{\\fad(150,100)}}{ass_escape(seg['overlay'])}")
    # Hook text for the first seconds (works without sound).
    if episode.get("hook_text"):
        e0 = min(seg_times[0][1], 3.0)
        lines.append(f"Dialogue: 3,{ts(0)},{ts(e0)},Hook,,0,0,0,,{ass_escape(episode['hook_text'])}")
    dest.write_text(header + "\n".join(lines) + "\n", encoding="utf-8")


def segment_video(src: Path, motion: str, dur: float, dest: Path):
    n = max(1, int(round(dur * FPS)))
    if src.suffix.lower() in (".mp4", ".mov", ".webm"):
        vf = (f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},"
              f"tpad=stop_mode=clone:stop_duration={dur:.2f},format=yuv420p")
        sh(["ffmpeg", "-y", "-i", str(src), "-vf", vf, "-frames:v", str(n), "-an",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", str(dest)])
        return
    zoom = {
        "zoom_in": f"1+0.14*on/{n}",
        "zoom_out": f"1.14-0.14*on/{n}",
    }.get(motion, "1.14")
    if motion == "pan_left":
        x = f"(iw-iw/zoom)*(1-on/{n})"
    elif motion == "pan_right":
        x = f"(iw-iw/zoom)*on/{n}"
    else:
        x = "iw/2-(iw/zoom/2)"
    vf = (f"scale={W*2}:{H*2}:force_original_aspect_ratio=increase,crop={W*2}:{H*2},"
          f"zoompan=z='{zoom}':x='{x}':y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps={FPS},format=yuv420p")
    sh(["ffmpeg", "-y", "-loop", "1", "-i", str(src), "-vf", vf, "-frames:v", str(n),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", str(dest)])


def render(episode: dict, build: Path, out: Path):
    align = json.loads((build / "alignment.json").read_text())
    narration = build / "narration.mp3"
    total = audio_duration(narration) + 0.5
    _, spans = full_text(episode)
    starts = align["character_start_times_seconds"]
    seg_starts = [0.0] + [starts[min(s, len(starts) - 1)] for s, _ in spans[1:]]
    seg_times = [(seg_starts[i], seg_starts[i + 1] if i + 1 < len(seg_starts) else total) for i in range(len(seg_starts))]

    parts = []
    env = None
    for i, (seg, (s, e)) in enumerate(zip(episode["segments"], seg_times)):
        dash, plate = build / f"seg{i:02d}_dash.png", build / f"seg{i:02d}_plate.png"
        use_layers = config.ANIMATION == "layers" and not (build / f"seg{i:02d}.mp4").exists()
        if use_layers and not (dash.exists() and plate.exists()):
            dash, plate = None, build / f"seg{i:02d}.png"  # no Dash in this shot: animate the scene itself
        if use_layers and plate.exists():
            from . import animate
            if env is None:
                env = animate.voice_envelope(narration, total)
            part = build / f"part{i:02d}.mp4"
            animate.segment(dash, plate, seg, e - s, part, env=env, env_offset=int(round(s * FPS)), seed=i * 17 + 3,
                            punch_at=0.15 if seg.get("overlay") else None)
            parts.append(part)
            print(f"animated segment {i+1}/{len(episode['segments'])}")
            continue
        src = build / (f"seg{i:02d}.mp4" if (build / f"seg{i:02d}.mp4").exists() else f"seg{i:02d}.png")
        part = build / f"part{i:02d}.mp4"
        motion = seg.get("motion", "zoom_in")
        if motion == "clip" and src.suffix == ".png":
            motion = "zoom_in"  # no AI clip available: animate the still instead
        segment_video(src, motion, e - s, part)
        parts.append(part)
    (build / "concat.txt").write_text("".join(f"file '{p.name}'\n" for p in parts))
    sh(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(build / "concat.txt"), "-c", "copy", str(build / "video.mp4")])

    words = words_from_alignment(align)
    build_ass(episode, words, seg_times, build / "captions.ass")

    music = sorted(config.ASSETS.glob("music/*.mp3"))
    cmd = ["ffmpeg", "-y", "-i", str(build / "video.mp4"), "-i", str(narration)]
    if music:
        cmd += ["-stream_loop", "-1", "-i", str(music[hash(episode["id"]) % len(music)])]
        amix = "[2:a]volume=0.10[m];[1:a]apad[n];[n][m]amix=inputs=2:duration=first:normalize=0[a]"
    else:
        amix = "[1:a]apad[a]"
    vf = f"[0:v]ass={build / 'captions.ass'}:fontsdir={config.FONT_FILE.parent}[v]"
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd += ["-filter_complex", f"{vf};{amix}", "-map", "[v]", "-map", "[a]", "-t", f"{total:.2f}",
            "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out)]
    sh(cmd)
    return out
