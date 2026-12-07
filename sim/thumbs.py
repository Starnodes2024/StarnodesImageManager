"""Thumbnail worker: 256px WebP cache. Lazy + resumable."""
import os
import threading
from . import db, config

def thumb_path(image_id: int, size: int = config.THUMB_SIZE) -> str:
    return os.path.join(config.THUMB_DIR, f"{size}_{image_id}.webp")

def make_thumb(image_id: int, path: str, size: int = config.THUMB_SIZE) -> bool:
    """Generate (or refresh) one thumbnail from an image or a real video frame."""
    out = thumb_path(image_id, size)
    conn = db.get_db()
    tmp = out + f".{threading.get_ident()}.tmp"
    try:
        from PIL import Image
        Image.MAX_IMAGE_PIXELS = 300_000_000
        if config.is_audio(path):
            from . import audio
            im = audio.make_icon(path, size)
        elif config.is_video(path):
            from . import video
            im = video.extract_frame(path)
        else:
            with Image.open(path) as source:
                source.draft("RGB", (size * 2, size * 2))  # fast JPEG decode
                im = source.convert("RGB")
        im.thumbnail((size, size), Image.Resampling.BILINEAR)
        im.save(tmp, "WEBP", quality=78, method=3)
        os.replace(tmp, out)
        conn.execute("UPDATE images SET thumb_state=1 WHERE id=?", (image_id,))
        conn.commit()
        return True
    except Exception as exc:
        db.log(f"thumbnail failed id={image_id} path={path}: {exc}")
        try:
            conn.execute("UPDATE images SET thumb_state=2 WHERE id=?", (image_id,))
            conn.commit()
        except Exception:
            pass
        return False
    finally:
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except OSError:
            pass

def delete_thumb(image_id: int) -> None:
    """Remove every cached size for a library row being deleted."""
    for name in (f"{config.THUMB_SIZE}_{image_id}.webp",):
        try:
            os.remove(os.path.join(config.THUMB_DIR, name))
        except FileNotFoundError:
            pass

def missingthumbs(limit: int = 5000):
    """Return pending image ids for background thumb warm-up."""
    conn = db.get_db()
    return [r[0] for r in conn.execute(
        "SELECT id FROM images WHERE thumb_state=0 AND trashed=0 LIMIT ?", (limit,)).fetchall()]
