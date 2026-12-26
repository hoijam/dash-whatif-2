"""Layered code animation: Dash as a separate cut-out over a background plate.

Everything is free and CPU only (numpy + OpenCV + ffmpeg), so it runs in GitHub Actions.

Per segment in episode.json (all optional, sensible defaults):
  "dash_action": float | tumble | stretch | drift_away | bounce | fall | shake | none
  "camera":      push_in | pull_out | pan_left | pan_right | orbit
  "fx":          list of swirl, stars, infall, speed_lines, dust, shake, glow
"""
import math
import subprocess
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from . import config

W, H, FPS = config.WIDTH, config.HEIGHT, config.FPS
# Motion strength (Samuel 2026-12-18: "mehr Bewegung"). 1.0 = the old, calmer look.
M = config.MOTION


# ---------- helpers ----------
def smooth(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def elastic_in(t, dur=0.45):
    """0 -> 1 with a small overshoot (pop-in)."""
    if t >= dur:
        return 1.0
    x = t / dur
    return 1 - math.exp(-6 * x) * math.cos(9 * x)


def noise1(t, seed):
    # cheap smooth noise: sum of sines with odd frequencies
    return (math.sin(t * 7.3 + seed) * 0.5 + math.sin(t * 13.1 + seed * 2.1) * 0.3 + math.sin(t * 23.7 + seed * 3.7) * 0.2)


def affine(cx, cy, scale_x, scale_y, rot_deg, tx, ty):
    """Matrix: move pivot (cx,cy) to origin, scale, rotate, move to (cx+tx, cy+ty)."""
    a = math.radians(rot_deg)
    c, s = math.cos(a), math.sin(a)
    m = np.array([[c * scale_x, -s * scale_y, 0], [s * scale_x, c * scale_y, 0]], dtype=np.float64)
    m[:, 2] = np.array([cx + tx, cy + ty]) - m[:, :2] @ np.array([cx, cy])
    return m


def compose(a, b):
    """a after b (2x3 affine matrices)."""
    A = np.vstack([a, [0, 0, 1]])
    B = np.vstack([b, [0, 0, 1]])
    return (A @ B)[:2]


def voice_envelope(narration: Path, total: float) -> np.ndarray:
    """Loudness per video frame (0..1) so Dash can bounce with the voice."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(narration), "-ac", "1", "-ar", "8000", "-f", "s16le", "-"],
                         capture_output=True, check=True).stdout
    a = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768
    hop = 8000 // FPS
    n = int(total * FPS) + 2
    env = np.zeros(n, dtype=np.float32)
    for i in range(min(n, len(a) // hop)):
        env[i] = np.sqrt(np.mean(a[i * hop:(i + 1) * hop] ** 2))
    env = env / (np.percentile(env, 95) + 1e-6)
    return np.clip(env, 0, 1.2)


def ring_center(plate: np.ndarray):
    """Centre/radius of the brightest orange structure (e.g. a black hole disk); falls back to frame centre."""
    r, g, b = [plate[..., i].astype(np.int16) for i in range(3)]
    m = (r > 170) & (r - b > 60)
    ys, xs = np.nonzero(m)
    if len(xs) < 500:
        return W / 2, H * 0.45, W * 0.35
    cx, cy = xs.mean(), ys.mean()
    rad = np.median(np.hypot(xs - cx, ys - cy))
    return float(cx), float(cy), float(max(rad, 80))


# ---------- particle systems ----------
class Particles:
    def __init__(self, kind, n, seed, center=None, rad=300):
        self.kind, self.rng = kind, np.random.default_rng(seed)
        self.center, self.rad = center, rad
        rng = self.rng
        if kind == "stars":
            self.p = np.c_[rng.uniform(0, W, n), rng.uniform(0, H, n)]
            self.size = rng.choice([1, 1, 2, 2, 3], n)
            self.phase = rng.uniform(0, 6.28, n)
            self.speed = rng.uniform(1.5, 5, n)
        elif kind == "dust":
            self.p = np.c_[rng.uniform(0, W, n), rng.uniform(0, H, n)]
            self.v = np.c_[rng.uniform(-15, 15, n), rng.uniform(-40, -10, n)]
            self.size = rng.uniform(3, 14, n)
            self.depth = rng.uniform(0.6, 1.8, n)
        elif kind == "infall":
            self.ang = rng.uniform(0, 6.28, n)
            self.r0 = rng.uniform(1.2, 3.2, n) * rad
            self.life = rng.uniform(2.0, 4.5, n)
            self.off = rng.uniform(0, 5, n)
            self.size = rng.uniform(1.5, 4, n)

    def draw(self, canvas, t, cam):
        """canvas: float32 HxWx3 (additive light). cam: 2x3 camera matrix for parallax."""
        if self.kind == "stars":
            a = 0.5 + 0.5 * np.sin(self.phase + t * self.speed)
            for (x, y), s, k in zip(self.p, self.size, a):
                if k > 0.55:
                    c = float(k) * 0.9
                    cv2.circle(canvas, (int(x), int(y)), int(s), (c, c, c * 0.95), -1, cv2.LINE_AA)
        elif self.kind == "dust":
            for (x, y), (vx, vy), s, d in zip(self.p, self.v, self.size, self.depth):
                px = (x + vx * t * d + cam[0, 2] * (d - 1) * 0.8) % W
                py = (y + vy * t * d + cam[1, 2] * (d - 1) * 0.8) % H
                cv2.circle(canvas, (int(px), int(py)), int(s * d * 0.6), (0.35, 0.45, 0.55), -1, cv2.LINE_AA)
        elif self.kind == "infall":
            cx, cy = self.center
            for ang, r0, life, off, s in zip(self.ang, self.r0, self.life, self.off, self.size):
                ph = ((t + off) % life) / life  # 0..1
                r = r0 * (1 - ph) ** 1.6 + self.rad * 0.25
                a = ang + ph * 4.0
                r2 = r0 * (1 - max(ph - 0.04, 0)) ** 1.6 + self.rad * 0.25
                a2 = a - 0.25
                x, y = cx + r * math.cos(a), cy + r * math.sin(a) * 0.55
                x2, y2 = cx + r2 * math.cos(a2), cy + r2 * math.sin(a2) * 0.55
                k = math.sin(ph * math.pi)
                p1 = cam @ np.array([x, y, 1]); p2 = cam @ np.array([x2, y2, 1])
                cv2.line(canvas, (int(p1[0]), int(p1[1])), (int(p2[0]), int(p2[1])),
                         (0.25 * k, 0.6 * k, 1.0 * k), int(s), cv2.LINE_AA)


def speed_lines(canvas, t, seed, strength=1.0):
    rng = np.random.default_rng(seed + int(t * 12))  # new pattern 12x per second
    cx, cy = W / 2, H / 2
    for _ in range(26):
        a = rng.uniform(0, 6.28)
        r1 = rng.uniform(0.55, 0.75) * H
        r2 = r1 + rng.uniform(0.15, 0.4) * H
        k = rng.uniform(0.15, 0.45) * strength
        cv2.line(canvas, (int(cx + r1 * math.cos(a)), int(cy + r1 * math.sin(a))),
                 (int(cx + r2 * math.cos(a)), int(cy + r2 * math.sin(a))), (k, k, k), int(rng.integers(2, 6)), cv2.LINE_AA)


# ---------- Dash colour lock ----------
_ref_stats = None


def _skin_mask(rgb8):
    hsv = cv2.cvtColor(rgb8, cv2.COLOR_RGB2HSV)
    h, sat, val = hsv[..., 0].astype(np.float32), hsv[..., 1].astype(np.float32), hsv[..., 2].astype(np.float32)
    m = np.clip(1 - np.abs(h - 13) / 10, 0, 1) * np.clip((sat - 60) / 60, 0, 1) * np.clip((val - 25) / 40, 0, 1)
    return cv2.GaussianBlur(m, (0, 0), 2)


def lock_dash_colour(sprite):
    """Pull Dash's orange plastic back to the reference colour (dark scenes made him look brown)."""
    global _ref_stats
    if _ref_stats is None:
        ref = np.asarray(Image.open(config.CHARACTER_REF).convert("RGB"))
        lab = cv2.cvtColor(ref, cv2.COLOR_RGB2LAB).astype(np.float32)
        m = _skin_mask(ref) > 0.5
        _ref_stats = lab[m].mean(axis=0)
    rgb8 = (np.clip(sprite[..., :3], 0, 1) * 255).astype(np.uint8)
    m = _skin_mask(rgb8) * (sprite[..., 3] > 0.5)
    if m.sum() < 500:
        return sprite
    lab = cv2.cvtColor(rgb8, cv2.COLOR_RGB2LAB).astype(np.float32)
    cur = (lab * m[..., None]).sum(axis=(0, 1)) / m.sum()
    shift = (_ref_stats - cur) * np.array([0.75, 0.9, 0.9])
    lab = lab + shift * m[..., None]
    # lift the whole figure a little in dark scenes so he reads at feed size
    lift = max(0.0, (_ref_stats[0] - cur[0]) * 0.25)
    lab[..., 0] = lab[..., 0] + lift * (sprite[..., 3] > 0.05)
    out = cv2.cvtColor(np.clip(lab, 0, 255).astype(np.uint8), cv2.COLOR_LAB2RGB).astype(np.float32) / 255
    return np.dstack([out, sprite[..., 3]])


# ---------- main ----------
def load_layers(dash_png: Path | None, plate_png: Path):
    plate = np.asarray(Image.open(plate_png).convert("RGB").resize((W, H), Image.LANCZOS)).astype(np.float32) / 255
    if dash_png is None:  # scene without Dash: animate the background only
        return plate, np.zeros((H, W, 4), np.float32), (0, 0, W - 1, H - 1)
    d = np.asarray(Image.open(dash_png).convert("RGBA").resize((W, H), Image.LANCZOS)).astype(np.float32) / 255
    d = lock_dash_colour(d)
    ys, xs = np.nonzero(d[..., 3] > 0.05)
    box = (xs.min(), ys.min(), xs.max(), ys.max()) if len(xs) else (0, 0, W - 1, H - 1)
    return plate, d, box


def swirl_maps(cx, cy, rad):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    dx, dy = xx - cx, (yy - cy) / 0.9
    r = np.hypot(dx, dy)
    theta = np.arctan2(dy, dx)
    w = np.where(r < rad * 1.15, 1.0, (rad * 1.15 / np.maximum(r, 1)) ** 3).astype(np.float32)
    return r, theta, w


def segment(dash_png: Path | None, plate_png: Path, seg: dict, dur: float, dest: Path, *,
            env: np.ndarray | None = None, env_offset: int = 0, seed: int = 0, punch_at: float | None = None):
    plate, sprite, (x0, y0, x1, y1) = load_layers(dash_png, plate_png)
    action = seg.get("dash_action", "float") if dash_png is not None else "none"
    camera = seg.get("camera", "push_in")
    fx = set(seg.get("fx", ["dust"]))
    n = max(1, int(round(dur * FPS)))
    cx, cy, rad = ring_center(plate)
    pivot = ((x0 + x1) / 2, (y0 + y1) / 2)
    feet = ((x0 + x1) / 2, y1)
    dash_h = y1 - y0

    parts = []
    if "stars" in fx:
        parts.append(Particles("stars", 140, seed))
    if "infall" in fx:
        parts.append(Particles("infall", 90, seed + 1, center=(cx, cy), rad=rad))
    if "dust" in fx:
        parts.append(Particles("dust", 26, seed + 2))
    if "swirl" in fx:
        sr, stheta, sw = swirl_maps(cx, cy, rad)
    rgb_sprite = sprite[..., :3] * sprite[..., 3:4]  # premultiplied
    dmap = None
    if "swirl" not in fx and seg.get("parallax", True):
        try:
            from . import depth
            dmap = depth.cached(plate_png, plate).astype(np.float32)
            gy, gx = np.mgrid[0:H, 0:W].astype(np.float32)
        except Exception as ex:  # no depth model: flat background
            print("depth failed:", ex)

    proc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                             "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
                             "-crf", "18", "-pix_fmt", "yuv420p", str(dest)], stdin=subprocess.PIPE)
    for f in range(n):
        t = f / FPS
        p = t / max(dur, 0.01)
        e = float(env[min(env_offset + f, len(env) - 1)]) if env is not None else 0.0

        # --- camera ---
        z, ox, oy, roll = 1.10, 0.0, 0.0, 0.0
        if camera == "push_in":
            z = 1.08 + 0.10 * M * smooth(p)
        elif camera == "pull_out":
            z = 1.08 + 0.16 * M - 0.16 * M * smooth(p)
        elif camera == "pan_left":
            ox = (60 - 120 * smooth(p)) * M; z = 1.10 + 0.06 * M
        elif camera == "pan_right":
            ox = (-60 + 120 * smooth(p)) * M; z = 1.10 + 0.06 * M
        elif camera == "orbit":
            ox = 50 * M * math.sin(p * 3.1); roll = 2.5 * M * math.sin(p * 3.1); z = 1.10 + 0.06 * M
        if punch_at is not None and t >= punch_at:
            z += 0.06 * math.exp(-(t - punch_at) * 7)  # punch-in when the number badge pops
        sh = (10 if "shake" in fx else 4) * M
        ox += sh * noise1(t * 0.18, seed); oy += sh * noise1(t * 0.18, seed + 9)
        roll += (0.8 if "shake" in fx else 0.3) * noise1(t * 0.12, seed + 4)
        cam = affine(W / 2, H / 2, z, z, roll, ox, oy)
        # depth parallax motion (pixels at depth 1)
        px = py = 0.0
        dz = 0.10 * M * smooth(p)
        if camera == "pan_left":
            px = (-90 + 180 * smooth(p)) * M
        elif camera == "pan_right":
            px = (90 - 180 * smooth(p)) * M
        elif camera == "orbit":
            px = 80 * M * math.sin(p * 3.1 - 1.5); py = 25 * M * math.cos(p * 3.1)
        elif camera == "pull_out":
            dz = 0.12 * M * (1 - smooth(p))
        elif camera == "push_in":
            dz = 0.12 * M * smooth(p); px = 30 * M * math.sin(p * 2)

        # --- background ---
        if "swirl" in fx:
            inv = cv2.invertAffineTransform(cam)
            ang = stheta - sw * (0.55 * t)
            mx = (cx + sr * np.cos(ang)).astype(np.float32)
            my = (cy + sr * np.sin(ang) * 0.9).astype(np.float32)
            base = cv2.remap(plate, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
            frame = cv2.warpAffine(base, cam, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
            del inv
        elif dmap is not None:
            # 2.5D parallax: near things (depth 1) move and grow more than far things (depth 0)
            inv = cv2.invertAffineTransform(cam)
            u = (inv[0, 0] * gx + inv[0, 1] * gy + inv[0, 2]).astype(np.float32)
            v = (inv[1, 0] * gx + inv[1, 1] * gy + inv[1, 2]).astype(np.float32)
            dd = cv2.remap(dmap, u, v, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
            k = 1 + dz * dd
            mx = (W / 2 + (u - W / 2) / k - px * dd).astype(np.float32)
            my = (H / 2 + (v - H / 2) / k - py * dd).astype(np.float32)
            frame = cv2.remap(plate, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        else:
            frame = cv2.warpAffine(plate, cam, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)

        light = np.zeros((H, W, 3), np.float32)
        for ps in parts:
            if ps.kind != "dust":
                ps.draw(light, t, cam)
        if "glow" in fx:
            pulse = 0.12 + 0.08 * math.sin(t * 5)
            cv2.circle(light, tuple(map(int, cam @ np.array([cx, cy, 1]))), int(rad * z * 1.05), (0.3 * pulse, 0.55 * pulse, pulse), 40, cv2.LINE_AA)
        frame = frame + cv2.GaussianBlur(light, (0, 0), 1.2) * 1.0

        # --- Dash ---
        if action != "none":
            pop = elastic_in(t)
            sx = sy = 0.55 + 0.45 * pop
            rot, tx, ty = 0.0, 0.0, 0.0
            pv = pivot
            talk = 0.0  # (voice squash removed: read as trembling)
            if action == "float":
                ty = 18 * M * math.sin(t * 2.2 + seed)
                tx = 10 * M * math.sin(t * 1.3 + seed)
                rot = 4 * M * math.sin(t * 1.7 + seed)
            elif action == "tumble":
                rot = -25 + 55 * t
                tx = -40 + 80 * p + 15 * math.sin(t * 3)
                ty = -30 + 80 * p
            elif action == "stretch":
                k = smooth(min(p * 1.4, 1.0))
                wob = 0.05 * math.sin(t * 9) * k
                sy *= 1 + 1.0 * k + wob
                sx *= 1 / math.sqrt(1 + 1.0 * k) - wob * 0.5
                ty = 10 * math.sin(t * 2)
                rot = 3 * math.sin(t * 1.5)
            elif action == "drift_away":
                k = smooth(p)
                s = 1 - 0.55 * k
                sx *= s; sy *= s
                tx = (cx - pivot[0]) * 0.8 * k
                ty = (cy - pivot[1]) * 0.8 * k + 12 * math.sin(t * 2)
                rot = 25 * k + 3 * math.sin(t * 2)
            elif action == "bounce":
                hop = abs(math.sin(t * 4.2))
                ty = -55 * M * hop
                land = max(0.0, 0.25 - hop) * 4  # 1 at landing
                sy *= 1 - 0.12 * land + 0.06 * hop
                sx *= 1 + 0.10 * land
                pv = feet
            elif action == "fall":
                ty = -200 + 500 * p
                rot = 20 * math.sin(t * 6)
            elif action == "shake":  # nervous sway, slow enough not to look like a glitch
                tx = 14 * M * math.sin(t * 3.2); rot = 3.5 * M * math.sin(t * 2.6 + 1); ty = 6 * M * math.sin(t * 5.0)
            sy *= 1 + talk
            sx *= 1 - talk * 0.5
            fit = 0.78 * H / max(dash_h * sy, 1)  # never let Dash grow out of the frame
            if fit < 1:
                sx *= fit; sy *= fit
            dm = affine(pv[0], pv[1], sx, sy, rot, tx, ty)
            # Dash sits closer to the camera than the background: a bit more parallax
            par = cam.copy(); par[:, 2] += np.array([ox, oy]) * 0.6
            if dmap is not None:  # Dash stands in the front: same parallax as near depth
                dd_dash = 0.9
                zd = 1 + dz * 0.5
                par = compose(par, affine(W / 2, H / 2, zd, zd, 0, px * dd_dash, py * dd_dash))
            full = compose(par, dm)
            layer = cv2.warpAffine(np.dstack([rgb_sprite, sprite[..., 3]]), full, (W, H), flags=cv2.INTER_LINEAR,
                                   borderMode=cv2.BORDER_CONSTANT, borderValue=0)
            a = layer[..., 3:4]
            # soft contact shadow / rim so the cut-out sits in the scene
            shadow = cv2.GaussianBlur(a, (0, 0), 18)[..., None] if a.ndim == 2 else cv2.GaussianBlur(a[..., 0], (0, 0), 18)[..., None]
            frame = frame * (1 - 0.35 * shadow)
            frame = frame * (1 - a) + layer[..., :3]

        # foreground dust (in front of Dash, bigger parallax)
        for ps in parts:
            if ps.kind == "dust":
                fg = np.zeros((H, W, 3), np.float32)
                ps.draw(fg, t, cam)
                frame = frame + cv2.GaussianBlur(fg, (0, 0), 6) * 0.8
        if "speed_lines" in fx:
            sl = np.zeros((H, W, 3), np.float32)
            speed_lines(sl, t, seed)
            frame = frame + sl

        # whip transition in/out (motion blur)
        blur = 0
        if t < 0.2:
            blur = int(60 * (1 - t / 0.2))
        elif dur - t < 0.12:
            blur = int(60 * (1 - (dur - t) / 0.12))
        if blur > 2:
            k = np.zeros((1, blur), np.float32); k[0, :] = 1 / blur
            frame = cv2.filter2D(frame, -1, k)

        # vignette for depth
        if f == 0:
            yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
            vig = 1 - 0.35 * np.clip(((xx - W / 2) / (W * 0.75)) ** 2 + ((yy - H / 2) / (H * 0.75)) ** 2, 0, 1)
            vig = vig[..., None]
        frame = frame * vig
        proc.stdin.write((np.clip(frame, 0, 1) * 255).astype(np.uint8).tobytes())
    proc.stdin.close()
    if proc.wait():
        raise RuntimeError("ffmpeg failed for " + str(dest))
