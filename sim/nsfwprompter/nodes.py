"""ComfyUI custom node: random explicit NSFW prompt generator.

Builds natural-language scene descriptions (full sentences, not tag
lists) so it works with modern text-to-image models like MOSS-Image.
Every dropdown has a "random" option for fully randomized output.
"""

import random

from . import promptbanks


def _pick(seq):
    """Pick one item, or None for empty/None sequences."""
    if not seq:
        return None
    return random.choice(seq)


def _article(word):
    return "an" if word[:1].lower() in ("a", "e", "i", "o", "u") else "a"


def _creature_desc(key, want):
    """Resolve one creature slot into a subject phrase like
    'horned satyr' or 'curvy nude woman in her 30s' (humans get ages)."""
    f_v, m_v = promptbanks.CREATURE_BANK[key]
    variant = (f_v if want == "f" else m_v) or (m_v if want == "f" else f_v)
    if variant is None:
        variant = "woman" if want == "f" else "man"
    if key.startswith("human -"):
        low = variant.lower()
        if any(w in low for w in (" man", "guy", "bull", "bear")):
            variant += " " + _pick(["in his 20s", "in his 30s",
                                    "in his 40s", "in his late 20s"])
        else:
            variant += " " + _pick(["in her early 20s", "in her mid 20s",
                                    "in her early 30s", "in her late 30s",
                                    "in her 40s"])
    return variant


def _companion_desc(kind, key):
    """Pick the gendered variant that fits the kind of the scene."""
    f_v, m_v = promptbanks.CREATURE_BANK[key]
    if kind == "male" or kind == "lesbian":
        want = "f" if f_v else "m"
    else:
        want = "m" if m_v else "f"
    d = _creature_desc(key, want)
    return f"{_article(d)} {d}"


def _creature_subject(kind, creatures):
    """Turn character slots into (subject, [companion phrases])."""
    c = list(creatures or (None, None, None))
    if not any(c):
        return None, []

    comps = []
    subject = None
    if kind in ("female", "male"):
        want = "f" if kind == "female" else "m"
        if c[0]:
            d = _creature_desc(c[0], want)
            subject = f"{_article(d)} {d}"
        for k in (c[1], c[2]):
            if k:
                comps.append(_companion_desc(kind, k))
    else:
        defaults = {"lesbian": "a nude woman", "gay": "a naked man",
                    "couple": None}
        if kind == "couple":
            keys = [(c[0], "f"), (c[1], "m")]
            plain = ["a nude woman", "a naked man"]
        else:
            keys = [(c[0], "f" if kind == "lesbian" else "m"),
                    (c[1], "f" if kind == "lesbian" else "m")]
            plain = [defaults[kind]] * 2
        if any(keys):
            parts = []
            for key, want in keys:
                if key:
                    d = _creature_desc(key, want)
                    parts.append(f"{_article(d)} {d}")
                else:
                    parts.append(plain[len(parts)])
            subject = " and ".join(parts)
        if c[2]:
            comps.append(_companion_desc(kind, c[2]))
    return subject, comps


def build_prompt(kind, style, framing, intensity, max_sentences,
                 creatures=None, scenery=None):
    """Assemble a 1-3 sentence explicit scene description."""
    packs = promptbanks.PACKS.get(kind, [])
    if not packs:
        raise ValueError(f"unknown kind: {kind}")

    pack = random.choice(packs)

    # Sentence 1: style of subject + position (creature slots override).
    subject, comp_descs = _creature_subject(kind, creatures)
    if subject is None:
        subject = _pick(promptbanks.SUBJECTS[kind])
    if subject is None:
        raise ValueError(f"no subjects for kind: {kind}")

    style_word = _pick(promptbanks.STYLES.get(style, [])) or "photograph"
    framing_word = framing or _pick(promptbanks.FRAMING)
    if not str(framing_word).endswith("."):
        framing_word = str(framing_word) + "."

    # Decide solo vs partner for this pack.
    solo_pos = pack.get("solo")
    partner_pos = pack.get("partner")

    if solo_pos and partner_pos:
        go_solo = kind in ("female", "male") and random.random() < 0.4
    elif solo_pos:
        go_solo = True
    elif partner_pos:
        go_solo = False
    else:
        raise ValueError(f"pack has no positions for kind {kind}")

    if go_solo:
        position = _pick(solo_pos)
        sentence1 = f"{style_word}: {subject} {position}."
        look = _pick(promptbanks.FEM_LOOK_SOLO if kind == "female" else promptbanks.MALE_LOOK_SOLO)
    else:
        if partner_pos is None:
            raise ValueError(f"pack has no positions for kind {kind}")
        position = _pick(partner_pos)
        sentence1 = f"{style_word}: {subject} {position}."
        if kind == "female":
            look = _pick(promptbanks.FEM_LOOK_PARTNER)
        elif kind == "male":
            look = _pick(promptbanks.MALE_LOOK_PARTNER)
        else:
            look = _pick(promptbanks.COUPLE_LOOK)

    sentences = [sentence1]

    # Sentence 2: look / atmosphere.
    lighting = _pick(pack.get("lighting"))
    if lighting and look:
        sentences.append(f"{look} The room is lit by {lighting}.")
    elif lighting:
        sentences.append(f"The room is lit by {lighting}.")
    elif look:
        sentences.append(look)

    # Sentence 3: explicit / intensity detail.
    if intensity != "off":
        bank = promptbanks.HARDCORE if intensity == "hardcore" else promptbanks.EXPLICIT
        slot = "solo" if go_solo else "partner"
        detail = _pick(bank.get(kind, {}).get(slot))
        if detail is None:
            detail = _pick(promptbanks.EXPLICIT_GENERIC)
        if detail:
            sentences.append(detail)

    # Extras: companions and scenery sit right after the opening sentence,
    # on top of the core budget so look/intensity never get pushed out.
    extras = []
    if comp_descs:
        pron = {"female": "She", "male": "He"}.get(kind, "They")
        verb = "are" if pron == "They" else "is"
        extras.append(f"{pron} {verb} joined by {' and '.join(comp_descs)}.")
    if scenery:
        extras.append(f"The scene takes place {scenery}.")
    core = sentences
    sentences = [core[0]] + extras + core[1:]
    cap = max_sentences + len(extras)

    # Framing sentence goes last when it fits.
    if len(sentences) < cap and framing_word:
        sentences.append(framing_word)

    return " ".join(sentences[:cap])


def _resolve_random_choices(kind, style, framing, intensity):
    """Replace "random" dropdown values with concrete picks.

    Must be called AFTER seeding so output stays reproducible.
    """
    if kind == "random":
        kind = random.choice(list(promptbanks.PACKS.keys()))
    if style == "random":
        style = random.choice(list(promptbanks.STYLES.keys()))
    if framing == "random":
        framing = random.choice(promptbanks.FRAMING)
    if intensity == "random":
        intensity = random.choice(["explicit", "hardcore", "off"])
    return kind, style, framing, intensity


def _resolve_choice(value, options):
    """'random' picks one, 'none'/empty clears, anything else passes through."""
    if value in (None, "", "none"):
        return None
    if value == "random":
        return random.choice(options)
    return value


def random_prompt(kind="random", style="random", framing="random",
                  intensity="random", max_sentences=3, seed=None,
                  character_1="none", character_2="none", character_3="none",
                  scenery="none"):
    if seed is not None:
        random.seed(seed)
    kind, style, framing, intensity = _resolve_random_choices(
        kind, style, framing, intensity)
    characters = tuple(
        _resolve_choice(v, list(promptbanks.CREATURE_BANK.keys()))
        for v in (character_1, character_2, character_3)
    )
    sc = _resolve_choice(scenery, list(promptbanks.SCENERY_BANK))
    return build_prompt(kind, style, framing, intensity, max_sentences,
                        creatures=characters, scenery=sc)


NODE_CLASS_MAPPINGS = {}
NODE_DISPLAY_NAME_MAPPINGS = {}


class NSFWRandomPrompt:
    """Generate random explicit scene prompts for text-to-image models."""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "kind": (["random", "female", "male", "couple", "lesbian", "gay"],
                          {"default": "random"}),
                "intensity": (["random", "explicit", "hardcore", "off"],
                              {"default": "random"}),
                "max_sentences": ("INT", {"default": 3, "min": 1, "max": 4, "step": 1}),
            },
            "optional": {
                "style": (["random", "cinematic", "amateur", "professional",
                           "film", "webcam", "anime", "hentai", "comic",
                           "classical_painting", "3d_render"],
                          {"default": "random"}),
                "framing": (["random"] + list(promptbanks.FRAMING),
                            {"default": "random"}),
                "character_1": (["none", "random"]
                                + sorted(promptbanks.CREATURE_BANK.keys()),
                                {"default": "none"}),
                "character_2": (["none", "random"]
                                + sorted(promptbanks.CREATURE_BANK.keys()),
                                {"default": "none"}),
                "character_3": (["none", "random"]
                                + sorted(promptbanks.CREATURE_BANK.keys()),
                                {"default": "none"}),
                "scenery": (["none", "random"]
                            + list(promptbanks.SCENERY_BANK),
                            {"default": "none"}),
                "seed": ("INT", {"default": 0}),
            },
        }

    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("prompt",)
    FUNCTION = "generate"
    CATEGORY = "utils/NSFWPrompter"
    OUTPUT_NODE = True

    def generate(self, kind, intensity, max_sentences, style="random",
                 framing="random", character_1="none", character_2="none",
                 character_3="none", scenery="none", seed=0):
        prompt = random_prompt(kind=kind, style=style, framing=framing,
                               intensity=intensity, max_sentences=max_sentences,
                               character_1=character_1, character_2=character_2,
                               character_3=character_3, scenery=scenery,
                               seed=seed if seed != 0 else None)
        return (prompt,)


NODE_CLASS_MAPPINGS["NSFWRandomPrompt"] = NSFWRandomPrompt
NODE_DISPLAY_NAME_MAPPINGS["NSFWRandomPrompt"] = "NSFW Random Prompt"
