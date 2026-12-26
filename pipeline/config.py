"""Shared settings for the Dash vs. Physics pipeline. Secrets come from environment variables."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EPISODES = ROOT / "episodes"
ASSETS = ROOT / "assets"
FONT_FILE = ASSETS / "fonts" / "Inter-ExtraBold.otf"
FONT_NAME = "Inter ExtraBold"
CHARACTER_REF = ASSETS / "character" / "dash_reference.png"

WIDTH, HEIGHT, FPS = 1080, 1920, 30

# ElevenLabs
ELEVENLABS_API_KEY = os.environ.get("ELEVENLABS_API_KEY", "").strip()
# Default narrator: warm US male narrator from the ElevenLabs premade library ("Brian").
# Override per episode with "voice_id" or globally with DASH_VOICE_ID.
VOICE_ID = os.environ.get("DASH_VOICE_ID", "nPczCjzI2devNBz1zQrb")
TTS_MODEL = os.environ.get("DASH_TTS_MODEL", "eleven_multilingual_v2")

# Image provider: "cloudflare" (free daily quota, default) or "fal" (paid).
IMAGE_PROVIDER = os.environ.get("DASH_IMAGES", "cloudflare")
# "layers" = Dash cut out and animated over a clean background plate (free, CPU); "kenburns" = old zoom/pan on stills
ANIMATION = os.environ.get("DASH_ANIMATION", "layers")
# Motion strength for camera, parallax and Dash (Samuel wants more motion, 2026-12-18). 1.0 = old look.
MOTION = float(os.environ.get("DASH_MOTION", "1.8"))
VIDEO_CLIPS = os.environ.get("DASH_VIDEO", "none")  # "kling" (paid via fal) or "none" (code animation)
CF_ACCOUNT_ID = os.environ.get("CF_ACCOUNT_ID", "").strip()
CF_API_TOKEN = os.environ.get("CF_API_TOKEN", "").strip()
# FLUX.2 [klein] 4B is Apache-2.0 (commercial use OK) and accepts reference images -> consistent Dash.
CF_EDIT_MODEL = os.environ.get("DASH_CF_EDIT_MODEL", "@cf/black-forest-labs/flux-2-klein-4b")
# FLUX.1 [schnell] is Apache-2.0 too; text-only fallback.
CF_TEXT_MODEL = os.environ.get("DASH_CF_TEXT_MODEL", "@cf/black-forest-labs/flux-1-schnell")
IMG_W, IMG_H = 768, 1344  # ~9:16, upscaled to 1080x1920 in the edit

# fal.ai (optional paid images + Kling clips). Model ids are configurable because fal versions them.
FAL_KEY = os.environ.get("FAL_KEY", "").strip()
FAL_IMAGE_MODEL = os.environ.get("DASH_IMAGE_MODEL", "fal-ai/nano-banana")
FAL_IMAGE_EDIT_MODEL = os.environ.get("DASH_IMAGE_EDIT_MODEL", "fal-ai/nano-banana/edit")
FAL_VIDEO_MODEL = os.environ.get("DASH_VIDEO_MODEL", "fal-ai/kling-video/v2.6/pro/image-to-video")

# House style appended to every image prompt so the channel keeps one look.
STYLE = (
    "stylized 3D animated film look, soft global illumination, bold readable shapes, "
    "orange, deep navy blue and white color palette, cinematic vertical 9:16 composition, "
    "no text, no letters, no watermark, no brand logos, unbranded generic vehicles and products, not photorealistic, no gore"
)
DASH_DESCRIPTION = (
    "Dash, a friendly orange crash test dummy with a round head, black-and-yellow crash test "
    "target markings on the temples, a scratched white helmet and expressive cartoon eyes, "
    "bright orange glossy plastic skin (never brown, never green), navy blue sleeveless bodysuit with round orange "
    "knee joints, always wearing his white helmet and never any other clothes, normal cartoon eyes, "
    "brightly lit by a warm key light so he stands out clearly from the background"
)

# YouTube
CHANNEL_NAME = os.environ.get("DASH_CHANNEL_NAME", "Dash vs. Physics")
CHANNEL_TAG = os.environ.get("DASH_CHANNEL_TAG", "#DashVsPhysics")
YT_CLIENT_ID = os.environ.get("YT_CLIENT_ID", "").strip()
YT_CLIENT_SECRET = os.environ.get("YT_CLIENT_SECRET", "").strip()
YT_REFRESH_TOKEN = os.environ.get("YT_REFRESH_TOKEN", "").strip()
YT_CATEGORY = "28"  # Science & Technology
AI_NOTE = "Made with AI assistance: visuals and narration are AI-generated, facts are researched and sourced above."
