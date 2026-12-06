"""Native Qwen3-VL and SmolVLM captioning with no external server.

All models use native Transformers implementations — no trust_remote_code,
Florence compatibility shims, or FlashAttention package. The selected model
downloads only on its first real caption job, then stays warm. A single
background worker drains the queue without blocking the UI.
"""
import queue
import re
import sys
import threading
import time
from . import db, config

_q: "queue.Queue[tuple]" = queue.Queue()
_worker: threading.Thread | None = None
_lock = threading.Lock()
_state = {"model": None, "processor": None, "model_id": None, "loading": False, "gpu": "none", "model_type": None}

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
    """Load a supported native Qwen3-VL, CapRL, or SmolVLM checkpoint."""
    import torch
    from transformers import AutoProcessor, Qwen3VLForConditionalGeneration
    t0 = time.time()
    model_type = "smolvlm" if model_id in config.CAPTION_MODEL_SMOL_IDS else "qwen3vl"
    db.log(f"Loading native {model_type} caption model {model_id} ...")
    processor_args = {"cache_dir": str(config.MODELS_DIR)}
    if model_type == "qwen3vl":
        processor_args["max_pixels"] = 768 * 768
    else:
        from transformers import SmolVLMForConditionalGeneration
    processor = AutoProcessor.from_pretrained(model_id, **processor_args)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    if device == "cuda":
        dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
    else:
        dtype = torch.float32
    model_class = (SmolVLMForConditionalGeneration if model_type == "smolvlm"
                   else Qwen3VLForConditionalGeneration)
    model = model_class.from_pretrained(
        model_id, cache_dir=str(config.MODELS_DIR), dtype=dtype,
        attn_implementation="sdpa")
    model.to(device).eval()
    _state.update(model=model, processor=processor, model_id=model_id,
                  loading=False, gpu=device, model_type=model_type)
    # ROCm's HIP layer exposes the torch.cuda API - label it honestly in logs.
    label = f"{device} (AMD ROCm)" if device == "cuda" and getattr(torch.version, "hip", None) else device
    memory = f" | VRAM: {torch.cuda.memory_allocated()/1e9:.2f} GB" if device == "cuda" else ""
    db.log(f"Caption model ready on {label} in {time.time()-t0:.1f}s{memory}")

def _ensure_model(model_id: str):
    if _state["loading"]:
        return
    if _state["model"] is not None and _state["model_id"] == model_id:
        return
    # Release the previous model before loading another one. In particular, a
    # failed model switch must not leave the old model occupying VRAM.
    if _state["model"] is not None:
        _state.update(model=None, processor=None, model_id=None, gpu="none")
        import gc
        gc.collect()
        if "torch" in sys.modules:
            import torch
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
    _state["loading"] = True
    try:
        _load_model(model_id)
    finally:
        _state["loading"] = False

def _run_worker():
    while True:
        task = _q.get()
        try:
            _handle(task)
        except Exception as e:
            # Never leave a job looking queued/running forever. The detailed
            # traceback goes to app.log; the actionable message goes to the UI.
            import traceback
            db.log(f"caption worker error:\n{traceback.format_exc()}")
            msg = (str(e).strip() or e.__class__.__name__)[:500]
            label = "NSFW rating" if task[4] == "nsfw" else "Captioning"
            try:
                db.job_finish(task[0], status="error", message=f"{label} failed: {msg}")
            except Exception as db_error:
                db.log(f"could not update failed job {task[0]}: {db_error}")
        finally:
            _q.task_done()

def _handle(task):
    job_id, ids, mode, model_id, kind = task
    if kind == "nsfw":
        _run_nsfw(job_id, ids)
        return
    db.job_update(job_id, message=f"Loading model: {model_id} (first use downloads it)")
    _ensure_model(model_id)
    model, processor = _state["model"], _state["processor"]
    if model is None:
        db.job_finish(job_id, status="error", message="Model load failed; see app.log")
        return
    db.job_update(job_id, message=f"Captioning with {model_id} on {_state['gpu']}")
    import torch
    from PIL import Image
    conn = db.get_db()
    # The custom prompt is a real system prompt for every supported model.
    custom_prompt = db.get_setting("caption_prompt", "")
    if not custom_prompt:
        custom_prompt = ("You are an image captioning assistant. Focus on characters, "
                         "scene, colors, composition, style, image quality, and artistic elements.")
    do_tags = mode == "tags"
    done = 0
    succeeded = 0
    failed = 0
    for img_id in ids:
        row = conn.execute("SELECT path, caption FROM images WHERE id=?", (img_id,)).fetchone()
        if row is None:
            done += 1
            failed += 1
            db.job_update(job_id, done=done)
            continue
        path = row["path"]
        try:
            text, tags = None, None
            with Image.open(path) as im:
                im = im.convert("RGB")
                label, score = _classify_nsfw(_ensure_nsfw(), im)  # rate every image
                im.thumbnail((768, 768))  # processor also caps total pixels

                if do_tags:
                    system_prompt = "You are an image tagging assistant. Return only a comma-separated list."
                    user_prompt = ("List 5 to 10 key subjects, objects, and scene elements as short tags. "
                                   "Output ONLY comma-separated tags, with no sentences or explanation. "
                                   "Example: house, sun, sky, grass")
                else:
                    system_prompt = custom_prompt
                    user_prompt = ("Write one concise caption for this image." if mode == "caption"
                                   else "Describe this image in detail.")
                if _state["model_type"] == "smolvlm":
                    # SmolVLM2's chat template has no system role. Put the
                    # complete instruction in its user turn instead of dropping it.
                    messages = [{"role": "user", "content": [
                        {"type": "image", "image": im},
                        {"type": "text", "text": f"{system_prompt}\n{user_prompt}"},
                    ]}]
                else:
                    messages = [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": [
                            {"type": "image", "image": im},
                            {"type": "text", "text": user_prompt},
                        ]},
                    ]
                inputs = processor.apply_chat_template(
                    messages, tokenize=True, add_generation_prompt=True,
                    return_dict=True, return_tensors="pt")
                inputs = {
                    k: (v.to(_state["gpu"], dtype=model.dtype) if v.is_floating_point()
                        else v.to(_state["gpu"]))
                    for k, v in inputs.items()
                }
                max_tok = 96 if do_tags else int(db.get_setting("caption_max_tokens", "") or 256)
                with torch.inference_mode():
                    generated = model.generate(
                        **inputs, max_new_tokens=max_tok, num_beams=1, do_sample=False)
                generated = [
                    out_ids[len(in_ids):]
                    for in_ids, out_ids in zip(inputs["input_ids"], generated)
                ]
                text = processor.batch_decode(
                    generated, skip_special_tokens=True,
                    clean_up_tokenization_spaces=False)[0].strip()
                text = re.sub(r'<\|.*?\|>', '', text).strip()
                if not text:
                    raise RuntimeError("The model returned an empty caption")
                if do_tags:
                    tags = text.replace("\n", ",")[:500] or None
            if tags is not None:
                conn.execute("UPDATE images SET caption=?, tags=?, nsfw=?, nsfw_score=? WHERE id=?",
                             (text, tags, label, score, img_id))
            else:
                conn.execute("UPDATE images SET caption=?, nsfw=?, nsfw_score=? WHERE id=?",
                             (text, label, score, img_id))
            conn.commit()
            succeeded += 1
        except Exception as e:
            failed += 1
            db.log(f"caption failed id={img_id}: {e}")
        done += 1
        # Caption inference is slow enough that a small SQLite update per image
        # is negligible, and it gives the user continuous, truthful progress.
        db.job_update(job_id, done=done)
    message = f"Captioned {succeeded} images ({mode})"
    if failed:
        message += f"; {failed} failed"
    db.job_finish(job_id, status="error" if failed and not succeeded else "done", message=message)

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
    model_id = config.normalize_caption_model(
        model_id or db.get_setting("caption_model", ""))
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
