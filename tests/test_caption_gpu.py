"""Real GPU integration test: caption one generated image with a chosen model.

Run with the project venv:
  .venv/Scripts/python.exe tests/test_caption_gpu.py huihui-ai/Huihui-Qwen3-VL-2B-Instruct-abliterated
  .venv/Scripts/python.exe tests/test_caption_gpu.py internlm/CapRL-Qwen3VL-2B detailed
"""
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["SIM_HOME"] = str(ROOT / "tests" / "_caption_gpu_home")

from PIL import Image, ImageDraw
from sim import captions, config, db


model_id = sys.argv[1] if len(sys.argv) > 1 else config.CAPTION_MODEL_FAST
mode = sys.argv[2] if len(sys.argv) > 2 else "caption"
home = Path(os.environ["SIM_HOME"])
home.mkdir(parents=True, exist_ok=True)
image_path = home / "caption-test.png"
im = Image.new("RGB", (640, 480), (135, 206, 235))
draw = ImageDraw.Draw(im)
draw.rectangle((0, 300, 640, 480), fill=(80, 160, 70))
draw.ellipse((450, 50, 540, 140), fill=(255, 220, 70))
draw.rectangle((120, 180, 320, 360), fill=(190, 90, 70))
draw.polygon(((100, 190), (220, 90), (340, 190)), fill=(100, 60, 45))
im.save(image_path)

db.init_db()
conn = db.get_db()
conn.execute("INSERT OR IGNORE INTO folders(path,name) VALUES(?,?)", (str(home), home.name))
folder_id = conn.execute("SELECT id FROM folders WHERE path=?", (str(home),)).fetchone()[0]
conn.execute(
    "INSERT OR REPLACE INTO images(path,folder_id,name,ext,size,mtime,width,height) "
    "VALUES(?,?,?,?,?,?,?,?)",
    (str(image_path), folder_id, image_path.name, ".png", image_path.stat().st_size,
     image_path.stat().st_mtime, 640, 480))
conn.commit()
image_id = conn.execute("SELECT id FROM images WHERE path=?", (str(image_path),)).fetchone()[0]
job_id = captions.enqueue_caption([image_id], mode=mode, model_id=model_id)
print(f"Testing {model_id} on CUDA; job={job_id}", flush=True)

deadline = time.time() + 280
while time.time() < deadline:
    row = conn.execute(
        "SELECT status,done,total,message FROM jobs WHERE id=?", (job_id,)).fetchone()
    print(dict(row), flush=True)
    if row["status"] != "running":
        break
    time.sleep(2)
else:
    raise TimeoutError(f"Caption job {job_id} did not finish")

assert row["status"] == "done", dict(row)
result = conn.execute("SELECT caption,tags FROM images WHERE id=?", (image_id,)).fetchone()
assert result["caption"], dict(result)
print("GENERATED TEXT:", result["caption"], flush=True)
print("CUDA CAPTION TEST OK", flush=True)
