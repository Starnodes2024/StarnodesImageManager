"""Database layer: SQLite WAL + FTS5. Tuned for 1M+ rows."""
import sqlite3
import threading
import time
from . import config

_local = threading.local()

def get_db() -> sqlite3.Connection:
    conn = getattr(_local, "conn", None)
    if conn is None:
        conn = sqlite3.connect(config.DB_PATH, timeout=30, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=30000")   # wait up to 30s for write locks
        conn.execute("PRAGMA synchronous=NORMAL")
        conn.execute("PRAGMA cache_size=-64000")     # 64 MB page cache
        conn.execute("PRAGMA temp_store=MEMORY")
        conn.execute("PRAGMA mmap_size=268435456")  # 256 MB mmap
        _local.conn = conn
    return conn

SCHEMA = """
CREATE TABLE IF NOT EXISTS folders (
  id INTEGER PRIMARY KEY,
  path TEXT NOT NULL UNIQUE,
  name TEXT,
  depth INTEGER DEFAULT 0,
  n_images INTEGER DEFAULT 0,
  indexed_at REAL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS images (
  id INTEGER PRIMARY KEY,
  path TEXT NOT NULL UNIQUE,
  folder_id INTEGER,
  name TEXT,
  ext TEXT,
  size INTEGER DEFAULT 0,
  mtime REAL DEFAULT 0,
  width INTEGER DEFAULT 0,
  height INTEGER DEFAULT 0,
  phash TEXT,
  filehash TEXT,
  caption TEXT,
  tags TEXT,
  gen_model TEXT,
  gen_prompt TEXT,
  gen_negative TEXT,
  gen_seed INTEGER,
  gen_steps TEXT,
  gen_sampler TEXT,
  thumb_state INTEGER DEFAULT 0,     -- 0 pending, 1 ready, 2 failed
  trashed INTEGER DEFAULT 0,
  added_at REAL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS ix_img_folder ON images(folder_id);
CREATE INDEX IF NOT EXISTS ix_img_mtime  ON images(mtime DESC);
CREATE INDEX IF NOT EXISTS ix_img_size   ON images(size DESC);
CREATE INDEX IF NOT EXISTS ix_img_dims   ON images(width, height);
CREATE INDEX IF NOT EXISTS ix_img_model  ON images(gen_model);
CREATE INDEX IF NOT EXISTS ix_img_seed   ON images(gen_seed);
CREATE INDEX IF NOT EXISTS ix_img_phash  ON images(phash);
CREATE INDEX IF NOT EXISTS ix_img_trashed ON images(trashed);

CREATE VIRTUAL TABLE IF NOT EXISTS images_fts USING fts5(
  name, caption, tags, gen_prompt, gen_negative, gen_model,
  content=images, content_rowid=id, tokenize='unicode61 remove_diacritics 2'
);
CREATE TRIGGER IF NOT EXISTS images_ai AFTER INSERT ON images BEGIN
  INSERT INTO images_fts(rowid, name, caption, tags, gen_prompt, gen_negative, gen_model)
  VALUES (new.id, new.name, new.caption, new.tags, new.gen_prompt, new.gen_negative, new.gen_model);
END;
CREATE TRIGGER IF NOT EXISTS images_ad AFTER DELETE ON images BEGIN
  INSERT INTO images_fts(images_fts, rowid, name, caption, tags, gen_prompt, gen_negative, gen_model)
  VALUES ('delete', old.id, old.name, old.caption, old.tags, old.gen_prompt, old.gen_negative, old.gen_model);
END;
CREATE TRIGGER IF NOT EXISTS images_au AFTER UPDATE ON images BEGIN
  INSERT INTO images_fts(images_fts, rowid, name, caption, tags, gen_prompt, gen_negative, gen_model)
  VALUES ('delete', old.id, old.name, old.caption, old.tags, old.gen_prompt, old.gen_negative, old.gen_model);
  INSERT INTO images_fts(rowid, name, caption, tags, gen_prompt, gen_negative, gen_model)
  VALUES (new.id, new.name, new.caption, new.tags, new.gen_prompt, new.gen_negative, new.gen_model);
END;

CREATE TABLE IF NOT EXISTS collections (
  id INTEGER PRIMARY KEY,
  name TEXT UNIQUE,
  created_at REAL
);
CREATE TABLE IF NOT EXISTS collection_items (
  collection_id INTEGER, image_id INTEGER,
  PRIMARY KEY (collection_id, image_id)
);

CREATE TABLE IF NOT EXISTS jobs (
  id INTEGER PRIMARY KEY,
  kind TEXT, status TEXT DEFAULT 'running',
  total INTEGER DEFAULT 0, done INTEGER DEFAULT 0,
  message TEXT DEFAULT '', started_at REAL, updated_at REAL
);

CREATE TABLE IF NOT EXISTS settings (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL
);
"""

def init_db():
    conn = get_db()
    # --- migration: databases created before gen_negative existed ---------
    tables = {r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type IN ('table','view')").fetchall()}
    cols = {r[1] for r in conn.execute("PRAGMA table_info(images)").fetchall()} \
        if "images" in tables else set()
    fts_cols = {r[1] for r in conn.execute("PRAGMA table_info(images_fts)").fetchall()} \
        if "images_fts" in tables else set()
    need_rebuild = False
    if "images" in tables:  # brand-new DB: SCHEMA below creates everything
        need_rebuild = "gen_negative" not in cols or (fts_cols and "gen_negative" not in fts_cols)
        if "gen_negative" not in cols:
            conn.execute("ALTER TABLE images ADD COLUMN gen_negative TEXT")
    if need_rebuild:
        # the FTS table/triggers were created with the old column list —
        # drop and recreate them, then reindex content from images
        for t in ("images_ai", "images_ad", "images_au"):
            conn.execute(f"DROP TRIGGER IF EXISTS {t}")
        conn.execute("DROP TABLE IF EXISTS images_fts")
    conn.executescript(SCHEMA)
    # --- migration: NSFW/SFW rating columns (add if missing, any DB) --------
    for ddl in ("ALTER TABLE images ADD COLUMN nsfw TEXT",
                "ALTER TABLE images ADD COLUMN nsfw_score REAL"):
        try:
            conn.execute(ddl)
        except Exception:
            pass  # column already exists
    if need_rebuild:
        conn.execute(
            "INSERT INTO images_fts(rowid, name, caption, tags, gen_prompt, gen_negative, gen_model) "
            "SELECT id, name, caption, tags, gen_prompt, gen_negative, gen_model FROM images")
    # a restart interrupts any background job that was mid-flight
    conn.execute("UPDATE jobs SET status='failed', message='interrupted by restart' WHERE status='running'")
    conn.commit()

def log(msg: str):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)

def job_update(job_id: int, done=None, total=None, message=None):
    conn = get_db()
    sets, vals = ["updated_at=?"], [time.time()]
    if done is not None: sets.append("done=?"); vals.append(done)
    if total is not None: sets.append("total=?"); vals.append(total)
    if message is not None: sets.append("message=?"); vals.append(message)
    vals.append(job_id)
    conn.execute(f"UPDATE jobs SET {','.join(sets)} WHERE id=?", vals)
    conn.commit()

def job_finish(job_id: int, status="done", message=""):
    conn = get_db()
    conn.execute("UPDATE jobs SET status=?, message=?, updated_at=? WHERE id=?",
                 (status, message, time.time(), job_id))
    conn.commit()

def job_new(kind: str, total: int = 0, message: str = "") -> int:
    conn = get_db()
    cur = conn.execute(
        "INSERT INTO jobs(kind,status,total,done,message,started_at,updated_at) VALUES(?,?,?,0,?,?,?)",
        (kind, "running", total, message, time.time(), time.time()))
    conn.commit()
    return cur.lastrowid

def get_setting(key: str, default=None):
    """Get a setting value from the database."""
    conn = get_db()
    row = conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return row["value"] if row else default

def set_setting(key: str, value: str):
    """Set a setting value in the database."""
    conn = get_db()
    conn.execute(
        "INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=?",
        (key, value, value))
    conn.commit()
