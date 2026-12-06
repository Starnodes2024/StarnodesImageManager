"""Word banks for the NSFW Random Prompt node (tuned for MOSS-Image).

MOSS-Image reads plain, descriptive English sentences - not tag lists -
so every phrase below is written to be slotted into a natural sentence.
All subjects are explicitly stated adults.
"""

# ---------------------------------------------------------------------------
# Global banks
# ---------------------------------------------------------------------------

STYLES = {
    "amateur": [
        "Amateur photo taken with a flash",
        "Candid phone photo",
        "Homemade snapshot",
    ],
    "anime": [
        "Anime illustration with clean cel shading",
        "Bold-line anime key visual",
        "Soft-shaded anime artwork",
    ],
    "hentai": [
        "Explicit hentai doujin artwork",
        "Smutty anime illustration with heavy shading",
        "Classic hentai anime style",
    ],
    "comic": [
        "Comic book art with bold ink lines",
        "Manga panel style illustration",
        "Graphic novel style artwork",
    ],
    "classical_painting": [
        "Classical oil painting",
        "Renaissance-style oil portrait",
        "Painterly old-master style artwork",
    ],
    "3d_render": [
        "Stylized 3D render",
        "CGI render with soft studio lighting",
    ],
    "cinematic": [
        "Cinematic film still",
        "Moody cinematic shot with shallow depth of field",
    ],
    "professional": [
        "Professional editorial photograph",
        "High-end art nude photograph",
    ],
    "film": [
        "Grainy 35mm film photograph",
        "Vintage film photo with soft halation",
    ],
    "webcam": [
        "Homemade webcam capture",
        "Late-night bedroom webcam photo",
    ],
}

FRAMING = [
    "Shot at eye level as a medium shot.",
    "The full body is visible in frame.",
    "A tight close-up fills the frame.",
    "The scene is seen from behind.",
    "Shot from a low angle.",
    "An over-the-shoulder view frames the action.",
    "The frame is in portrait orientation.",
    "A wide shot shows the whole room.",
]

# ---------------------------------------------------------------------------
# Subjects (all explicitly adult)
# ---------------------------------------------------------------------------

SUBJECTS = {
    "female": [
        "a nude woman in her early 20s",
        "a nude woman in her mid 20s",
        "a nude woman in her early 30s",
        "a curvy nude woman in her 30s",
        "a fit nude woman in her late 20s",
        "a petite nude woman in her early 20s",
        "a thick nude bbw woman in her 30s",
        "a mature nude woman in her 40s",
    ],
    "male": [
        "a naked man in his 20s",
        "a naked man in his 30s",
        "a naked man in his 40s",
        "a muscular nude man in his late 20s",
        "a lean athletic nude man in his 20s",
        "a hairy bear man in his 40s",
        "a shaved naked man in his early 30s",
    ],
    "couple": [
        "a nude couple in their late 20s",
        "a nude couple in their 30s",
        "a naked man and woman in their 30s",
        "a nude straight couple in their early 30s",
    ],
    "lesbian": [
        "two nude women in their 20s",
        "two nude women in their early 30s",
        "a lesbian couple in their 30s",
        "a couple of nude women in their 40s",
    ],
    "gay": [
        "two nude men in their 20s",
        "two nude men in their late 20s",
        "a gay couple in their 30s",
        "a naked man and his boyfriend in their 30s",
    ],
}

# ---------------------------------------------------------------------------
# Scene packs
# Each pack has "lighting", plus optional "solo" and "partner" position lists.
# Positions are verb phrases that complete the sentence:
#   "{style} of {subject} {position}."
# ---------------------------------------------------------------------------

FEMALE_PACKS = [
    {
        "lighting": [
            "warm bedside lamp light",
            "morning sun through sheer curtains",
            "dim nightstand light",
            "moonlight through the blinds",
        ],
        "solo": [
            "masturbating on a messy bed, fingers working between her wet folds",
            "edging herself on rumpled sheets with a small vibrating bullet",
            "pleasuring herself slowly in front of a full-length mirror",
            "spreading her legs on the bed and slipping two fingers inside herself",
        ],
        "partner": [
            "getting doggy style by a man on a messy bed with tangled sheets",
            "getting doggy style by a muscular man on a rumpled hotel bed",
            "getting missionary-fucked by a man who pins her wrists above her head",
            "riding a man hard on a bed, breasts bouncing with every slam",
            "getting bent over the headboard and rammed from behind by a man",
            "getting pinned down and fucked hard by a man",
        ],
    },
    {
        "lighting": [
            "steam-filled bathroom light",
            "cool bathroom light",
            "shower steam catching the light",
        ],
        "solo": [
            "washing herself under hot shower steam, one soapy hand sliding between her thighs",
            "edging against the bathroom mirror while she touches herself",
        ],
        "partner": [
            "getting fucked against the shower tiles by a man as water runs down her body",
            "bent over the bathroom sink while a man fucks her from behind",
            "riding a man in the steamy shower, gripping his shoulders",
        ],
    },
    {
        "lighting": [
            "dim living room light",
            "television glow in a dark room",
            "warm kitchen light",
            "morning light through the window",
        ],
        "solo": [
            "slowly grinding into a couch cushion while she works herself off",
        ],
        "partner": [
            "taking a quickie from a man bent over the couch armrest",
            "getting missionary-fucked by a man on a living room couch",
            "getting bent over the kitchen counter and fucked hard by a man",
            "pinned against the fridge while a man fucks her standing",
            "eating a man out on the kitchen floor",
            "riding a man on the couch while he grips her ass",
        ],
    },
    {
        "lighting": [
            "cold fluorescent light",
            "a single overhead bulb",
            "sauna heat haze",
        ],
        "solo": [
            "touching herself in a steamy sauna, glancing at the door",
        ],
        "partner": [
            "getting a quickie from a man pressed against a locker room wall",
            "bent over a bench in the empty gym locker room while a man fucks her",
            "sweaty sauna sex with a man on a wooden bench",
        ],
    },
    {
        "lighting": [
            "golden-hour sun",
            "moonlight",
            "soft dusk light",
            "camp lantern glow",
        ],
        "solo": [
            "playing herself on a secluded beach at dusk",
        ],
        "partner": [
            "getting doggy style by a man behind a dune at golden hour",
            "getting fucked by a man against a tent in a forest clearing",
            "taking a quickie from a man against a tree in a quiet park",
        ],
    },
    {
        "lighting": [
            "street light through the windows",
            "neon glow from outside",
            "faint dashboard light",
        ],
        "solo": None,
        "partner": [
            "getting a quickie from a man in the back seat of a parked car",
            "riding a man in the driver's seat, straddling him",
        ],
    },
    {
        "lighting": [
            "soft window light",
            "studio softbox light",
            "a single dramatic spotlight",
        ],
        "solo": [
            "posing naked in front of a mirror in a sunlit studio",
            "touching herself slowly for an art nude photoshoot",
        ],
        "partner": None,
    },
]

MALE_PACKS = [
    {
        "lighting": [
            "warm bedside lamp light",
            "morning sun through sheer curtains",
            "dim nightstand light",
        ],
        "solo": [
            "jerking off on a messy bed, fist working fast",
            "edging himself on rumpled sheets, teasing until he is aching",
            "stroking his straining cock in front of a full-length mirror",
        ],
        "partner": [
            "fucking a curvy woman doggy style on a messy bed",
            "nailing a woman from behind against the headboard",
            "making a woman ride him on a rumpled hotel bed",
            "eating a woman out on the bed until she is shaking",
            "giving a woman a rough missionary fuck",
        ],
    },
    {
        "lighting": [
            "steam-filled bathroom light",
            "shower steam catching the light",
        ],
        "solo": [
            "jerking off in the shower while steam fogs the glass",
        ],
        "partner": [
            "fucking a woman against the shower tiles",
            "eating a woman out in the steamy shower",
            "giving a woman a quickie under the hot water",
        ],
    },
    {
        "lighting": [
            "dim living room light",
            "warm kitchen light",
            "morning light through the window",
        ],
        "solo": None,
        "partner": [
            "nailing a woman bent over the kitchen counter",
            "pulling a woman against the wall for a rough fuck",
            "eating a woman out on the living room floor",
        ],
    },
    {
        "lighting": [
            "cold fluorescent light",
            "a single overhead bulb",
        ],
        "solo": [
            "touching himself in an empty gym locker room, glancing at the door",
        ],
        "partner": [
            "taking a quickie from a woman against a locker",
            "eating a woman's ass on a locker room bench",
        ],
    },
    {
        "lighting": [
            "golden-hour sun",
            "moonlight",
            "camp lantern glow",
        ],
        "solo": None,
        "partner": [
            "fucking a woman against a tree at a secluded beach",
            "giving a woman a quickie behind a dune",
        ],
    },
    {
        "lighting": [
            "street light through the windows",
            "neon glow from outside",
        ],
        "solo": None,
        "partner": [
            "pulling a woman into the back seat for a quickie",
            "eating a woman out in a parked car",
        ],
    },
    {
        "lighting": [
            "soft window light",
            "a single dramatic spotlight",
        ],
        "solo": [
            "admiring his own hard cock in the mirror while he strokes it",
        ],
        "partner": None,
    },
]

LESBIAN_PACKS = [
    {
        "lighting": [
            "warm bedside lamp light",
            "morning sun through sheer curtains",
            "moonlight through the blinds",
        ],
        "solo": [
            "playing herself on a messy bed, fingers slipping in and out",
        ],
        "partner": [
            "tongueing each other on tangled sheets",
            "eating the other woman out until she is sobbing and cumming",
            "grinding wet and open against the sheets",
            "fingering the other woman while she spreads wide on the bed",
            "scissoring under the blankets",
        ],
    },
    {
        "lighting": [
            "steam-filled bathroom light",
            "shower steam catching the light",
        ],
        "solo": None,
        "partner": [
            "shower sex against the tiles, soapy and slippery",
            "eating the other woman out in the steamy shower",
        ],
    },
    {
        "lighting": [
            "dim living room light",
            "television glow in a dark room",
        ],
        "solo": None,
        "partner": [
            "grinding on a couch, tongues and hands everywhere",
        ],
    },
    {
        "lighting": [
            "golden-hour sun",
            "soft dusk light",
            "sauna heat haze",
        ],
        "solo": None,
        "partner": [
            "making out and grinding on a secluded beach at dusk",
            "sauna sex on a wooden bench",
        ],
    },
]

GAY_PACKS = [
    {
        "lighting": [
            "warm bedside lamp light",
            "dim nightstand light",
        ],
        "solo": [
            "jerking off on a messy bed, glancing at the door",
        ],
        "partner": [
            "giving the other man a deep blow job on a messy bed",
            "fucking the other man missionary on the sheets",
            "nailing the other man doggy style against the headboard",
            "sucking each other off under tangled sheets",
            "edging each other on the bed",
        ],
    },
    {
        "lighting": [
            "steam-filled bathroom light",
        ],
        "solo": None,
        "partner": [
            "shower blow jobs under hot water",
            "fucking the other man against the shower tiles",
        ],
    },
    {
        "lighting": [
            "cold fluorescent light",
        ],
        "solo": None,
        "partner": [
            "a quickie against a locker room wall",
            "eating the other man's ass on a bench",
        ],
    },
    {
        "lighting": [
            "street light through the windows",
        ],
        "solo": None,
        "partner": [
            "a back seat quickie in a parked car",
        ],
    },
]

COUPLE_PACKS = [
    {
        "lighting": [
            "warm bedside lamp light",
            "morning sun through sheer curtains",
            "dim nightstand light",
        ],
        "solo": None,
        "partner": [
            "fucking each other doggy style on a messy bed",
            "making love missionary on rumpled sheets",
            "grinding and making out on the bed",
            "having rough sex against the headboard",
            "rough sex against the headboard",
        ],
    },
    {
        "lighting": [
            "steam-filled bathroom light",
            "shower steam catching the light",
        ],
        "solo": None,
        "partner": [
            "shower sex under hot running water",
            "a quickie in the steamy shower",
        ],
    },
    {
        "lighting": [
            "dim living room light",
            "warm kitchen light",
        ],
        "solo": None,
        "partner": [
            "fucking bent over the kitchen counter",
            "giving each other quickies against the fridge",
            "couch sex in a dim living room",
        ],
    },
    {
        "lighting": [
            "cold fluorescent light",
        ],
        "solo": None,
        "partner": [
            "giving each other quickies in an empty locker room",
            "sauna sex on a wooden bench",
        ],
    },
    {
        "lighting": [
            "golden-hour sun",
            "moonlight",
            "camp lantern glow",
        ],
        "solo": None,
        "partner": [
            "beach sex at golden hour",
            "giving each other quickies behind a tent in a forest clearing",
        ],
    },
    {
        "lighting": [
            "street light through the windows",
        ],
        "solo": None,
        "partner": [
            "giving each other quickies in the back seat of a parked car",
        ],
    },
]

PACKS = {
    "female": FEMALE_PACKS,
    "male": MALE_PACKS,
    "couple": COUPLE_PACKS,
    "lesbian": LESBIAN_PACKS,
    "gay": GAY_PACKS,
}

# ---------------------------------------------------------------------------
# Look / atmosphere sentences (sentence 2)
# ---------------------------------------------------------------------------

FEM_LOOK_SOLO = [
    "Her cheeks are flushed and her breathing is ragged.",
    "Her hair is a tangled mess and her skin glistens with sweat.",
    "She bites her lip, eyes half-closed with need.",
    "She digs her fingers into the sheets, back arched off the bed.",
]

FEM_LOOK_PARTNER = [
    "She digs her fingers into the mattress and arches her back.",
    "Hands grip her hips hard as the man drives into her.",
    "She spreads her legs wider, asking for more.",
    "The man tangles one hand in her hair and pulls her head back.",
]

MALE_LOOK_SOLO = [
    "His cock is straining and his gut is heaving.",
    "Veins run down his hard cock as his fist works fast.",
    "He is groaning, teeth bared, close to the edge.",
]

MALE_LOOK_PARTNER = [
    "He grips her hips and slams into her hard.",
    "His hands roam over her body, gripping harder.",
    "He leans down to bite her neck before he starts fucking her.",
]

COUPLE_LOOK = [
    "They are sweating, breathless, and moving faster.",
    "Skin slaps skin as they fuck harder.",
    "They are lost in each other, moaning into deep kisses.",
]

# ---------------------------------------------------------------------------
# Intensity detail sentences (sentence 3)
# ---------------------------------------------------------------------------

EXPLICIT_GENERIC = [
    "They are sweating and out of breath, fucking harder.",
    "She grinds back against him, both of them getting close.",
    "He pulls her close and kisses her hard, one hand sliding between her legs.",
    "The room fills with the sound of skin on skin.",
]

EXPLICIT_SOLO_F = [
    "She is breathing heavy, her fingers never stopping.",
    "Her hand works faster between her swelling folds.",
]

EXPLICIT_SOLO_M = [
    "He is panting, his fist moving faster and faster.",
    "His breath hitches as he edges closer and closer.",
]

HARDCORE_F_PARTNER = [
    "He pulls out at the last second and creams her pussy.",
    "She takes him deep on his cock, eyes watering, and keeps riding.",
    "He spans her ass as he slams into her from behind.",
    "He finishes with a heavy cumshot all over her stomach.",
    "He grips her throat as he fucks the breath out of her.",
]

HARDCORE_F_SOLO = [
    "She edges herself for minutes, teasing, before she finally cums hard and soaks the sheets.",
    "She cums with a silent gasp, trembling as her juices run down her thigh.",
]

HARDCORE_M_PARTNER = [
    "He cums deep inside her, filling her up.",
    "He blasts a messy cumshot across her stomach and breasts.",
    "He breeds her, slamming deep and groaning her name.",
]

HARDCORE_M_SOLO = [
    "He edges for minutes before unleashing a heavy cumshot all over his gut and down his abs.",
    "He cums with a groan, stringing it all over his flat stomach.",
]

HARDCORE_LESBIAN = [
    "One woman eats the other out until she is sobbing and cumming.",
    "They grind wet and open, tongues and fingers slipping.",
    "One of them finishes with her fingers, soaking the sheets.",
]

HARDCORE_GAY = [
    "He takes him deep, eyes watering, and keeps sucking.",
    "They fuck hard, skin slapping, groaning into each other's mouths.",
    "He cums down his throat after a rough session against the wall.",
]

HARDCORE_COUPLE = HARDCORE_F_PARTNER + HARDCORE_M_PARTNER

HARDCORE = {
    "female": {"solo": HARDCORE_F_SOLO, "partner": HARDCORE_F_PARTNER},
    "male": {"solo": HARDCORE_M_SOLO, "partner": HARDCORE_M_PARTNER},
    "lesbian": {"solo": HARDCORE_LESBIAN, "partner": HARDCORE_LESBIAN},
    "gay": {"solo": HARDCORE_GAY, "partner": HARDCORE_GAY},
    "couple": {"solo": None, "partner": HARDCORE_COUPLE},
}

EXPLICIT = {
    "female": {"solo": EXPLICIT_SOLO_F, "partner": EXPLICIT_GENERIC},
    "male": {"solo": EXPLICIT_SOLO_M, "partner": EXPLICIT_GENERIC},
    "lesbian": {"solo": None, "partner": EXPLICIT_GENERIC},
    "gay": {"solo": None, "partner": EXPLICIT_GENERIC},
    "couple": {"solo": None, "partner": EXPLICIT_GENERIC},
}

# ---------------------------------------------------------------------------
# Character banks: label -> gendered subject descriptors.
# A tuple is (female descriptor, male descriptor); a plain string applies to
# both. None means that gender has no matching option (falls back to the
# default subject bank). Descriptors complete the sentence "a nude {x} ..."
# ---------------------------------------------------------------------------

CREATURE_BANK = {
    # -- human variants ------------------------------------------------
    "human - blonde": ("blonde woman", "blonde man"),
    "human - brunette": ("brunette woman", "brunette man"),
    "human - redhead": ("redheaded woman", "redheaded man"),
    "human - ebony": ("ebony woman", "ebony man"),
    "human - asian": ("asian woman", "asian man"),
    "human - latina": ("latina woman", "latino man"),
    "human - middle eastern": ("middle eastern woman", "middle eastern man"),
    "human - south asian": ("indian woman", "indian man"),
    "human - milkgirl": ("milkgirl", None),
    "human - milfs": ("milf", None),
    "human - granny": ("adult granny woman", "silver fox man in his 50s"),
    "human - bbw": ("thick bbw woman", "chubby bear man"),
    "human - ssbbw": ("plus size ssbbw woman", "large big belly man"),
    "human - athletic": ("fit athletic woman", "fit athletic man"),
    "human - muscle bunny": ("muscular woman", "bodybuilder man"),
    "human - hairy bear": ("hairy woman", "hairy bear man"),
    "human - otter": ("slightly hairy woman", "slim otter man"),
    "human - twink": (None, "slender twink"),
    "human - femboy": (None, "femboy"),
    "human - shemale": ("shemale", None),
    "human - futa": ("futa", "futa"),
    "human - trans woman": ("trans woman", None),
    "human - goth": ("goth woman", "goth man"),
    "human - cosplayer": ("cosplayer", "cosplayer"),
    "human - biker": ("biker babe", "biker guy"),
    "human - office siren": ("office siren secretary", None),

    # -- mythology ----------------------------------------------------
    "myth - centaur": ("centaur woman", "centaur man"),
    "myth - minotaur": ("minotaur woman", "minotaur bull-man"),
    "myth - satyr": ("satyr woman", "horned satyr"),
    "myth - harpy": ("harpy", None),
    "myth - siren": ("siren", None),
    "myth - mermaid": ("mermaid", "merman"),
    "myth - naga": ("naga woman", "naga man"),
    "myth - lamia": ("lamia snake woman", None),
    "myth - drider": ("drider", None),
    "myth - arachne": ("arachne spider woman", None),
    "myth - medusa": ("medusa snake hair", None),
    "myth - sphinx": ("sphinx", None),
    "myth - valkyrie": ("armored valkyrie", None),
    "myth - angel": ("winged angel", None),
    "myth - fallen angel": (None, "winged fallen angel"),
    "myth - cyclops": (None, "cyclops"),
    "myth - pegasus": ("winged pegasus woman", None),
    "myth - phoenix": ("phoenix woman", None),

    # -- horror -------------------------------------------------------
    "horror - vampire": ("vampire woman", "vampire lord"),
    "horror - werewolf": ("werewolf woman", "werewolf man"),
    "horror - zombie": ("zombie woman", "zombie man"),
    "horror - ghoul": ("ghoul", "ghoul"),
    "horror - mummy": ("bandaged mummy woman", "bandaged mummy man"),
    "horror - witch": ("witch", None),
    "horror - banshee": ("wailing banshee", None),
    "horror - grim reaper": (None, "grim reaper"),
    "horror - demon": ("horned demon woman", "horned demon"),
    "horror - eldritch": ("tentacled eldritch horror", "tentacled eldritch horror"),
    "horror - deep one": ("deep one bride", None),
    "horror - ghost": ("possessed ghost woman", None),
    "horror - hellhound": ("hellhound woman", "black hellhound"),
    "horror - creepy clown": ("creepy clown woman", "creepy clown man"),
    "horror - slasher": (None, "masked slasher man"),
    "horror - xenomorph": ("xenomorph woman", "xenomorph"),

    # -- fantasy ------------------------------------------------------
    "fantasy - dark elf": ("dark elf woman", "dark elf man"),
    "fantasy - high elf": ("high elf woman", "high elf man"),
    "fantasy - wood elf": ("wood elf woman", "wood elf man"),
    "fantasy - half elf": ("half elf woman", "half elf man"),
    "fantasy - dwarf": ("dwarf woman", "bearded dwarf man"),
    "fantasy - goblin": ("goblin woman", "goblin man"),
    "fantasy - orc": ("orc woman", "brutal orc warlord"),
    "fantasy - half orc": ("half orc woman", "half orc man"),
    "fantasy - troll": ("troll woman", "brutal troll"),
    "fantasy - ogre": (None, "ogre"),
    "fantasy - giant": (None, "giant"),
    "fantasy - fairy": ("magical fairy", None),
    "fantasy - dark fairy": ("dark fairy", None),
    "fantasy - succubus": ("succubus", None),
    "fantasy - incubus": (None, "incubus"),
    "fantasy - sorceress": ("sorceress", None),
    "fantasy - wizard": (None, "archwizard"),
    "fantasy - dragon woman": ("dragon woman", None),
    "fantasy - dragonborn": (None, "dragonborn warrior"),
    "fantasy - kitsune": ("nine-tailed kitsune", None),
    "fantasy - yuki-onna": ("snow spirit woman", None),
    "fantasy - oni": ("oni demon woman", "oni demon"),
    "fantasy - djinn": ("desert djinn", "djinn"),
    "fantasy - catgirl": ("catgirl", None),
    "fantasy - bunny": ("bunny woman", None),
    "fantasy - merfolk": ("merfolk", None),

    # -- myth / horror / fantasy creatures --------------------------
}

SCENERY_BANK = [
    "in a secluded beach cove at night",
    "on a moonlit rooftop",
    "in a forest clearing",
    "inside a camping tent",
    "in a cozy mountain cabin",
    "in a steamy japanese onsen",
    "on a pirate ship deck",
    "in a medieval castle bedchamber",
    "in a dragon hoard cave",
    "in an elven treehouse",
    "in a witch cottage",
    "in a vampire gothic castle",
    "in a harem palace",
    "in a seedy love hotel room",
    "in a rain-slick alley",
    "in a neon cyberpunk apartment",
    "inside a space station module",
    "in an alien hive ship",
    "in a dungeon playroom",
    "in a candle-lit ritual chamber",
    "in a haunted victorian mansion",
    "in an abandoned hospital ward",
    "in a firehouse bunk room",
    "in a police station cell",
    "in a military barracks",
    "in a submarine bunk",
    "in a yacht cabin",
    "at a desert oasis camp",
    "in a jungle temple",
    "on a lighthouse gallery",
    "in a wild west saloon",
    "in a biker bar back room",
    "in a gym locker room",
    "in a sauna",
    "in a hot tub under the stars",
    "inside a parked car at a lookout",
    "in a backstage dressing room",
    "on a film set soundstage",
    "in an art model studio",
    "in a mirrored dance studio",
    "in a martial arts dojo",
    "in a classroom after hours",
    "in a corner office after hours",
    "in a library stacks room",
    "in a greenhouse conservatory",
    "in a steamy bathroom",
    "on a rainy fire escape",
    "in a swanky penthouse loft",
    "in a monastery cell",
    "at a shrine torii gate shore",
    "in a sacred stone circle",
    "in an orcish war camp",
    "in a goblin burrow",
    "in a dwarven forge hall",
    "in a viking longhouse",
    "in a samurai barracks",
    "in a ninja temple",
    "in a brothel parlor",
    "in a circus big top",
    "at a masquerade afterparty",
    "in a convention hotel suite",
    "in a music festival afterparty",
    "in an android charging bay",
    "in a mad scientist lab",
    "on an operating theater table",
    "in a space freighter berth",
    "on a snowy mountain summit",
    "at a beach bonfire",
    "in a jungle riverbank hut",
]

