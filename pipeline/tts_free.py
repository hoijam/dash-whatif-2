"""Free, local narration with Kokoro-82M (Apache-2.0, commercial use allowed) via kokoro-onnx.

Kokoro gives no word timestamps, so each sentence is synthesized on its own (exact sentence
boundaries) and the characters inside a sentence are timed proportionally. That is accurate
enough for 2-3 word karaoke captions.
"""
import json
import os
import re
import subprocess
from pathlib import Path

import numpy as np

from . import config
from .tts import full_text

MODEL_DIR = Path(os.environ.get("KOKORO_DIR", config.ROOT / ".models"))
VOICE = os.environ.get("DASH_KOKORO_VOICE", "am_michael")
SPEED = float(os.environ.get("DASH_KOKORO_SPEED", "1.08"))
SENT_GAP, SEG_GAP = 0.10, 0.18


def _weight(ch: str) -> float:
    if ch.isspace():
        return 0.6
    if ch in ",;:":
        return 3.0
    if ch in ".!?":
        return 2.0
    return 1.0


def synthesize(episode: dict, out_dir: Path) -> dict:
    from kokoro_onnx import Kokoro

    k = Kokoro(str(MODEL_DIR / "kokoro-v1.0.onnx"), str(MODEL_DIR / "voices-v1.0.bin"))
    voice = episode.get("kokoro_voice", VOICE)
    text, spans = full_text(episode)
    starts = [0.0] * len(text)
    ends = [0.0] * len(text)
    audio, sr, t = [], 24000, 0.0
    for si, (s0, s1) in enumerate(spans):
        seg = text[s0:s1]
        for m in re.finditer(r"[^.!?]+[.!?]*", seg):
            sent = m.group().strip()
            if not sent:
                continue
            a0 = s0 + m.start() + (len(m.group()) - len(m.group().lstrip()))
            samples, sr = k.create(sent, voice=voice, speed=SPEED, lang="en-us")
            dur = len(samples) / sr
            # Kokoro pads a little silence at both ends; spread chars over the voiced middle.
            lead, tail = min(0.08, dur * 0.05), min(0.12, dur * 0.06)
            weights = [_weight(c) for c in sent]
            total_w, acc = sum(weights), 0.0
            span = dur - lead - tail
            for j, c in enumerate(sent):
                cs = t + lead + span * acc / total_w
                acc += weights[j]
                ce = t + lead + span * acc / total_w
                starts[a0 + j], ends[a0 + j] = cs, ce
            audio.append(samples)
            t += dur
            audio.append(np.zeros(int(SENT_GAP * sr), dtype=samples.dtype))
            t += SENT_GAP
        audio.append(np.zeros(int(SEG_GAP * sr), dtype=np.float32))
        t += SEG_GAP
    # Joining spaces get the time of the char before them.
    for i, c in enumerate(text):
        if c == " " and starts[i] == 0.0 and i > 0:
            starts[i] = ends[i] = ends[i - 1]
    out_dir.mkdir(parents=True, exist_ok=True)
    wav = out_dir / "narration.wav"
    import soundfile as sf
    sf.write(wav, np.concatenate(audio).astype(np.float32), sr)
    subprocess.run(["ffmpeg", "-y", "-i", str(wav), "-af", "loudnorm=I=-14:TP=-1.5:LRA=9",
                    "-ar", "44100", "-c:a", "libmp3lame", "-b:a", "192k", str(out_dir / "narration.mp3")],
                   check=True, capture_output=True)
    wav.unlink()
    align = {"characters": list(text), "character_start_times_seconds": starts,
             "character_end_times_seconds": ends, "text": text}
    (out_dir / "alignment.json").write_text(json.dumps(align))
    return align
