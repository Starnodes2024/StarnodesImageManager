"""Regression test: a worker exception must finish the job as an error."""
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["SIM_HOME"] = str(ROOT / "tests" / "_caption_worker_home")

from sim import captions, db


db.init_db()


def fail_load(task):
    raise RuntimeError("torchvision is missing (simulated)")


captions._handle = fail_load
job_id = captions.enqueue_caption([123], model_id="huihui-ai/Huihui-Qwen3-VL-2B-Instruct-abliterated")
for _ in range(50):
    row = db.get_db().execute(
        "SELECT status, message FROM jobs WHERE id=?", (job_id,)).fetchone()
    if row["status"] != "running":
        break
    time.sleep(0.1)

assert row["status"] == "error", dict(row)
assert "torchvision is missing" in row["message"], dict(row)
print("CAPTION WORKER ERROR REPORTING OK:", row["message"])
