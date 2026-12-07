"""Extract embedded AI-generation metadata (prompts, seeds, models).

AI generators write their parameters directly into files:
- ComfyUI PNGs: tEXt chunk 'prompt' (full workflow JSON) + 'workflow'
- A1111/Forge PNGs: tEXt chunk 'parameters' ('Steps: 20, Sampler: ..., Seed: ..., Model: ...')
- A1111/Forge JPEGs: EXIF UserComment / Description
This gives perfect search without running any AI at all.
"""
import json
import re

_A1111_RE = {
    "gen_steps": re.compile(r"Steps:\s*(\d+)"),
    "gen_sampler": re.compile(r"Sampler:\s*([^,\n]+)"),
    "gen_seed": re.compile(r"Seed:\s*(\d+)"),
    "gen_model": re.compile(r"(?<!hash )Model:\s*([^,\n]+)"),
}

def _parse_a1111_params(params: str) -> dict:
    """'Steps: 20, Sampler: DPM++ 2M, Seed: 123, Model: foo.safetensors\n\nPrompt text...'
    Returns {model, seed, steps, sampler, gen_prompt}."""
    out = {}
    for key, rx in _A1111_RE.items():
        m = rx.search(params)
        if m:
            out[key] = m.group(1).strip()
    # A1111 puts the prompt after the first blank line
    parts = params.split("\n\n", 1)
    if len(parts) == 2 and parts[1].strip():
        out["gen_prompt"] = parts[1].strip()[:2000]
    return out

def _replay_prompt_generator(class_type: str, inputs: dict):
    """Deterministically re-run known runtime prompt-generator nodes.

    StarNodes workflows often wire prompt-builder nodes (e.g. NSFWRandomPrompt)
    into CLIPTextEncode — ComfyUI only stores the node SETTINGS in the PNG,
    not the generated text. These nodes are seeded and deterministic, so we
    can replay them to recover the EXACT prompt that was used.
    """
    if class_type == "NSFWRandomPrompt":
        try:
            from .nsfwprompter.nodes import random_prompt
            seed = inputs.get("seed")
            if not isinstance(seed, int) or seed == 0:
                return None  # unseeded run — text is not reproducible
            return random_prompt(
                kind=inputs.get("kind", "random"),
                style=inputs.get("style", "random"),
                framing=inputs.get("framing", "random"),
                intensity=inputs.get("intensity", "random"),
                max_sentences=inputs.get("max_sentences", 3),
                character_1=inputs.get("character_1", "none"),
                character_2=inputs.get("character_2", "none"),
                character_3=inputs.get("character_3", "none"),
                scenery=inputs.get("scenery", "none"),
                seed=seed)
        except Exception:
            return None
    return None


def _parse_comfy_prompt(info: dict) -> dict:
    """ComfyUI writes the whole API prompt graph as JSON under 'prompt'.
    The graph contains BOTH positive and negative CLIPTextEncode nodes —
    follow the KSampler's 'positive'/'negative' links to tell them apart."""
    out = {}
    try:
        graph = json.loads(info["prompt"])
    except (KeyError, ValueError):
        return out
    if not isinstance(graph, dict):
        return out

    def node_text(nid, depth=0):
        n = graph.get(str(nid))
        if not isinstance(n, dict) or depth > 6:
            return None
        ct = n.get("class_type", "")
        inputs = n.get("inputs", {})
        # 1) the node itself generates prompt text at runtime (StarNodes
        #    builders like NSFWRandomPrompt) — replay it if seeded
        gen = _replay_prompt_generator(ct, inputs)
        if gen:
            return gen.strip() or None
        # 2) static text input
        t = inputs.get("text")
        if isinstance(t, str):
            return t.strip() or None
        # 3) 'text' is a link to another node — follow that chain
        if isinstance(t, list) and depth < 6:
            deeper = node_text(t[0], depth + 1)
            if deeper:
                return deeper
        # 4) pass-through utility nodes (StarShowEverything, Reroute, ...):
        #    follow their single link input toward the text source
        if depth < 6 and (ct.startswith("Star") or ct in ("Reroute", "PrimitiveNode", "primitive_reroute")):
            for val in inputs.values():
                if isinstance(val, list) and len(val) == 2:
                    deeper = node_text(val[0], depth + 1)
                    if deeper:
                        return deeper
        return None

    checkpoints, all_texts, other_texts, samplers = [], [], [], []
    for node in graph.values():
        if not isinstance(node, dict):
            continue
        ct = node.get("class_type", "")
        inputs = node.get("inputs", {})
        if ct in ("CLIPTextEncode", "ConditioningSetArea") and isinstance(inputs.get("text"), str):
            all_texts.append(inputs["text"].strip())
        elif ct == "CheckpointLoaderSimple" and isinstance(inputs.get("ckpt_name"), str):
            checkpoints.append(inputs["ckpt_name"])
        elif ct.startswith("KSampler") or ct == "StarSampler":
            # KSampler, KSampler (Efficient), KSamplerAdvanced, StarSampler...
            # chained workflows have several — the one wired to real
            # text nodes is what we want; keep them all and pick below
            samplers.append(node)
        elif isinstance(inputs.get("text"), str) and inputs["text"].strip():
            # Other text-bearing nodes (easy showAnything, TextConcat parts,
            # WildcardProcessor with cached text, etc.) — collect as fallback
            other_texts.append(inputs["text"].strip())
    pos_text = neg_text = None
    pick = None
    for node in samplers:
        inputs = node.get("inputs", {})
        p = node_text(inputs["positive"][0]) if isinstance(inputs.get("positive"), list) and inputs["positive"] else None
        n = node_text(inputs["negative"][0]) if isinstance(inputs.get("negative"), list) and inputs["negative"] else None
        if p and n:
            pos_text, neg_text, pick = p, n, node
            break
        if (p or n) and pick is None:
            pos_text, neg_text, pick = p, n, node
    if pick is not None:
        inputs = pick.get("inputs", {})
        # NOTE: on KSampler (Efficient) 'sampler' is a node link (list),
        # not a name — only accept real strings/numbers
        steps = inputs.get("steps")
        seed = inputs.get("seed")
        sampler = inputs.get("sampler_name") or inputs.get("sampler")
        out["gen_steps"] = str(steps) if isinstance(steps, (int, str)) else None
        out["gen_seed"] = seed if isinstance(seed, int) else None
        out["gen_sampler"] = sampler if isinstance(sampler, str) else None
    # If the KSampler chain didn't resolve the positive text (e.g. it goes
    # through TextConcat -> WildcardProcessor which has no static text),
    # fall back to a heuristic scan of ALL text-bearing nodes including
    # non-CLIP nodes (easy showAnything, etc.).
    if not pos_text:
        NEG_MARKERS = {"ugly", "blurry", "bad quality", "worst quality", "bad hands",
                       "bad anatomy", "cartoon", "2d", "no holes", "blurry face",
                       "tattoo", "watermark", "low quality", "deformed", "disfigured"}
        def _looks_negative(t: str) -> bool:
            tl = t.lower()
            return sum(1 for m in NEG_MARKERS if m in tl) >= 3
        # Combine CLIP text nodes + other text nodes for fallback
        candidate_texts = all_texts + other_texts
        pos_fallback = [t for t in candidate_texts if not _looks_negative(t)]
        neg_fallback = [t for t in candidate_texts if _looks_negative(t)]
        if pos_fallback:
            pos_text = "\n".join(pos_fallback)[:2000]
        if neg_fallback and not neg_text:
            neg_text = neg_fallback[0][:2000]
    if pos_text:
        out["gen_prompt"] = pos_text[:2000]
        if neg_text:
            out["gen_negative"] = neg_text[:2000]
    elif all_texts:
        # no KSampler link found and heuristic didn't help — join everything
        out["gen_prompt"] = "\n".join(all_texts)[:2000]
    if checkpoints:
        out["gen_model"] = checkpoints[0]
    return out

def extract_meta(path: str) -> dict:
    """Return embedded generation metadata for still images only."""
    from . import config
    if config.is_video(path) or config.is_audio(path):
        return {}
    out = {}
    try:
        from PIL import Image
        with Image.open(path) as im:
            info = dict(im.info or {})
            fmt = im.format
            exif = None
            try:
                exif = im.getexif()
            except Exception:
                pass
        # ComfyUI 'prompt' chunk
        if "prompt" in info:
            out.update(_parse_comfy_prompt(info))
        # A1111 'parameters' chunk (PNG) or EXIF comment (JPEG)
        cand = info.get("parameters")
        if not cand and exif:
            for tag in (40095, 40096, 270, 37510):  # UserComment, Description, XPComment, ImageDescription
                v = exif.get(tag)
                if isinstance(v, str) and "Steps:" in v:
                    cand = v
                    break
            uc = exif.get_ifd(0x8769).get(40095) if exif else None  # Exif.UserComment
            if not cand and isinstance(uc, (bytes, str)):
                if isinstance(uc, bytes):
                    for enc in ("utf-8", "utf-16", "latin-1"):
                        try:
                            cand = uc.decode(enc)
                            break
                        except Exception:
                            continue
                else:
                    cand = uc
        if cand:
            parsed = _parse_a1111_params(str(cand))
            for k, v in parsed.items():
                if k not in out and v:
                    out[k] = v
        if "gen_seed" in out:
            try:
                out["gen_seed"] = int(out["gen_seed"])
            except (TypeError, ValueError):
                out["gen_seed"] = None
        return {k: v for k, v in out.items() if v not in (None, "")}
    except Exception:
        return {}

def image_size(path: str):
    """Read still-image/video dimensions; audio needs no visual dimensions."""
    from . import config
    try:
        if config.is_audio(path):
            return 0, 0
        if config.is_video(path):
            from . import video
            return video.probe(path)
        from PIL import Image
        with Image.open(path) as im:
            return im.width, im.height
    except Exception:
        return 0, 0
