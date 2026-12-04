"""Narration via ElevenLabs with character-level timestamps."""
import base64
import json
from pathlib import Path

import requests

from . import config


def full_text(episode: dict) -> tuple[str, list[tuple[int, int]]]:
    """Join segment texts; return the text and each segment's (start, end) char span."""
    parts, spans, pos = [], [], 0
    for seg in episode["segments"]:
        t = seg["text"].strip()
        spans.append((pos, pos + len(t)))
        parts.append(t)
        pos += len(t) + 1  # joining space
    return " ".join(parts), spans


def synthesize(episode: dict, out_dir: Path) -> dict:
    """Write narration.mp3 + alignment.json into out_dir and return the alignment."""
    if not config.ELEVENLABS_API_KEY:
        raise SystemExit("ELEVENLABS_API_KEY is not set")
    text, _ = full_text(episode)
    voice = episode.get("voice_id") or config.VOICE_ID
    r = requests.post(
        f"https://api.elevenlabs.io/v1/text-to-speech/{voice}/with-timestamps",
        params={"output_format": "mp3_44100_128"},
        headers={"xi-api-key": config.ELEVENLABS_API_KEY, "Content-Type": "application/json"},
        json={
            "text": text,
            "model_id": config.TTS_MODEL,
            "voice_settings": {"stability": 0.45, "similarity_boost": 0.8, "style": 0.35, "speed": 1.08},
        },
        timeout=300,
    )
    r.raise_for_status()
    data = r.json()
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "narration.mp3").write_bytes(base64.b64decode(data["audio_base64"]))
    align = data.get("alignment") or data.get("normalized_alignment")
    align["text"] = text
    (out_dir / "alignment.json").write_text(json.dumps(align))
    return align
