"""End-to-end media, nested-rename, thumbnail, and folder-removal regression."""
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
HOME = ROOT / "tests" / "_media_test_home"
MEDIA = ROOT / "tests" / "_media_test_files"
OUTSIDE = ROOT / "tests" / "_media_keep_outside.txt"
for path in (HOME, MEDIA):
    if path.exists():
        shutil.rmtree(path)
HOME.mkdir(parents=True)
(MEDIA / "nested" / "deeper").mkdir(parents=True)
OUTSIDE.write_text("This sentinel is outside the removable folder and must survive.", encoding="utf-8")
os.environ["SIM_HOME"] = str(HOME)

import imageio_ffmpeg
from fastapi import HTTPException
from fastapi.testclient import TestClient
from PIL import Image
from sim import api, captions, db, scanner, thumbs

ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
video_path = MEDIA / "sample.mp4"
subprocess.run([
    ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
    "-f", "lavfi", "-i", "testsrc2=size=320x240:rate=12",
    "-t", "2", "-c:v", "libx264", "-pix_fmt", "yuv420p",
    "-movflags", "+faststart", str(video_path),
], check=True, timeout=60)
image_path = MEDIA / "nested" / "changing.png"
Image.new("RGB", (96, 64), (240, 20, 20)).save(image_path)

audio_paths = {
    ".wav": MEDIA / "tone.wav",
    ".mp3": MEDIA / "nested" / "tone.mp3",
    ".flac": MEDIA / "nested" / "deeper" / "tone.flac",
    ".opus": MEDIA / "nested" / "deeper" / "tone.opus",
}
audio_codecs = {
    ".wav": ["-c:a", "pcm_s16le"],
    ".mp3": ["-c:a", "libmp3lame", "-b:a", "128k"],
    ".flac": ["-c:a", "flac"],
    ".opus": ["-c:a", "libopus", "-b:a", "64k"],
}
for index, (ext, path) in enumerate(audio_paths.items()):
    subprocess.run([
        ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
        "-f", "lavfi", "-i", f"sine=frequency={440 + index * 110}:duration=1",
        "-ar", "48000", "-ac", "1", *audio_codecs[ext], str(path),
    ], check=True, timeout=60)

db.init_db()
client = TestClient(api.app)


def scan_and_wait():
    thread, folder_id = scanner.add_folder(str(MEDIA), deep=True)
    thread.join(timeout=90)
    assert not thread.is_alive(), "Indexing did not finish"
    deadline = time.time() + 60
    while time.time() < deadline:
        rows = db.get_db().execute("SELECT id,thumb_state FROM images").fetchall()
        if rows and all(row["thumb_state"] == 1 for row in rows):
            return folder_id
        time.sleep(0.1)
    raise AssertionError([dict(row) for row in rows])


folder_id = scan_and_wait()
conn = db.get_db()
video_row = conn.execute("SELECT * FROM images WHERE path=?", (str(video_path),)).fetchone()
image_row = conn.execute("SELECT * FROM images WHERE path=?", (str(image_path),)).fetchone()
assert video_row and (video_row["width"], video_row["height"]) == (320, 240), dict(video_row)
assert video_row["ext"] == ".mp4" and image_row
video_id, image_id = video_row["id"], image_row["id"]
video_thumb = Path(thumbs.thumb_path(video_id))
assert video_thumb.exists() and video_thumb.stat().st_size > 100
shutil.copy2(video_thumb, HOME / "video-preview.webp")

listed = client.get("/api/images", params={"limit": 20})
assert listed.status_code == 200, listed.text
assert listed.json()["total"] == 6
assert {item["ext"] for item in listed.json()["items"]} == {".mp4", ".png", *audio_paths}
raw = client.get(f"/api/raw/{video_id}", headers={"Range": "bytes=0-99"})
assert raw.status_code == 206, (raw.status_code, raw.text)
assert raw.headers["content-type"].startswith("video/mp4")
assert len(raw.content) == 100 and raw.headers["content-range"].startswith("bytes 0-99/")

# Every supported audio format gets real generated WebP artwork and seekable audio.
audio_ids = []
for ext, path in audio_paths.items():
    row = conn.execute("SELECT * FROM images WHERE path=?", (str(path),)).fetchone()
    assert row and row["ext"] == ext, (ext, dict(row) if row else None)
    assert (row["width"], row["height"]) == (0, 0)
    audio_ids.append(row["id"])
    thumb = Path(thumbs.thumb_path(row["id"]))
    assert thumb.exists() and thumb.stat().st_size > 100
    with Image.open(thumb) as icon:
        assert icon.format == "WEBP" and icon.size == (256, 256)
    response = client.get(f"/api/raw/{row['id']}", headers={"Range": "bytes=0-99"})
    assert response.status_code == 206, (ext, response.status_code, response.text)
    assert response.headers["content-type"].startswith({
        ".wav": "audio/wav", ".mp3": "audio/mpeg",
        ".flac": "audio/flac", ".opus": "audio/ogg",
    }[ext])
    assert len(response.content) == 100
    assert response.headers["content-range"].startswith("bytes 0-99/")

# More than 500 IDs verifies chunking; audio/video never enter AI image jobs.
assert captions.image_only_ids([video_id] * 600 + audio_ids + [image_id]) == [image_id]
assert captions.status()["uncaptioned"] == 1
uncaptioned = client.get("/api/images", params={"view": "uncaptioned", "limit": 20}).json()
assert uncaptioned["total"] == 1 and uncaptioned["items"][0]["id"] == image_id

collection_id = conn.execute("INSERT INTO collections(name,created_at) VALUES('test',1)").lastrowid
conn.execute("INSERT INTO collection_items(collection_id,image_id) VALUES(?,?)", (collection_id, video_id))
conn.commit()

# A changed file with the same path and ID must get a fresh thumbnail.
old_thumb = Path(thumbs.thumb_path(image_id)).read_bytes()
Image.new("RGB", (96, 64), (20, 240, 20)).save(image_path)
changed_mtime = image_path.stat().st_mtime + 5
os.utime(image_path, (changed_mtime, changed_mtime))
scan_and_wait()
new_thumb_path = Path(thumbs.thumb_path(image_id))
new_thumb = new_thumb_path.read_bytes()
assert new_thumb != old_thumb, "Changed image kept a stale thumbnail"
with Image.open(new_thumb_path) as refreshed:
    red, green, blue = refreshed.convert("RGB").getpixel((10, 10))
    assert green > red * 3 and green > blue * 3, (red, green, blue)

# Renaming a nested folder really moves its subtree and remaps every database path.
nested_root = MEDIA / "nested"
renamed_root = MEDIA / "renamed"
nested_id = conn.execute("SELECT id FROM folders WHERE path=?", (str(nested_root),)).fetchone()[0]
before_folder_ids = {r[0] for r in conn.execute(
    "SELECT id FROM folders WHERE path=?", (str(nested_root),)).fetchall()}
before_folder_ids.add(conn.execute("SELECT id FROM folders WHERE path=?",
                                   (str(nested_root / "deeper"),)).fetchone()[0])
before_media = {r["path"]: r["id"] for r in conn.execute(
    "SELECT id,path FROM images WHERE folder_id IN (?,?)", tuple(before_folder_ids)).fetchall()}
assert len(before_media) == 4

invalid = client.post(f"/api/folders/{nested_id}/rename", json={"name": "bad/name"})
assert invalid.status_code == 400 and nested_root.exists()
(MEDIA / "taken").mkdir()
collision = client.post(f"/api/folders/{nested_id}/rename", json={"name": "taken"})
assert collision.status_code == 409 and nested_root.exists()
try:
    api._safe_folder_change_root(str(ROOT), "rename")
except HTTPException:
    pass
else:
    raise AssertionError("The application root was not protected from renaming")

# Trash references and overlapping scans must both block a path-changing rename.
conn.execute("UPDATE images SET trashed=1 WHERE id=?", (image_id,))
conn.commit()
trashed = client.post(f"/api/folders/{nested_id}/rename", json={"name": "renamed"})
assert trashed.status_code == 409 and nested_root.exists()
conn.execute("UPDATE images SET trashed=0 WHERE id=?", (image_id,))
conn.commit()
event = threading.Event()
active_thread = threading.Thread(target=event.wait, daemon=True)
active_thread.start()
scanner._jobs[str(nested_root)] = active_thread
try:
    busy = client.post(f"/api/folders/{nested_id}/rename", json={"name": "renamed"})
    assert busy.status_code == 409 and nested_root.exists()
finally:
    event.set()
    active_thread.join()
    scanner._jobs.clear()

renamed = client.post(f"/api/folders/{nested_id}/rename", json={"name": "renamed"})
assert renamed.status_code == 200, renamed.text
assert renamed.json()["updated_media"] == 4
assert not nested_root.exists() and renamed_root.is_dir()
assert conn.execute("SELECT path,name FROM folders WHERE id=?", (nested_id,)).fetchone()[:] == (str(renamed_root), "renamed")
for old_path, media_id in before_media.items():
    relative = Path(old_path).relative_to(nested_root)
    expected = str(renamed_root / relative)
    current = conn.execute("SELECT path FROM images WHERE id=?", (media_id,)).fetchone()[0]
    assert current == expected and Path(current).exists(), (old_path, current)
assert {r[0] for r in conn.execute("SELECT id FROM folders WHERE path IN (?,?)",
                                   (str(renamed_root), str(renamed_root / "deeper"))).fetchall()} == before_folder_ids
assert new_thumb_path.exists(), "Rename must preserve cached thumbnails and media IDs"
image_path = renamed_root / "changing.png"
audio_paths[".mp3"] = renamed_root / "tone.mp3"
audio_paths[".flac"] = renamed_root / "deeper" / "tone.flac"
audio_paths[".opus"] = renamed_root / "deeper" / "tone.opus"

# Library-only removal preserves every disk file and clears collection links.
response = client.post(f"/api/folders/{folder_id}/remove", json={"delete_files": False})
assert response.status_code == 200, response.text
assert response.json()["removed_media"] == 6
assert video_path.exists() and image_path.exists() and all(path.exists() for path in audio_paths.values())
assert conn.execute("SELECT COUNT(*) FROM images").fetchone()[0] == 0
assert conn.execute("SELECT COUNT(*) FROM collection_items").fetchone()[0] == 0
assert not video_thumb.exists() and not new_thumb_path.exists()

# Re-import, reject a wrong permanent-deletion confirmation, then delete only
# the generated test tree. The external sentinel must remain untouched.
folder_id = scan_and_wait()
wrong = client.post(f"/api/folders/{folder_id}/remove", json={
    "delete_files": True, "confirm_path": str(MEDIA / "wrong")})
assert wrong.status_code == 400 and MEDIA.exists()
assert conn.execute("SELECT COUNT(*) FROM images").fetchone()[0] == 6
try:
    api._safe_disk_root(str(ROOT))
except HTTPException:
    pass
else:
    raise AssertionError("The application root was not protected from deletion")

removed = client.post(f"/api/folders/{folder_id}/remove", json={
    "delete_files": True, "confirm_path": str(MEDIA)})
assert removed.status_code == 200, removed.text
assert removed.json()["disk_deleted"] is True
assert removed.json()["removed_media"] == 6
assert not MEDIA.exists() and OUTSIDE.exists()
assert conn.execute("SELECT COUNT(*) FROM images").fetchone()[0] == 0

# Parent and child scans both overlap a recursive removal.
event = threading.Event()
thread = threading.Thread(target=event.wait, daemon=True)
thread.start()
scanner._jobs[str(ROOT / "tests")] = thread
try:
    assert scanner.indexing_active(str(ROOT / "tests" / "example"))
    assert scanner.indexing_active(str(ROOT))
finally:
    event.set()
    thread.join()
    scanner._jobs.clear()

print("AUDIO + VIDEO + NESTED RENAME + THUMBNAILS + SAFE REMOVAL TESTS OK")
print("Video thumbnail kept for visual inspection:", HOME / "video-preview.webp")
