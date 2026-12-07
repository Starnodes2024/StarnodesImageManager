"""Incremental folder indexing. Resumable, threaded, mtime-aware."""
import os
import time
import sqlite3
import threading
from concurrent.futures import ThreadPoolExecutor
from . import db, config, metadata, dedupe, thumbs

_pool = ThreadPoolExecutor(max_workers=8, thread_name_prefix="sim-scan")
_jobs: dict[int, threading.Thread] = {}

_new_job = db.job_new
_job_update = db.job_update
_job_finish = db.job_finish

def add_folder(root: str, deep: bool = True):
    """Index a folder (and optionally subfolders). Runs in background thread."""
    root = os.path.normpath(os.path.abspath(root))
    if not os.path.isdir(root):
        raise ValueError(f"Not a folder: {root}")
    # create the folder row synchronously so callers can use the id right away
    conn = db.get_db()
    folder_id = _ensure_folder(conn, root)
    t = threading.Thread(target=_index_root, args=(root, deep), daemon=True)
    t.start()
    _jobs[root] = t
    return t, folder_id

def indexing_active(root: str) -> bool:
    """Whether an active scan overlaps this folder or either of its parents."""
    root = os.path.normcase(os.path.abspath(root))
    for path, thread in _jobs.items():
        if not thread.is_alive():
            continue
        path = os.path.normcase(os.path.abspath(path))
        try:
            # A parent scan can discover this folder later; a child scan can
            # still write rows that a recursive removal is about to delete.
            if os.path.commonpath((root, path)) in (root, path):
                return True
        except ValueError:
            pass
    return False

def _walk_images(root: str, deep: bool):
    """Yield supported image and video paths, skipping hidden/system dirs."""
    exts = config.MEDIA_EXTS
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames
                       if not d.startswith(".") and d not in ("$RECYCLE.BIN", "System Volume Information")]
        if not deep:
            dirnames[:] = []
        for fn in filenames:
            if os.path.splitext(fn)[1].lower() in exts and not fn.startswith("."):
                yield os.path.join(dirpath, fn)

def _index_root(root: str, deep: bool):
    try:
        _index_root_inner(root, deep)
    except Exception as e:
        import traceback; traceback.print_exc()
        try:
            c = db.get_db()
            _retry(lambda: c.execute(
                "UPDATE jobs SET status='failed', message=?, updated_at=? "
                "WHERE status='running' AND kind='index'",
                (f"error: {e}", time.time())))
            c.commit()
        except Exception:
            pass

def _retry(fn, tries=6, delay=0.5):
    """Retry sqlite writes that hit a transient lock (WAL writer contention)."""
    for i in range(tries):
        try:
            return fn()
        except sqlite3.OperationalError as e:
            if "locked" not in str(e).lower() or i == tries - 1:
                raise
            time.sleep(delay * (i + 1))

def _ensure_folder_tree(conn, root: str, deep: bool) -> dict[str, int]:
    """Pre-create every folder row serially on the caller's connection,
    so worker threads never race the batch writer on folder INSERTs."""
    ids = {root: _ensure_folder(conn, root)}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames
                       if not d.startswith(".") and d not in ("$RECYCLE.BIN", "System Volume Information")]
        if not deep:
            dirnames[:] = []
        for d in dirnames:
            p = os.path.join(dirpath, d)
            if p not in ids:
                ids[p] = _ensure_folder(conn, p)
    return ids

def _index_root_inner(root: str, deep: bool):
    conn = db.get_db()
    # Ensure folder row exists
    folder_id = _ensure_folder(conn, root)
    total = sum(1 for _ in _walk_images(root, deep))
    job_id = _new_job("index", total)
    _job_update(job_id, message=f"Indexing {root}")
    known = {r[0]: (r[1], r[2]) for r in conn.execute("SELECT path, mtime, size FROM images").fetchall()}
    seen = 0
    batch = []
    new_rows = []
    # all folder rows already exist (created serially above) — workers only read
    folder_cache = _ensure_folder_tree(conn, root, deep)
    _cache_lock = threading.Lock()

    def handle(path: str):
        try:
            st = os.stat(path)
        except OSError:
            return None
        rel = os.path.relpath(os.path.dirname(path), root)
        sub_id = folder_id
        if rel != ".":
            key = os.path.join(root, rel)
            with _cache_lock:
                sid = folder_cache.get(key)
            if sid is None:
                sid = _ensure_folder(db.get_db(), key)
                with _cache_lock:
                    folder_cache[key] = sid
            sub_id = sid
        return (path, sub_id, os.path.basename(path),
                os.path.splitext(path)[1].lower(), st.st_size, st.st_mtime,
                known.get(path))

    with ThreadPoolExecutor(max_workers=4) as ex:
        for row in ex.map(handle, _walk_images(root, deep)):
            seen += 1
            if row is None:
                continue
            path, fid, name, ext, size, mtime, prev = row
            if prev is not None and abs(prev[0] - mtime) < 0.01 and prev[1] == size:
                continue  # unchanged
            new_rows.append(row)
            if seen % 50 == 0:
                _job_update(job_id, done=seen, message=f"{seen:,} scanned")
            if len(new_rows) >= config.SCAN_BATCH_COMMIT:
                _retry(lambda: _flush(conn, job_id, new_rows))
                new_rows = []
    if new_rows:
        _retry(lambda: _flush(conn, job_id, new_rows))

    conn.execute("UPDATE folders SET indexed_at=?, n_images=(SELECT COUNT(*) FROM images WHERE folder_id IN (SELECT id FROM folders WHERE path LIKE ? OR path=?)) WHERE id=?",
                 (time.time(), root + os.sep + "%", root, folder_id))
    conn.commit()
    _job_finish(job_id, message=f"Indexed {root}")

def _flush(conn, job_id, rows):
    """Insert/update rows for a batch, enqueue thumbnails."""
    now = time.time()
    to_thumb = []
    for path, fid, name, ext, size, mtime, prev in rows:
        w, h = metadata.image_size(path)
        meta = metadata.extract_meta(path)
        cur = conn.execute(
            "INSERT INTO images(path,folder_id,name,ext,size,mtime,width,height,added_at,"
            "gen_model,gen_prompt,gen_negative,gen_seed,gen_steps,gen_sampler) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?) "
            "ON CONFLICT(path) DO UPDATE SET size=excluded.size, mtime=excluded.mtime, "
            "width=excluded.width, height=excluded.height, thumb_state=0, phash=NULL, "
            "gen_model=COALESCE(excluded.gen_model, images.gen_model), "
            "gen_prompt=COALESCE(excluded.gen_prompt, images.gen_prompt), "
            "gen_negative=COALESCE(excluded.gen_negative, images.gen_negative), "
            "gen_seed=COALESCE(excluded.gen_seed, images.gen_seed), "
            "gen_steps=COALESCE(excluded.gen_steps, images.gen_steps), "
            "gen_sampler=COALESCE(excluded.gen_sampler, images.gen_sampler)",
            (path, fid, name, ext, size, mtime, w, h, now,
             meta.get("gen_model"), meta.get("gen_prompt"), meta.get("gen_negative"),
             meta.get("gen_seed"), meta.get("gen_steps"), meta.get("gen_sampler")))
        img_id = conn.execute("SELECT id FROM images WHERE path=?", (path,)).fetchone()[0]
        # Every row reaching _flush is new or changed. Refresh its thumbnail;
        # otherwise edited files keep showing the old cached frame.
        to_thumb.append((img_id, path))
    conn.commit()
    done = conn.execute("SELECT done FROM jobs WHERE id=?", (job_id,)).fetchone()[0]
    _job_update(job_id, done=done)
    for img_id, path in to_thumb:
        _pool.submit(thumbs.make_thumb, img_id, path)

def _ensure_folder(conn, path: str) -> int:
    row = conn.execute("SELECT id FROM folders WHERE path=?", (path,)).fetchone()
    if row:
        return row[0]
    try:
        cur = conn.execute("INSERT INTO folders(path,name,depth) VALUES(?,?,?)",
                           (path, os.path.basename(path) or path, path.count(os.sep)))
        conn.commit()
        return cur.lastrowid
    except sqlite3.IntegrityError:
        # another worker inserted the same folder first — just read it back
        row = conn.execute("SELECT id FROM folders WHERE path=?", (path,)).fetchone()
        return row[0]

def reextract_meta():
    """Re-run metadata extraction over all indexed images (after parser upgrades)."""
    conn = db.get_db()
    rows = conn.execute("SELECT id, path FROM images WHERE trashed=0").fetchall()
    total = len(rows)
    job_id = _new_job("reextract", total)

    def work(r):
        try:
            return r["id"], metadata.extract_meta(r["path"])
        except Exception:
            return r["id"], {}

    done = 0
    try:
        with ThreadPoolExecutor(max_workers=8, thread_name_prefix="sim-meta") as ex:
            buf = []
            for rid, meta in ex.map(work, rows):
                done += 1
                if meta:
                    buf.append((rid, meta))
                if done % 100 == 0:
                    _apply_reextract(conn, buf)
                    buf = []
                    _job_update(job_id, done=done, message=f"{done:,}/{total:,}")
            if buf:
                _apply_reextract(conn, buf)
        _job_finish(job_id, message=f"Re-extracted {total:,} images")
    except Exception as e:
        _job_finish(job_id, status="failed", message=f"error: {e}")

def _apply_reextract(conn, buf):
    def clean(v):
        return v if isinstance(v, (str, int)) else None
    for rid, meta in buf:
        # COALESCE keeps previously-known values when the new pass
        # extracted less (e.g. a graph variant we can't fully parse)
        conn.execute(
            "UPDATE images SET gen_model=COALESCE(?, gen_model), "
            "gen_prompt=COALESCE(?, gen_prompt), gen_negative=COALESCE(?, gen_negative), "
            "gen_seed=COALESCE(?, gen_seed), gen_steps=COALESCE(?, gen_steps), "
            "gen_sampler=COALESCE(?, gen_sampler) WHERE id=?",
            (clean(meta.get("gen_model")), clean(meta.get("gen_prompt")),
             clean(meta.get("gen_negative")), clean(meta.get("gen_seed")),
             clean(meta.get("gen_steps")), clean(meta.get("gen_sampler")), rid))
    conn.commit()

def rescan_missing(root: str):
    """Remove DB rows whose files vanished (optional cleanup job)."""
    conn = db.get_db()
    job_id = _new_job("rescan", 0)
    removed = 0
    for (path,) in conn.execute(
            "SELECT i.path FROM images i JOIN folders f ON i.folder_id=f.id WHERE f.path LIKE ? OR f.path=?",
            (root + "%", root)).fetchall():
        if not os.path.exists(path):
            conn.execute("DELETE FROM images WHERE path=?", (path,))
            removed += 1
    conn.commit()
    _job_finish(job_id, message=f"Removed {removed} missing entries")
    return removed
