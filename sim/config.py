"""SIM v2 configuration — everything lives under one library directory."""
import os
from pathlib import Path

# Library root: DB, thumbnails, trash. Override with SIM_HOME env var.
HOME = Path(os.environ.get("SIM_HOME", Path.home() / ".sim2"))
DB_PATH = HOME / "library.db"
THUMB_DIR = HOME / "thumbs"
TRASH_DIR = HOME / "trash"
MODELS_DIR = HOME / "models"
# Transformers pipelines do not all accept cache_dir in v5.x. Set the Hugging
# Face home before any model library is imported so every optional model uses
# this installation's own data\models folder by default.
os.environ.setdefault("HF_HOME", str(MODELS_DIR))

HOME.mkdir(parents=True, exist_ok=True)
THUMB_DIR.mkdir(parents=True, exist_ok=True)
TRASH_DIR.mkdir(parents=True, exist_ok=True)
MODELS_DIR.mkdir(parents=True, exist_ok=True)

# Media extensions we index. FFmpeg supplies video frames without a separate
# system installation; browser playback still depends on each file's codec.
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif", ".tif", ".tiff", ".avif"}
VIDEO_EXTS = {".mp4", ".webm", ".mov", ".m4v", ".mkv", ".avi"}
AUDIO_EXTS = {".wav", ".mp3", ".flac", ".opus"}
NON_IMAGE_EXTS = VIDEO_EXTS | AUDIO_EXTS
MEDIA_EXTS = IMAGE_EXTS | NON_IMAGE_EXTS

def is_video(path: str) -> bool:
    return os.path.splitext(path)[1].lower() in VIDEO_EXTS

def is_audio(path: str) -> bool:
    return os.path.splitext(path)[1].lower() in AUDIO_EXTS

THUMB_SIZE = 256          # px, longest edge for cached thumbs

# Caption models: native Qwen3-VL and SmolVLM support in Transformers.
# Weights download on first real caption use, not during app installation.
CAPTION_MODEL_DEFAULT = "huihui-ai/Huihui-Qwen3-VL-2B-Instruct-abliterated"  # quality default
CAPTION_MODEL_FAST = CAPTION_MODEL_DEFAULT
CAPTION_MODEL_QUALITY = "huihui-ai/Huihui-Qwen3-VL-4B-Instruct-abliterated"  # finer general detail
CAPTION_MODEL_DENSE = "internlm/CapRL-Qwen3VL-2B"     # dense captions, faster
CAPTION_MODEL_DETAILED = "internlm/CapRL-Qwen3VL-4B"  # dense captions, best
CAPTION_MODEL_ULTRAFAST = "HuggingFaceTB/SmolVLM2-256M-Video-Instruct"  # bulk tagging
CAPTION_MODEL_LIGHT = "HuggingFaceTB/SmolVLM2-500M-Video-Instruct"      # lightweight captions
CAPTION_MODEL_SMOL_IDS = frozenset({CAPTION_MODEL_ULTRAFAST, CAPTION_MODEL_LIGHT})
CAPTION_MODEL_IDS = frozenset({
    CAPTION_MODEL_DEFAULT, CAPTION_MODEL_QUALITY,
    CAPTION_MODEL_DENSE, CAPTION_MODEL_DETAILED,
    CAPTION_MODEL_ULTRAFAST, CAPTION_MODEL_LIGHT,
})
_LEGACY_CAPTION_MODELS = {
    "microsoft/Florence-2-large": CAPTION_MODEL_DEFAULT,
    "microsoft/Florence-2-base": CAPTION_MODEL_DEFAULT,
    "Qwen/Qwen2.5-VL-3B-Instruct": CAPTION_MODEL_QUALITY,
}

def normalize_caption_model(model_id: str | None) -> str:
    """Map retired/unknown selections to a supported native caption model."""
    if not model_id:
        return CAPTION_MODEL_DEFAULT
    if model_id in _LEGACY_CAPTION_MODELS:
        return _LEGACY_CAPTION_MODELS[model_id]
    return model_id if model_id in CAPTION_MODEL_IDS else CAPTION_MODEL_DEFAULT

# NSFW/SFW classifier: tiny uncensored ViT, binary (nsfw|normal) + score,
# runs on CPU too. Used for automatic content rating.
NSFW_MODEL = "Falconsai/nsfw_image_detection"

SCAN_BATCH_COMMIT = 500
