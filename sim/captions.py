"""Captioning worker: Florence-2 and Qwen2.5-VL loaded IN-PROCESS (no Ollama, no server).

Model loads lazily on first use (~0.5 GB VRAM base, ~1.5 GB large for Florence-2,
~6 GB for Qwen2.5-VL-3B in fp16), stays warm, and a single background thread drains
the job queue so the UI never blocks.

Florence-2 supports: <CAPTION> (short, fast), <DETAILED_CAPTION>, and
<OPEN_VOCABULARY_DETECTION> -> auto tags (subject, objects, scene words).

Qwen2.5-VL provides higher quality detailed captions with better understanding
of composition, style, and artistic elements.

Caption prompts can be customized in Settings -> Caption Prompt.
"""
import queue
import threading
import time
import sys
import types
import importlib.machinery
import os
import json
from . import db, config

# Stub flash_attn so Florence-2's remote code passes the import check
# (we use eager attention, not flash_attn, but the check_imports() gate
#  requires the module to exist)
if "flash_attn" not in sys.modules:
    _fa = types.ModuleType("flash_attn")
    _fa.__spec__ = importlib.machinery.ModuleSpec("flash_attn", loader=None)
    sys.modules["flash_attn"] = _fa

_q: "queue.Queue[tuple]" = queue.Queue()
_worker: threading.Thread | None = None
_lock = threading.Lock()
_state = {"model": None, "processor": None, "model_id": None, "loading": False, "gpu": "none", "model_type": "florence"}

# --- NSFW/SFW classifier (separate tiny model, kept warm, CPU-friendly) -----
_nsfw = {"pipe": None, "loading": False}

def _ensure_nsfw():
    """Load the NSFW classifier once. Returns the pipeline, or False on failure."""
    if _nsfw["pipe"] is not None or _nsfw["loading"]:
        return _nsfw["pipe"]
    _nsfw["loading"] = True
    try:
        import torch
        from transformers import pipeline
        dev = "cuda" if torch.cuda.is_available() else "cpu"
        _nsfw["pipe"] = pipeline("image-classification", model=config.NSFW_MODEL,
                                 device=0 if dev == "cuda" else -1)
        db.log(f"NSFW classifier ready on {dev}")
    except Exception as e:
        db.log(f"NSFW classifier load failed: {e}")
        _nsfw["pipe"] = False
    finally:
        _nsfw["loading"] = False
    return _nsfw["pipe"]

def _classify_nsfw(pipe, im):
    """Returns (label, score); label is 'nsfw' or 'normal'. (None, None) on error."""
    if not pipe:
        return None, None
    try:
        top = pipe(im.convert("RGB"))[0]
        return top["label"], round(float(top["score"]), 4)
    except Exception as e:
        db.log(f"nsfw classify failed: {e}")
        return None, None

def _load_model(model_id: str):
    """Load Florence-2 model (original)."""
    global _worker
    import torch
    from transformers import AutoProcessor, AutoModelForCausalLM
    t0 = time.time()
    db.log(f"Loading caption model {model_id} ...")
    processor = AutoProcessor.from_pretrained(model_id, trust_remote_code=True)
    model = AutoModelForCausalLM.from_pretrained(
        model_id, trust_remote_code=True,
        torch_dtype=torch.float16 if torch.cuda.is_available() else torch.float32)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model.to(device).eval()
    _state.update(model=model, processor=processor, model_id=model_id,
                  loading=False, gpu=device, model_type="florence")
    # ROCm's HIP layer exposes the torch.cuda API - label it honestly in logs
    label = f"{device} (AMD ROCm)" if device == "cuda" and getattr(torch.version, "hip", None) else device
    db.log(f"Caption model ready on {label} in {time.time()-t0:.1f}s | VRAM: {torch.cuda.memory_allocated()/1e9:.2f} GB")

def _load_qwen_model(model_id: str):
    """Load Qwen2.5-VL model for higher quality detailed captions."""
    global _worker
    import torch
    from transformers import AutoProcessor, Qwen2_5_VLForConditionalGeneration
    t0 = time.time()
    db.log(f"Loading Qwen-VL caption model {model_id} ...")
    processor = AutoProcessor.from_pretrained(model_id, trust_remote_code=True)
    model = Qwen2_5_VLForConditionalGeneration.from_pretrained(
        model_id, trust_remote_code=True,
        torch_dtype=torch.float16 if torch.cuda.is_available() else torch.float32)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model.to(device).eval()
    _state.update(model=model, processor=processor, model_id=model_id,
                  loading=False, gpu=device, model_type="qwen")
    label = f"{device} (AMD ROCm)" if device == "cuda" and getattr(torch.version, "hip", None) else device
    db.log(f"Qwen-VL caption model ready on {label} in {time.time()-t0:.1f}s | VRAM: {torch.cuda.memory_allocated()/1e9:.2f} GB")

def _ensure_model(model_id: str):
    if _state["loading"]:
        return
    if _state["model"] is not None and _state["model_id"] == model_id:
        return
    _state["loading"] = True
    try:
        # Use Qwen for detailed captions if requested, otherwise Florence-2
        if 'qwen' in model_id.lower():
            _load_qwen_model(model_id)
        else:
            _load_model(model_id)
    finally:
        _state["loading"] = False

def _run_worker():
    while True:
        task = _q.get()
        try:
            _handle(task)
        except Exception as e:
            db.log(f"caption worker error: {e}")
        finally:
            _q.task_done()

def _handle(task):
    job_id, ids, mode, model_id, kind = task
    if kind == "nsfw":
        _run_nsfw(job_id, ids)
        return
    _ensure_model(model_id)
    model, processor = _state["model"], _state["processor"]
    if model is None:
        db.job_finish(job_id, status="error", message="model load failed")
        return
    import torch
    conn = db.get_db()
    # Determine which model family we're using
    is_qwen = 'qwen' in model_id.lower()
    # Get custom caption prompt from settings, or use default
    custom_prompt = db.get_setting("caption_prompt", "")
    if not custom_prompt:
        custom_prompt = "Describe this image in detail, focusing on: characters, scene, colors, composition, style, image quality, and artistic elements."
    task_prompt = {"caption": "<CAPTION>", "detailed": "<MORE_DETAILED_CAPTION>"}.get(mode, "<CAPTION>")
    do_tags = mode == "tags"
    done = 0
    for img_id in ids:
        row = conn.execute("SELECT path, caption FROM images WHERE id=?", (img_id,)).fetchone()
        if row is None:
            continue
        path = row["path"]
        try:
            from PIL import Image
            import re
            text, tags = None, None
            with Image.open(path) as im:
                im = im.convert("RGB")
                label, score = _classify_nsfw(_ensure_nsfw(), im)  # rate every image
                im.thumbnail((768, 768))  # enough for most models, saves time
                
                if is_qwen:
                    # Qwen2.5-VL uses chat template with proper conversation format
                    if do_tags:
                        # Simpler prompt for tags
                        messages = [{
                            "role": "user",
                            "content": [
                                {"type": "image", "image": im},
                                {"type": "text", "text": "List the key subjects, objects, and scene elements in this image as a comma-separated list."}
                            ]
                        }]
                    else:
                        # User-editable system prompt from settings (Qwen path)
                        messages = [
                            {"role": "system", "content": custom_prompt},
                            {"role": "user", "content": [
                                {"type": "image", "image": im},
                                {"type": "text", "text": custom_prompt}]}]
                    
                    inputs = processor(text=messages, images=im, return_tensors="pt", padding=True)
                    inputs = {k: (v.half().to(_state["gpu"]) if v.is_floating_point() else v.to(_state["gpu"]))
                              for k, v in inputs.items()}
                    max_tok = int(db.get_setting("caption_max_tokens", "") or 256)
                    with torch.inference_mode():
                        gen = model.generate(**inputs, max_new_tokens=max_tok, num_beams=1, do_sample=False)
                    gen = gen[:, inputs["input_ids"].shape[1]:]  # drop prompt tokens
                    text = processor.batch_decode(gen, skip_special_tokens=True)[0].strip()
                    # Clean up any prompt artifacts or control tokens
                    text = re.sub(r'<\|.*?\|>', '', text).strip()
                else:
                    # Florence-2 path (original)
                    inputs = processor(images=im, text=task_prompt, return_tensors="pt")
                    inputs = {k: (v.half().to(_state["gpu"]) if k == "pixel_values" else v.to(_state["gpu"]))
                              for k, v in inputs.items()}
                    with torch.inference_mode():
                        gen = model.generate(**inputs, max_new_tokens=128 if mode == "detailed" else 40,
                                             num_beams=1, do_sample=False)
                    text = processor.batch_decode(gen, skip_special_tokens=True)[0].strip()
                    # strip the task token if echoed back
                    for tok in ("<CAPTION>", "<DETAILED_CAPTION>", "<MORE_DETAILED_CAPTION>", "<OPEN_VOCABULARY_DETECTION>"):
                        text = text.replace(tok, "").strip()
                if do_tags:
                    inputs = processor(images=im, text="<OPEN_VOCABULARY_DETECTION>", return_tensors="pt")
                    inputs = {k: (v.half().to(_state["gpu"]) if k == "pixel_values" else v.to(_state["gpu"]))
                              for k, v in inputs.items()}
                    with torch.inference_mode():
                        gen = model.generate(**inputs, max_new_tokens=96, num_beams=1, do_sample=False)
                    det = processor.batch_decode(gen, skip_special_tokens=True)[0]
                    found = re.findall(r"\{[^}]*?\}", det)
                    words = set()
                    for f in found:
                        parts = f.split(":")
                        if len(parts) > 1:
                            words.update(w.strip(' "') for w in parts[1].split(",") if w.strip(' "'))
                    tags = ",".join(sorted(words))[:500] or None
            if tags is not None:
                conn.execute("UPDATE images SET caption=?, tags=?, nsfw=?, nsfw_score=? WHERE id=?",
                             (text, tags, label, score, img_id))
            else:
                conn.execute("UPDATE images SET caption=?, nsfw=?, nsfw_score=? WHERE id=?",
                             (text, label, score, img_id))
            conn.commit()
        except Exception as e:
            db.log(f"caption failed id={img_id}: {e}")
        done += 1
        if done % 10 == 0:
            db.job_update(job_id, done=done)
    db.job_finish(job_id, message=f"Captioned {done} images ({mode})")

def _run_nsfw(job_id: int, ids: list[int]):
    """Classify-only job: rate images NSFW/SFW without touching captions."""
    pipe = _ensure_nsfw()
    if not pipe:
        db.job_finish(job_id, status="error", message="NSFW classifier unavailable")
        return
    conn = db.get_db()
    done = 0
    for img_id in ids:
        row = conn.execute("SELECT path FROM images WHERE id=?", (img_id,)).fetchone()
        if row:
            try:
                from PIL import Image
                with Image.open(row["path"]) as im:
                    label, score = _classify_nsfw(pipe, im)
                if label:
                    conn.execute("UPDATE images SET nsfw=?, nsfw_score=? WHERE id=?",
                                 (label, score, img_id))
                    conn.commit()
            except Exception as e:
                db.log(f"nsfw failed id={img_id}: {e}")
        done += 1
        if done % 25 == 0:
            db.job_update(job_id, done=done)
    db.job_finish(job_id, message=f"Rated {done} images (NSFW/SFW)")

def enqueue_nsfw(ids: list[int]) -> int:
    """Queue an NSFW/SFW classification-only job. Returns job id."""
    return enqueue_caption(ids, mode="nsfw", model_id="", kind="nsfw")

def enqueue_caption(ids: list[int], mode: str = "caption",
                    model_id: str | None = None, kind: str = "caption") -> int:
    """Queue a caption job. mode: caption | detailed | tags. Returns job id."""
    global _worker
    if not model_id:
        model_id = db.get_setting("caption_model", "") or config.CAPTION_MODEL_DEFAULT
    with _lock:
        if _worker is None or not _worker.is_alive():
            _worker = threading.Thread(target=_run_worker, daemon=True, name="sim-caption")
            _worker.start()
    conn = db.get_db()
    cur = conn.execute(
        "INSERT INTO jobs(kind,status,total,done,started_at,updated_at,message) "
        "VALUES(?,?,?,?,?,?,'queued')",
        (kind, 'running', len(ids), 0, time.time(), time.time()))
    conn.commit()
    job_id = cur.lastrowid
    _q.put((job_id, ids, mode, model_id, kind))
    return job_id

def enqueue_all_uncaptioned(mode: str = "caption",
                            model_id: str = config.CAPTION_MODEL_DEFAULT,
                            limit: int = 0) -> int | None:
    conn = db.get_db()
    q = ("SELECT id FROM images WHERE (caption IS NULL OR caption='') AND trashed=0 ORDER BY id")
    if limit:
        q += f" LIMIT {int(limit)}"
    ids = [r[0] for r in conn.execute(q).fetchall()]
    if not ids:
        return None
    return enqueue_caption(ids, mode, model_id)

def status() -> dict:
    conn = db.get_db()
    row = conn.execute("SELECT * FROM jobs WHERE kind='caption' ORDER BY id DESC LIMIT 1").fetchone()
    out = {"gpu": _state["gpu"], "model": _state["model_id"], "loading": _state["loading"]}
    if row:
        out.update({"job_id": row["id"], "status": row["status"], "total": row["total"],
                    "done": row["done"], "message": row["message"]})
    else:
        out.update({"status": "idle", "total": 0, "done": 0})
    conn_row = conn.execute(
        "SELECT COUNT(*) c, SUM(CASE WHEN caption IS NOT NULL AND caption!='' THEN 1 ELSE 0 END) d "
        "FROM images WHERE trashed=0").fetchone()
    out["uncaptioned"] = (conn_row["c"] or 0) - (conn_row["d"] or 0)
    return out
