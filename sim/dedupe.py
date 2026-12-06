"""Perceptual hashing (dHash, 8x8 DCT) for near-duplicate detection."""
import numpy as np

def dhash(path: str, hash_size: int = 8) -> str | None:
    try:
        from PIL import Image
        with Image.open(path) as im:
            im = im.convert("L").resize((hash_size + 1, hash_size), Image.Resampling.BILINEAR)
            px = np.asarray(im, dtype=np.float32)
            # horizontal gradient bits
            diff = px[:, 1:] > px[:, :-1]
            bits = diff.flatten()
            return "".join("1" if b else "0" for b in bits)
    except Exception:
        return None

def hamming(a: str, b: str) -> int:
    if not a or not b or len(a) != len(b):
        return 64
    return sum(c1 != c2 for c1, c2 in zip(a, b))

def file_hash(path: str) -> str | None:
    """Fast partial hash: first+last 64KB + size. Good enough for exact dupes
    at 100k-file scale (full-file SHA1 would dominate scan time)."""
    import hashlib
    try:
        h = hashlib.blake2b(digest_size=16)
        h.update(str(__import__("os").path.getsize(path)).encode())
        with open(path, "rb") as f:
            h.update(f.read(65536))
            if __import__("os").path.getsize(path) > 131072:
                f.seek(-65536, 2)
                h.update(f.read(65536))
        return h.hexdigest()
    except Exception:
        return None
