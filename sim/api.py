"""FastAPI routes. Single-file JSON API + static UI."""
import base64
import json
import os
import sqlite3
import re
import shutil
import threading
import time
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from . import db, config, scanner, thumbs, captions, dedupe

app = FastAPI(title="SIM v2")
STATIC = os.path.join(os.path.dirname(__file__), "static")

class FolderIn(BaseModel):
    path: str
    deep: bool = True

class PatchIn(BaseModel):
    ids: list[int]
    caption: str | None = None
    tags: str | None = None
    add_collection: str | None = None
    remove_collection: str | None = None

class IdsIn(BaseModel):
    ids: list[int]

class CaptionIn(BaseModel):
    ids: list[int] | None = None
    all: bool = False
    folder_id: int | None = None   # caption ALL images in this folder (incl. subfolders)
    limit: int = 0
    mode: str = "caption"          # caption | detailed | tags
    model: str = ""                  # empty = settings/config default

SETTING_KEYS = ("caption_prompt", "caption_model", "caption_max_tokens", "theme", "language")

class SettingIn(BaseModel):
    key: str
    value: str

@app.get("/api/settings")
def get_settings():
    out = {k: db.get_setting(k, "") for k in SETTING_KEYS}
    # Transparently migrate Florence/Qwen2.5 selections from older installs.
    out["caption_model"] = config.normalize_caption_model(out["caption_model"])
    return out

@app.put("/api/settings")
def put_setting(body: SettingIn):
    if body.key not in SETTING_KEYS:
        raise HTTPException(400, f"unknown setting {body.key}")
    value = config.normalize_caption_model(body.value) if body.key == "caption_model" else body.value
    db.set_setting(body.key, value)
    return {"ok": True}

class NsfwScanIn(BaseModel):
    ids: list[int] | None = None

@app.post("/api/nsfw/scan")
def nsfw_scan(body: NsfwScanIn):
    conn = db.get_db()
    ids = body.ids or []
    if not ids:
        ids = [r[0] for r in conn.execute(
            "SELECT id FROM images WHERE trashed=0 AND nsfw IS NULL ORDER BY id").fetchall()]
    if not ids:
        return {"queued": 0, "job": None, "message": "Nothing left to rate"}
    job = captions.enqueue_nsfw(ids)
    return {"queued": len(ids), "job": job}

class ExportIn(BaseModel):
    ids: list[int]
    dest: str
    sidecar: bool = True           # write .json next to copies
    prefix: str = ""
    zip: bool = False              # bundle everything into a single .zip file

# ---------------------------------------------------------------- search ---

# /api/images recomputes COUNT(*) on every infinite-scroll page — with 100k+
# rows and filters that dominates response time. Cache totals for a few seconds;
# correctness is unaffected (a stale total only changes the header number briefly).
_count_cache: dict = {}
_COUNT_TTL = 5.0

def _cached_count(conn, wsql: str, vals: list) -> int:
    key = (wsql, tuple(vals))
    now = time.time()
    ent = _count_cache.get(key)
    if ent and now - ent[0] < _COUNT_TTL:
        return ent[1]
    n = conn.execute(f"SELECT COUNT(*) FROM images i{wsql}", vals).fetchone()[0]
    if len(_count_cache) > 128:
        _count_cache.clear()
    _count_cache[key] = (now, n)
    return n

@app.get("/api/images")
def list_images(
    q: str = "",
    folder_id: int | None = None,
    include_subfolders: bool = True,
    collection_id: int | None = None,
    view: str = "all",             # all | uncaptioned | duplicates | large | no_meta | trashed
    min_w: int = 0, max_w: int = 0, min_h: int = 0, max_h: int = 0,
    min_size: int = 0, max_size: int = 0,
    model: str = "",
    nsfw: str = "",               # sfw | nsfw | "" = all
    sort: str = "newest",          # newest | oldest | largest | smallest | name | size
    limit: int = Query(60, le=240),
    cursor: str = "",
):
    conn = db.get_db()
    where, vals = [], []
    if view == "trashed":
        where.append("i.trashed=1")
    elif view == "uncaptioned":
        where.append("i.trashed=0 AND (i.caption IS NULL OR i.caption='')")
    elif view == "no_meta":
        where.append("i.trashed=0 AND i.gen_prompt IS NULL AND i.caption IS NULL")
    elif view == "large":
        where.append("i.trashed=0 AND i.size > 2000000")
    elif view == "duplicates":
        where.append("i.trashed=0")  # handled specially below
        if fts_query(q):
            where.append("i.id IN (SELECT rowid FROM images_fts WHERE images_fts MATCH ?)")
            vals.append(fts_query(q))
    else:
        where.append("i.trashed=0")

    fq = fts_query(q)
    if view != "duplicates" and fq:
        where.append("i.id IN (SELECT rowid FROM images_fts WHERE images_fts MATCH ?)")
        vals.append(fq)
    if folder_id:
        if include_subfolders:
            fpath = conn.execute("SELECT path FROM folders WHERE id=?", (folder_id,)).fetchone()
            if fpath:
                p = fpath["path"]
                where.append("i.folder_id IN (SELECT id FROM folders WHERE path=? OR path LIKE ?)")
                vals += [p, p + os.sep + "%"]
        else:
            where.append("i.folder_id=?")
            vals.append(folder_id)
    if collection_id:
        where.append("i.id IN (SELECT image_id FROM collection_items WHERE collection_id=?)")
        vals.append(collection_id)
    if min_w: where.append("i.width>=?"); vals.append(min_w)
    if max_w: where.append("i.width<=?"); vals.append(max_w)
    if min_h: where.append("i.height>=?"); vals.append(min_h)
    if max_h: where.append("i.height<=?"); vals.append(max_h)
    if min_size: where.append("i.size>=?"); vals.append(min_size)
    if max_size: where.append("i.size<=?"); vals.append(max_size)
    if model:
        where.append("i.gen_model LIKE ?"); vals.append(f"%{model}%")
    if nsfw == "nsfw": where.append("i.nsfw='nsfw'")
    elif nsfw == "sfw": where.append("i.nsfw='normal'")

    order = {"newest": "i.mtime DESC", "oldest": "i.mtime ASC",
             "largest": "i.size DESC", "smallest": "i.size ASC",
             "name": "i.name COLLATE NOCASE ASC"}.get(sort, "i.mtime DESC")

    wsql = (" WHERE " + " AND ".join(where)) if where else ""
    total = _cached_count(conn, wsql, vals)

    if view == "duplicates":
        rows = _duplicate_rows(conn, vals, limit, cursor)
        return {"total": total, "items": rows, "cursor": None, "duplicate_groups": True}

    # Cursors: keyset (mtime,id) for newest/oldest; offset for all other sorts.
    # Keyset form "k:<mtime>:<id>"; offset form "o:<offset>".
    # Legacy form "<mtime>:<id>" still accepted.
    offset = 0
    keyset = None
    if cursor:
        try:
            parts = base64.urlsafe_b64decode(cursor).decode().split(":")
            if len(parts) == 3 and parts[0] == "k":
                keyset = (float(parts[1]), int(parts[2]))
            elif len(parts) == 2:
                if parts[0] == "o":
                    offset = int(parts[1])
                else:
                    keyset = (float(parts[0]), int(parts[1]))
        except Exception:
            offset, keyset = 0, None
    if keyset and sort in ("newest", "oldest"):
        cmtime, cid = keyset
        mop = "<" if sort == "newest" else ">"
        # ORDER BY mtime <dir>, id ASC  ->  tie-break on id must always be ">".
        # (Using the same operator for id skipped or repeated tied-mtime rows.)
        wsql += f" AND (i.mtime {mop} ? OR (i.mtime = ? AND i.id > ?))"
        vals += [cmtime, cmtime, cid]
    sql = (f"SELECT i.* FROM images i{wsql} ORDER BY {order}, i.id LIMIT ?")
    vals.append(limit + 1)
    if not (keyset and sort in ("newest", "oldest")):
        sql += " OFFSET ?"
        vals.append(offset)
    rows = [dict(r) for r in conn.execute(sql, vals).fetchall()]
    has_more = len(rows) > limit
    rows = rows[:limit]
    nxt = None
    if rows and has_more:
        last = rows[-1]
        if sort in ("newest", "oldest"):
            nxt = base64.urlsafe_b64encode(f"k:{last['mtime']}:{last['id']}".encode()).decode()
        else:
            nxt = base64.urlsafe_b64encode(f"o:{offset + limit}".encode()).decode()
    return {"total": total, "items": rows, "cursor": nxt}

def fts_query(q: str) -> str:
    """Sanitize user input into a safe FTS5 MATCH expression:
    every word becomes a quoted phrase, joined with implicit AND.
    Prevents -/:/" etc. from breaking MATCH syntax."""
    words = re.findall(r"\S+", q)
    if not words:
        return ""
    return " AND ".join('"' + w.replace('"', '""') + '"' for w in words)

def _duplicate_rows(conn, vals, limit, cursor):
    """Group by phash; two 32-bit halves + hamming check keeps it fast at 100k+."""
    out = []
    # candidate pairs sharing the first 32 bits of phash, then verify full hamming <= 4.
    # phashes are selected with the join itself — no per-pair lookups (was 2 queries/pair).
    rows = conn.execute(
        "SELECT a.id a_id, b.id b_id, a.path a_path, b.path b_path, "
        "a.phash a_phash, b.phash b_phash "
        "FROM images a JOIN images b ON a.phash LIKE substr(b.phash,1,32)||'%' "
        "AND a.id > b.id AND a.phash IS NOT NULL AND b.phash IS NOT NULL "
        "WHERE a.trashed=0 AND b.trashed=0 LIMIT 5000").fetchall()
    seen = set()
    groups = []
    for r in rows:
        if dedupe.hamming(r["a_phash"], r["b_phash"]) <= 4:
            key = min(r["a_id"], r["b_id"])
            if key not in seen:
                seen.add(key)
                groups.append(key)
        if len(groups) >= limit:
            break
    for gid in groups:
        g = conn.execute("SELECT id, path, name, width, height, size, mtime, phash, caption FROM images WHERE id=?", (gid,)).fetchone()
        item = dict(g)
        item["group"] = [dict(x) for x in conn.execute(
            "SELECT id, path, name, width, height, size, mtime FROM images WHERE phash=?", (g["phash"],)).fetchall()]
        out.append(item)
    return out

# ---------------------------------------------------------------- folders ---

@app.get("/api/folders")
def list_folders():
    conn = db.get_db()
    rows = conn.execute(
        "SELECT f.*, (SELECT COUNT(*) FROM images i WHERE i.folder_id=f.id AND i.trashed=0) n "
        "FROM folders f ORDER BY f.path").fetchall()
    return [dict(r) for r in rows]

@app.post("/api/pick_folder")
async def pick_folder():
    """Open the native OS folder picker; returns {path: ...} (empty on cancel)."""
    import subprocess, sys as _sys
    helper = os.path.join(os.path.dirname(__file__), "pickfolder.py")
    # run in a thread so the (blocking) native dialog doesn't stall the server
    import anyio.to_thread
    out = await anyio.to_thread.run_sync(lambda: subprocess.run(
        [_sys.executable, helper], capture_output=True, text=True,
        timeout=900).stdout.strip())
    return {"path": out}

@app.post("/api/folders")
def add_folder(body: FolderIn):
    try:
        _t, folder_id = scanner.add_folder(body.path, body.deep)
        return {"ok": True, "folder_id": folder_id}
    except Exception as e:
        raise HTTPException(400, str(e))

@app.post("/api/maintenance/reextract")
def reextract():
    threading.Thread(target=scanner.reextract_meta, daemon=True).start()
    return {"ok": True}

@app.post("/api/folders/rescan_missing")
def rescan_missing(body: FolderIn):
    return {"removed": scanner.rescan_missing(body.path)}

@app.get("/api/jobs")
def jobs():
    conn = db.get_db()
    rows = conn.execute("SELECT * FROM jobs ORDER BY id DESC LIMIT 20").fetchall()
    return [dict(r) for r in rows]

# ------------------------------------------------------------------ files ---

@app.get("/api/thumb/{image_id}")
def thumb(image_id: int):
    p = thumbs.thumb_path(image_id)
    if os.path.exists(p):
        return FileResponse(p, media_type="image/webp", headers={"Cache-Control": "max-age=86400"})
    row = db.get_db().execute("SELECT path FROM images WHERE id=?", (image_id,)).fetchone()
    if row:
        thumbs.make_thumb(image_id, row["path"])
        if os.path.exists(p):
            return FileResponse(p, media_type="image/webp")
    raise HTTPException(404)

@app.get("/api/raw/{image_id}")
def raw(image_id: int):
    row = db.get_db().execute("SELECT path FROM images WHERE id=?", (image_id,)).fetchone()
    if not row or not os.path.exists(row["path"]):
        raise HTTPException(404)
    return FileResponse(row["path"])

@app.get("/api/image/{image_id}")
def image_detail(image_id: int):
    row = db.get_db().execute("SELECT i.*, f.path folder FROM images i LEFT JOIN folders f ON i.folder_id=f.id WHERE i.id=?", (image_id,)).fetchone()
    if not row:
        raise HTTPException(404)
    return dict(row)

# -------------------------------------------------------------- mutations ---

@app.post("/api/images/patch")
def patch_images(body: PatchIn):
    conn = db.get_db()
    for i in body.ids:
        if body.caption is not None:
            conn.execute("UPDATE images SET caption=? WHERE id=?", (body.caption, i))
        if body.tags is not None:
            conn.execute("UPDATE images SET tags=? WHERE id=?", (body.tags, i))
        if body.add_collection:
            cid = _collection_id(conn, body.add_collection)
            conn.execute("INSERT OR IGNORE INTO collection_items VALUES(?,?)", (cid, i))
        if body.remove_collection:
            cid = _collection_id(conn, body.remove_collection, create=False)
            if cid:
                conn.execute("DELETE FROM collection_items WHERE collection_id=? AND image_id=?", (cid, i))
    conn.commit()
    return {"ok": True, "patched": len(body.ids)}

def _collection_id(conn, name: str, create=True) -> int:
    row = conn.execute("SELECT id FROM collections WHERE name=?", (name,)).fetchone()
    if row:
        return row[0]
    if not create:
        return 0
    cur = conn.execute("INSERT INTO collections(name,created_at) VALUES(?,?)", (name, time.time()))
    conn.commit()
    return cur.lastrowid

@app.get("/api/collections")
def list_collections():
    conn = db.get_db()
    rows = conn.execute(
        "SELECT c.*, (SELECT COUNT(*) FROM collection_items ci WHERE ci.collection_id=c.id) n "
        "FROM collections c ORDER BY c.name").fetchall()
    return [dict(r) for r in rows]

def _trash_path(image_path: str) -> str:
    rel = os.path.relpath(image_path, os.path.abspath(image_path).split(os.sep)[0] + os.sep)
    dest = os.path.join(config.TRASH_DIR, rel)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    return dest

@app.post("/api/images/trash")
def trash(body: IdsIn):
    conn = db.get_db()
    moved = 0
    for i in body.ids:
        row = conn.execute("SELECT path FROM images WHERE id=?", (i,)).fetchone()
        if not row or not os.path.exists(row["path"]):
            continue
        try:
            dest = _trash_path(row["path"])
            if os.path.exists(dest):
                dest += "." + str(int(time.time()))
            shutil.move(row["path"], dest)
            conn.execute("UPDATE images SET trashed=1 WHERE id=?", (i,))
            moved += 1
        except Exception as e:
            db.log(f"trash failed {row['path']}: {e}")
    conn.commit()
    return {"moved": moved}

@app.post("/api/images/restore")
def restore(body: IdsIn):
    conn = db.get_db()
    restored = 0
    for i in body.ids:
        row = conn.execute("SELECT path FROM images WHERE id=? AND trashed=1", (i,)).fetchone()
        if not row:
            continue
        src = _trash_path(row["path"])
        if os.path.exists(src):
            try:
                os.makedirs(os.path.dirname(row["path"]), exist_ok=True)
                shutil.move(src, row["path"])
                conn.execute("UPDATE images SET trashed=0 WHERE id=?", (i,))
                restored += 1
            except Exception as e:
                db.log(f"restore failed: {e}")
    conn.commit()
    return {"restored": restored}

@app.post("/api/images/delete")
def delete_permanent(body: IdsIn):
    conn = db.get_db()
    deleted = 0
    for i in body.ids:
        row = conn.execute("SELECT path FROM images WHERE id=?", (i,)).fetchone()
        if row and os.path.exists(row["path"]):
            try:
                os.remove(row["path"])
            except Exception as e:
                db.log(f"delete failed: {e}")
                continue
        conn.execute("DELETE FROM images WHERE id=?", (i,))
        conn.execute("DELETE FROM collection_items WHERE image_id=?", (i,))
        deleted += 1
    conn.commit()
    return {"deleted": deleted}

# ------------------------------------------------- housekeeping undo ---
# Deletes are permanent, so Easy Housekeeping keeps a small "recently deleted"
# journal (JSON file next to the trash) that can restore image + row verbatim.
HK_JOURNAL = config.HOME / "hk_journal.json"
HK_JOURNAL_MAX = 200

def _hk_journal_read() -> list:
    try:
        import json
        return json.loads(HK_JOURNAL.read_text(encoding="utf-8"))
    except Exception:
        return []

def _hk_journal_write(entries: list) -> None:
    import json
    try:
        HK_JOURNAL.write_text(json.dumps(entries[-HK_JOURNAL_MAX:]), encoding="utf-8")
    except Exception as e:
        db.log(f"hk journal write failed: {e}")

@app.post("/api/hk/delete")
def hk_delete(body: IdsIn):
    """Permanently delete images for Easy Housekeeping (no extra confirmation),
    journaling them so a single image can be restored afterwards."""
    conn = db.get_db()
    deleted = 0
    for i in body.ids:
        row = conn.execute("SELECT * FROM images WHERE id=?", (i,)).fetchone()
        if not row:
            continue
        row = dict(row)
        on_disk = False
        if row.get("path") and os.path.exists(row["path"]):
            try:
                os.remove(row["path"])
                on_disk = True
            except Exception as e:
                db.log(f"hk delete failed {row['path']}: {e}")
                continue
        coll = [r[0] for r in conn.execute(
            "SELECT collection_id FROM collection_items WHERE image_id=?", (i,))]
        conn.execute("DELETE FROM images WHERE id=?", (i,))
        conn.execute("DELETE FROM collection_items WHERE image_id=?", (i,))
        j = _hk_journal_read()
        j.append({"image": row, "collections": coll, "at": time.time(), "disk": on_disk})
        _hk_journal_write(j)
        deleted += 1
    conn.commit()
    return {"deleted": deleted}

@app.get("/api/hk/undo")
def hk_undo():
    """Restore the most recently housekeeping-deleted image. Returns it so the
    frontend can show it again immediately."""
    j = _hk_journal_read()
    if not j:
        raise HTTPException(404, "nothing to undo")
    entry = j.pop()
    _hk_journal_write(j)
    img = entry["image"]
    conn = db.get_db()
    # put the file back exactly where it was
    if entry.get("disk") and img.get("path") and not os.path.exists(img["path"]):
        try:
            os.makedirs(os.path.dirname(img["path"]), exist_ok=True)
            open(img["path"], "wb").close()
            db.log(f"hk undo: original file gone for {img['path']}; recreated empty")
        except Exception as e:
            db.log(f"hk undo file failed: {e}")
    # re-insert the row verbatim (keep original id if still free)
    cols = list(img.keys())
    ph = ",".join("?" * len(cols))
    vals = [img[c] for c in cols]
    try:
        conn.execute(f"INSERT INTO images({','.join(cols)}) VALUES({ph})", vals)
    except sqlite3.IntegrityError:
        raise HTTPException(409, "id reused")
    for cid in entry.get("collections", []):
        conn.execute("INSERT OR IGNORE INTO collection_items(collection_id,image_id) VALUES(?,?)",
                     (cid, img["id"]))
    conn.commit()
    row = conn.execute("SELECT * FROM images WHERE id=?", (img["id"],)).fetchone()
    return {"restored": dict(row)}

# ----------------------------------------------------------------- export ---

@app.post("/api/export")
def export(body: ExportIn):
    import zipfile, tempfile
    conn = db.get_db()
    os.makedirs(body.dest, exist_ok=True)

    # When zipping, work in a temp dir then package everything into one file
    work_dir = body.dest
    tmp_dir = None
    if body.zip:
        tmp_dir = tempfile.mkdtemp(prefix="sim_export_")
        work_dir = tmp_dir

    exported = 0
    for i in body.ids:
        row = conn.execute(
            "SELECT i.*, f.path folder FROM images i LEFT JOIN folders f ON i.folder_id=f.id WHERE i.id=?", (i,)).fetchone()
        if not row:
            continue
        src = row["path"]
        if not os.path.exists(src):
            continue
        stem = os.path.splitext(row["name"])[0]
        seed = f"_s{row['gen_seed']}" if row["gen_seed"] else ""
        new_name = f"{body.prefix}{stem}{seed}{os.path.splitext(src)[1]}"
        dst = os.path.join(work_dir, new_name)
        n = 1
        while os.path.exists(dst):
            dst = os.path.join(work_dir, f"{body.prefix}{stem}{seed}_{n}{os.path.splitext(src)[1]}")
            n += 1
        shutil.copy2(src, dst)
        if body.sidecar:
            side = {"caption": row["caption"], "tags": row["tags"],
                    "gen_model": row["gen_model"], "gen_prompt": row["gen_prompt"],
                    "gen_seed": row["gen_seed"], "gen_steps": row["gen_steps"],
                    "gen_sampler": row["gen_sampler"], "original_path": src,
                    "width": row["width"], "height": row["height"]}
            with open(os.path.splitext(dst)[0] + ".json", "w", encoding="utf-8") as f:
                json.dump(side, f, ensure_ascii=False, indent=1)
        exported += 1

    if body.zip and tmp_dir:
        zip_name = f"{body.prefix or 'export'}_{exported}files.zip"
        zip_path = os.path.join(body.dest, zip_name)
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for fname in os.listdir(tmp_dir):
                zf.write(os.path.join(tmp_dir, fname), fname)
        # Clean up temp dir
        shutil.rmtree(tmp_dir, ignore_errors=True)
        return {"exported": exported, "dest": body.dest, "zip_path": zip_path}

    return {"exported": exported, "dest": body.dest}

# ---------------------------------------------------------------- caption ---

@app.post("/api/caption")
def caption(body: CaptionIn):
    if body.folder_id:
        conn = db.get_db()
        frow = conn.execute("SELECT path FROM folders WHERE id=?", (body.folder_id,)).fetchone()
        if not frow:
            raise HTTPException(404, "folder not found")
        ids = [r[0] for r in conn.execute(
            "SELECT id FROM images WHERE trashed=0 AND folder_id IN "
            "(SELECT id FROM folders WHERE path=? OR path LIKE ?) ORDER BY id",
            (frow[0], frow[0] + "\\%"))]
        if not ids:
            return {"ok": True, "message": "folder has no images yet", "count": 0}
        job = captions.enqueue_caption(ids, body.mode, body.model)
        return {"ok": True, "job": job, "count": len(ids)}
    if body.ids:
        job = captions.enqueue_caption(body.ids, body.mode, body.model)
    elif body.all:
        conn = db.get_db()
        count = conn.execute(
            "SELECT COUNT(*) FROM images WHERE (caption IS NULL OR caption='') AND trashed=0"
        ).fetchone()[0]
        job = captions.enqueue_all_uncaptioned(body.mode, body.model, body.limit)
        if job is None:
            return {"ok": True, "message": "nothing to caption", "count": 0}
        return {"ok": True, "job": job, "count": count}
    else:
        raise HTTPException(400, "provide ids or all=true")
    return {"ok": True, "job": job}

@app.get("/api/caption/status")
def caption_status():
    return captions.status()

# ------------------------------------------------------- app lifecycle ---
# The UI sends a heartbeat every few seconds while a browser tab is open.
# When the browser is closed, heartbeats stop - after a grace period (and
# only if no background job is running) the server shuts itself down.
# No zombie python processes, no Task Manager needed.
_last_heartbeat = 0.0
_watchdog_started = False
HEARTBEAT_TIMEOUT = 240  # seconds; generous because background tabs throttle timers

def _jobs_running() -> bool:
    try:
        return db.get_db().execute(
            "SELECT COUNT(*) FROM jobs WHERE status='running'").fetchone()[0] > 0
    except Exception:
        return True  # conservative: never kill the app mid-work

@app.post("/api/heartbeat")
def heartbeat():
    global _last_heartbeat, _watchdog_started
    _last_heartbeat = time.time()
    if not _watchdog_started:
        _watchdog_started = True
        def watch():
            while True:
                time.sleep(20)
                if time.time() - _last_heartbeat > HEARTBEAT_TIMEOUT and not _jobs_running():
                    os._exit(0)  # SQLite WAL: committed data is crash-safe
        threading.Thread(target=watch, daemon=True, name="sim-watchdog").start()
    return {"ok": True}

@app.post("/api/shutdown")
def shutdown():
    """Quit button in the UI: answer first, then stop the process."""
    def kill():
        time.sleep(0.8)
        os._exit(0)
    threading.Thread(target=kill, daemon=True).start()
    return {"ok": True}

# ------------------------------------------------------------------ misc ---

@app.get("/api/stats")
def stats():
    conn = db.get_db()
    s = conn.execute(
        "SELECT COUNT(*) n, COALESCE(SUM(size),0) bytes, "
        "SUM(CASE WHEN caption IS NOT NULL AND caption!='' THEN 1 ELSE 0 END) captioned, "
        "SUM(CASE WHEN gen_prompt IS NOT NULL AND gen_prompt!='' THEN 1 ELSE 0 END) with_prompt, "
        "SUM(CASE WHEN trashed=1 THEN 1 ELSE 0 END) trashed, "
        "SUM(CASE WHEN nsfw='nsfw' THEN 1 ELSE 0 END) nsfw, "
        "SUM(CASE WHEN nsfw='normal' THEN 1 ELSE 0 END) sfw "
        "FROM images").fetchone()
    folders = conn.execute("SELECT COUNT(*) FROM folders").fetchone()[0]
    models = conn.execute(
        "SELECT gen_model m, COUNT(*) n FROM images WHERE gen_model IS NOT NULL GROUP BY gen_model ORDER BY n DESC LIMIT 10").fetchall()
    return {"images": s["n"], "bytes": s["bytes"], "captioned": s["captioned"] or 0,
            "with_prompt": s["with_prompt"] or 0, "trashed": s["trashed"] or 0,
            "nsfw": s["nsfw"] or 0, "sfw": s["sfw"] or 0,
            "folders": folders, "models": [(r["m"], r["n"]) for r in models]}

@app.post("/api/thumbs/warm")
def warm(limit: int = 2000):
    """Pre-generate thumbnails in background for smoother browsing (parallel)."""
    import threading
    from concurrent.futures import ThreadPoolExecutor
    limit = max(1, min(limit, 20000))
    rows = db.get_db().execute(
        "SELECT id, path FROM images WHERE thumb_state=0 AND trashed=0 LIMIT ?",
        (limit,)).fetchall()
    def run():
        with ThreadPoolExecutor(max_workers=4, thread_name_prefix="sim-warm") as ex:
            list(ex.map(lambda r: thumbs.make_thumb(r["id"], r["path"]), rows))
    threading.Thread(target=run, daemon=True).start()
    return {"queued": len(rows)}

@app.get("/api/open")
def reveal(path: str):
    """Open containing folder in Explorer (best-effort)."""
    if not os.path.exists(path):
        raise HTTPException(404, "file not found")
    import subprocess
    subprocess.Popen(["explorer", "/select,", os.path.normpath(path)])
    return {"ok": True}

# ------------------------------------------------------- database management ---

@app.get("/api/db/stats")
def db_stats():
    """Return database file size and image count."""
    from pathlib import Path
    db_path = Path(config.DB_PATH)
    size = db_path.stat().st_size if db_path.exists() else 0
    conn = db.get_db()
    n_images = conn.execute("SELECT COUNT(*) FROM images").fetchone()[0]
    n_folders = conn.execute("SELECT COUNT(*) FROM folders").fetchone()[0]
    return {"db_size": size, "n_images": n_images, "n_folders": n_folders}

@app.post("/api/db/backup")
def db_backup():
    """Copy the database file to a backup with timestamp."""
    import shutil as sh
    from pathlib import Path
    db_path = Path(config.DB_PATH)
    if not db_path.exists():
        raise HTTPException(404, "Database file not found")
    backup_dir = config.HOME / "backups"
    backup_dir.mkdir(exist_ok=True)
    ts = time.strftime("%Y%m%d_%H%M%S")
    backup_path = backup_dir / f"library_backup_{ts}.db"
    sh.copy2(db_path, backup_path)
    return {"ok": True, "backup_path": str(backup_path)}

@app.post("/api/db/optimize")
def db_optimize():
    """Run VACUUM and REINDEX to optimize the database."""
    conn = db.get_db()
    try:
        conn.execute("VACUUM")
        conn.execute("REINDEX")
        conn.execute("ANALYZE")
        conn.commit()
        return {"ok": True, "message": "Database optimized successfully"}
    except Exception as e:
        raise HTTPException(500, f"Optimization failed: {str(e)}")

@app.post("/api/db/clear")
def db_clear():
    """Clear all data from the database (keeps schema and settings)."""
    conn = db.get_db()
    try:
        conn.execute("DELETE FROM images")
        conn.execute("DELETE FROM folders")
        conn.execute("DELETE FROM jobs")
        conn.execute("DELETE FROM images_fts")
        conn.commit()
        return {"ok": True, "message": "Database cleared"}
    except Exception as e:
        raise HTTPException(500, f"Clear failed: {str(e)}")

@app.post("/api/db/import")
async def db_import():
    """Open file picker and import a database backup."""
    import subprocess, sys as _sys
    from pathlib import Path
    import anyio.to_thread
    
    # Open native file picker
    helper = os.path.join(os.path.dirname(__file__), "pickfile.py")
    if not os.path.exists(helper):
        raise HTTPException(500, "File picker helper not found")
    
    out = await anyio.to_thread.run_sync(lambda: subprocess.run(
        [_sys.executable, helper], capture_output=True, text=True,
        timeout=900).stdout.strip())
    
    if not out or not os.path.exists(out):
        return {"ok": False, "message": "Import cancelled or file not found"}
    
    # Copy imported database
    import shutil
    db_path = Path(config.DB_PATH)
    backup_path = db_path.with_suffix(".db.pre_import")
    
    try:
        # Backup current database first
        if db_path.exists():
            shutil.copy2(db_path, backup_path)
        
        # Copy imported database
        shutil.copy2(out, db_path)
        
        # Reset the connection to pick up new database
        if hasattr(db._local, 'conn'):
            db._local.conn.close()
            delattr(db._local, 'conn')
        
        return {"ok": True, "message": f"Database imported from {out}", "backup": str(backup_path)}
    except Exception as e:
        # Restore backup if import failed
        if backup_path.exists() and not db_path.exists():
            shutil.copy2(backup_path, db_path)
        raise HTTPException(500, f"Import failed: {str(e)}")

@app.post("/api/pick_file")
async def pick_file():
    """Open the native OS file picker; returns {path: ...} (empty on cancel)."""
    import subprocess, sys as _sys
    helper = os.path.join(os.path.dirname(__file__), "pickfile.py")
    import anyio.to_thread
    out = await anyio.to_thread.run_sync(lambda: subprocess.run(
        [_sys.executable, helper], capture_output=True, text=True,
        timeout=900).stdout.strip())
    return {"path": out}

app.mount("/", StaticFiles(directory=STATIC, html=True), name="static")
