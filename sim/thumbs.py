"""Thumbnail worker: 256px WebP cache. Lazy + resumable."""
import os
from . import db, config

def thumb_path(image_id: int, size: int = config.THUMB_SIZE) -> str:
    return os.path.join(config.THUMB_DIR, f"{size}_{image_id}.webp")

def make_thumb(image_id: int, path: str, size: int = config.THUMB_SIZE) -> bool:
    """Generate (or refresh) one thumbnail. Never raises — marks state on failure."""
    out = thumb_path(image_id, size)
    conn = db.get_db()
    try:
        from PIL import Image
        Image.MAX_IMAGE_PIXELS = 300_000_000
        with Image.open(path) as im:
            im.draft("RGB", (size * 2, size * 2))  # fast decode for JPEGs
            im = im.convert("RGB")
            im.thumbnail((size, size), Image.Resampling.BILINEAR)
            tmp = out + ".tmp"
            im.save(tmp, "WEBP", quality=78, method=3)
            os.replace(tmp, out)
        conn.execute("UPDATE images SET thumb_state=1 WHERE id=?", (image_id,))
        conn.commit()
        return True
    except Exception:
        try:
            conn.execute("UPDATE images SET thumb_state=2 WHERE id=?", (image_id,))
            conn.commit()
        except Exception:
            pass
        return False

def missingthumbs(limit: int = 5000):
    """Return pending image ids for background thumb warm-up."""
    conn = db.get_db()
    return [r[0] for r in conn.execute(
        "SELECT id FROM images WHERE thumb_state=0 AND trashed=0 LIMIT ?", (limit,)).fetchall()]
