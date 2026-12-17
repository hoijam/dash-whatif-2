"""Monocular depth (Depth Anything V2 Small, Apache-2.0, ONNX on CPU) for 2.5D parallax backgrounds."""
from pathlib import Path

import cv2
import numpy as np

from . import config

MODEL = config.ROOT / ".models" / "depth_anything_v2_vits_dynamic.onnx"
URL = "https://github.com/fabio-sim/Depth-Anything-ONNX/releases/download/v2.0.0/depth_anything_v2_vits_dynamic.onnx"
_sess = None


def _session():
    global _sess
    if _sess is None:
        if not MODEL.exists():
            import requests
            MODEL.parent.mkdir(parents=True, exist_ok=True)
            MODEL.write_bytes(requests.get(URL, timeout=300).content)
        import onnxruntime as ort
        _sess = ort.InferenceSession(str(MODEL), providers=["CPUExecutionProvider"])
    return _sess


def depth(rgb: np.ndarray) -> np.ndarray:
    """rgb float 0..1 HxWx3 -> depth 0 (far) .. 1 (near), same size, smoothed."""
    h, w = rgb.shape[:2]
    x = cv2.resize(rgb, (518, 924), interpolation=cv2.INTER_AREA)  # multiples of 14, ~9:16
    x = (x - np.array([0.485, 0.456, 0.406])) / np.array([0.229, 0.224, 0.225])
    x = x.transpose(2, 0, 1)[None].astype(np.float32)
    d = _session().run(None, {"image": x})[0][0]
    d = (d - np.percentile(d, 2)) / (np.percentile(d, 98) - np.percentile(d, 2) + 1e-6)
    d = cv2.resize(np.clip(d, 0, 1).astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC)
    return cv2.GaussianBlur(d, (0, 0), 6)  # soft edges -> no tearing


def cached(plate_png: Path, rgb: np.ndarray) -> np.ndarray:
    f = plate_png.with_name(plate_png.stem + "_depth.npy")
    if f.exists():
        return np.load(f)
    d = depth(rgb)
    np.save(f, d.astype(np.float16))
    return d
