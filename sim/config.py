"""SIM v2 configuration — everything lives under one library directory."""
import os
from pathlib import Path

# Library root: DB, thumbnails, trash. Override with SIM_HOME env var.
HOME = Path(os.environ.get("SIM_HOME", Path.home() / ".sim2"))
DB_PATH = HOME / "library.db"
THUMB_DIR = HOME / "thumbs"
TRASH_DIR = HOME / "trash"
MODELS_DIR = HOME / "models"

HOME.mkdir(parents=True, exist_ok=True)
THUMB_DIR.mkdir(parents=True, exist_ok=True)
TRASH_DIR.mkdir(parents=True, exist_ok=True)
MODELS_DIR.mkdir(parents=True, exist_ok=True)

# Image extensions we index
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif", ".tif", ".tiff", ".avif"}
VIDEO_EXTS: set[str] = set()  # reserved for future

THUMB_SIZE = 256          # px, longest edge for cached thumbs

# Caption models
# Florence-2: Fast (~4.8 img/s), good quality for bulk captioning
# Note: Qwen2.5-VL and newer models need transformers 4.49+
# Current transformers 4.44.2 supports Florence-2 well
CAPTION_MODEL_DEFAULT = "microsoft/Florence-2-large"   # fast, good for bulk
CAPTION_MODEL_FAST = "microsoft/Florence-2-base"       # very fast, basic
CAPTION_MODEL_DETAILED = "Qwen/Qwen2.5-VL-3B-Instruct" # higher quality, slower

# NSFW/SFW classifier: tiny uncensored ViT, binary (nsfw|normal) + score,
# runs on CPU too. Used for automatic content rating.
NSFW_MODEL = "Falconsai/nsfw_image_detection"

SCAN_BATCH_COMMIT = 500
