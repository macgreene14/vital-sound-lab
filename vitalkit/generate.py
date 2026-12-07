#!/usr/bin/env python3
"""Generate a large palette of distinct presets by combining the vocabularies.

    python3 generate.py            # 100 presets into Presets/Lab/
    python3 generate.py -n 30      # fewer
    python3 generate.py --clean    # wipe Presets/Lab/ first

Three vocabularies compose, each supplying a different layer:

    genres      architecture  -- oscillators, filters, signature routing
    archetype   role          -- envelope shape, polyphony, register
    lofi        treatment     -- hiss, drift, bandlimit, grit
    spectral    capability    -- spectral morph, phase distortion, extra filters

Plus a seeded wavetable family, so the raw harmonic content differs too.

**What this is and isn't.** These are exploration, not finished patches. Nothing
here has been heard -- Vital's headless renderer is broken, so there is no way
to audition 100 presets automatically. What *is* guaranteed: every one satisfies
Vital's loader, every parameter and modulation endpoint resolves, and no two are
within `MIN_DISTANCE` of each other in parameter space. Uniqueness is measured,
not asserted.

Generated presets are gitignored. `lab-seeds.json` records the recipe for each
one, so any keeper is reproducible and can be promoted to a real hand-tuned
recipe in `recipes/`.
"""

import argparse
import json
import math
import random
import shutil
import sys
from pathlib import Path

from vitalkit import genres, lofi, project, spectral
from vitalkit.preset import build
from vitalkit.samples import sine, white_noise
from vitalkit.units import hz_to_semitones, seconds_to_env
from vitalkit.validate import validate
from vitalkit.waves import harmonic_wave, wave_source

PROJECT = project.find_project()
LAB_DIR = project.lab_dir(PROJECT)
SEEDS_PATH = project.seeds_path(PROJECT)

# Minimum euclidean distance in normalised feature space between any two
# accepted presets. Tuned so 100 fit comfortably; raise it and the generator
# has to work harder (and will eventually run out of room).
MIN_DISTANCE = 0.55
MAX_ATTEMPTS_PER_SLOT = 400

# --- archetypes: envelope shape and role -----------------------------------
# (attack, decay, sustain, release) in seconds; sustain is 0..1.
ARCHETYPES = {
    "Pad":      {"style": "Pad",      "env": ((0.30, 1.50), (2.0, 8.0), (0.70, 0.95), (1.5, 4.0)), "poly": (6, 10)},
    "Drone":    {"style": "Pad",      "env": ((1.50, 6.00), (8.0, 20.0), (0.95, 1.00), (4.0, 10.0)), "poly": (4, 8)},
    "Bass":     {"style": "Bass",     "env": ((0.001, 0.010), (0.3, 1.2), (0.30, 0.70), (0.10, 0.40)), "poly": (1, 4)},
    "Lead":     {"style": "Lead",     "env": ((0.010, 0.100), (1.0, 3.0), (0.80, 0.95), (0.30, 0.80)), "poly": (4, 8)},
    "Keys":     {"style": "Keys",     "env": ((0.001, 0.020), (0.3, 1.0), (0.10, 0.35), (0.30, 0.70)), "poly": (6, 10)},
    "Pluck":    {"style": "Keys",     "env": ((0.001, 0.005), (0.1, 0.5), (0.00, 0.05), (0.10, 0.35)), "poly": (6, 10)},
    "Stab":     {"style": "Keys",     "env": ((0.002, 0.020), (0.15, 0.5), (0.00, 0.10), (0.15, 0.40)), "poly": (4, 8)},
    "Sequence": {"style": "Sequence", "env": ((0.002, 0.030), (0.2, 0.7), (0.15, 0.50), (0.15, 0.50)), "poly": (2, 6)},
}

# --- wavetable families: the raw harmonic content ---------------------------
def _saw(n):       return [1.0 / k for k in range(1, n + 1)]
def _square(n):    return [1.0 / k if k % 2 else 0.0 for k in range(1, n + 1)]
def _triangle(n):  return [1.0 / (k * k) if k % 2 else 0.0 for k in range(1, n + 1)]
def _bright(n):    return [1.0 / (k**0.7) for k in range(1, n + 1)]
def _hollow(n):    return [1.0 / (k**1.6) if k % 2 else 0.0 for k in range(1, n + 1)]
def _organ(n):     return [1.0 / k if k in (1, 2, 3, 4, 6, 8, 12, 16) else 0.0 for k in range(1, n + 1)]
def _bell(n):      return [1.0 if k == 1 else (0.5 / k if k in (3, 5, 11, 13) else 0.0) for k in range(1, n + 1)]
def _metal(n):
    primes = {2, 3, 5, 7, 11, 13, 17, 19, 23}
    return [1.0 if k == 1 else (0.6 / k if k in primes else 0.0) for k in range(1, n + 1)]
def _nasal(n):     return [math.exp(-((k - 6) ** 2) / 10.0) for k in range(1, n + 1)]
def _formantish(n):
    return [max(math.exp(-((k - 3) ** 2) / 4.0), 0.7 * math.exp(-((k - 9) ** 2) / 6.0))
            for k in range(1, n + 1)]

WAVE_FAMILIES = {
    "saw": _saw, "square": _square, "triangle": _triangle, "bright": _bright,
    "hollow": _hollow, "organ": _organ, "bell": _bell, "metal": _metal,
    "nasal": _nasal, "formant": _formantish,
}

# --- naming -----------------------------------------------------------------
ADJECTIVES = [
    "Amber", "Ashen", "Bruised", "Cobalt", "Dusty", "Fading", "Glassy", "Hollow",
    "Humid", "Inkwell", "Lacquer", "Marble", "Mossy", "Nocturne", "Opal",
    "Paper", "Quartz", "Rusted", "Saline", "Sepia", "Shale", "Slate", "Smoke",
    "Static", "Tidal", "Umber", "Velvet", "Waxen", "Wilted", "Zinc", "Cinder",
    "Driftwood", "Ferrous", "Gossamer", "Halide", "Iodine", "Juniper", "Kiln",
]
NOUNS = [
    "Arbour", "Basin", "Chamber", "Current", "Dial", "Ember", "Filament",
    "Grotto", "Harbour", "Icon", "Junction", "Kiln", "Lantern", "Meridian",
    "Nimbus", "Orbit", "Palisade", "Quarry", "Relay", "Signal", "Terrace",
    "Undertow", "Vellum", "Window", "Yard", "Zenith", "Alcove", "Bellows",
    "Cistern", "Drift", "Echo", "Furnace", "Gable", "Hinge", "Isthmus",
]


def _name_for(rng, used: set) -> str:
    for _ in range(500):
        name = f"{rng.choice(ADJECTIVES)} {rng.choice(NOUNS)}"
        if name not in used:
            used.add(name)
            return name
    raise RuntimeError("ran out of unique names")


def _lerp(rng, lo, hi):
    return lo + rng.random() * (hi - lo)


def _feature_vector(settings: dict) -> list[float]:
    """Normalised salient parameters, for measuring how different two presets are.

    Chosen to span what actually distinguishes sounds: register, envelope
    shape, filter character, spectral treatment and effect balance. Each term
    is scaled to roughly 0..1 so euclidean distance is meaningful.
    """
    g = lambda k, d=0.0: float(settings.get(k, d))
    return [
        g("osc_1_level"), g("osc_2_level"),
        (g("osc_1_transpose") + 48) / 96, (g("osc_2_transpose") + 48) / 96,
        g("osc_1_unison_voices") / 16, g("osc_1_unison_detune") / 10,
        g("osc_1_spectral_morph_type") / 11, g("osc_1_spectral_morph_amount"),
        g("osc_1_distortion_type") / 12, g("osc_1_distortion_amount"),
        g("osc_1_stack_style") / 10, abs(g("osc_1_frame_spread")) / 70,
        g("filter_1_on"), g("filter_1_model") / 7, g("filter_1_style") / 4,
        (g("filter_1_cutoff", 60) - 8) / 128, g("filter_1_resonance"),
        g("filter_1_drive") / 20, (g("filter_1_keytrack") + 1) / 2,
        g("filter_2_on"), g("filter_2_model") / 7,
        g("env_1_attack") / 2.37842, g("env_1_decay") / 2.37842,
        g("env_1_sustain"), g("env_1_release") / 2.37842,
        g("env_2_decay") / 2.37842,
        g("reverb_dry_wet"), g("delay_dry_wet"), g("chorus_dry_wet"),
        g("phaser_dry_wet"), g("distortion_mix"), g("distortion_type") / 5,
        g("sample_on") * g("sample_level"),
        g("polyphony") / 16,
    ]


def _distance(a: list[float], b: list[float]) -> float:
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)))


def make_candidate(archetype: str, genre: str, family: str, seed: int) -> dict:
    """Build one preset from (archetype, genre, wavetable family, seed)."""
    rng = random.Random(seed)
    arch = ARCHETYPES[archetype]

    params: dict = {"volume": 5473.0404, "bypass": 0.0}
    mods: list = []

    # --- architecture from the genre, which may set oscillators and filters
    p, m = genres.ALL_GENRES[genre]()
    params.update(p)
    mods += m

    # --- wavetables: three tables from the family, varied per slot
    builder = WAVE_FAMILIES[family]
    counts = [rng.choice([8, 16, 24, 32, 40]) for _ in range(3)]
    tables = []
    for slot, n in enumerate(counts):
        amps = builder(n)
        # Tilt the spectrum per frame so the morph has somewhere to travel.
        frames = []
        for tilt in (1.0, rng.uniform(0.5, 0.9), rng.uniform(1.1, 1.8)):
            frame = [a * (k + 1) ** -(tilt - 1.0) for k, a in enumerate(amps)]
            if any(abs(x) > 1e-9 for x in frame):
                frames.append(harmonic_wave(frame))
        tables.append(wave_source(f"{family.title()} {slot + 1}", frames[:2]))
    wavetables = tables

    # --- role from the archetype: envelope and polyphony
    (a_lo, a_hi), (d_lo, d_hi), (s_lo, s_hi), (r_lo, r_hi) = arch["env"]
    params.update({
        "env_1_attack": seconds_to_env(_lerp(rng, a_lo, a_hi)),
        "env_1_decay": seconds_to_env(_lerp(rng, d_lo, d_hi)),
        "env_1_sustain": _lerp(rng, s_lo, s_hi),
        "env_1_release": seconds_to_env(_lerp(rng, r_lo, r_hi)),
        "env_2_attack": seconds_to_env(_lerp(rng, a_lo, a_hi) * 0.5),
        "env_2_decay": seconds_to_env(_lerp(rng, d_lo, d_hi) * rng.uniform(0.3, 0.7)),
        "env_2_sustain": _lerp(rng, 0.0, s_hi * 0.6),
        "env_2_release": seconds_to_env(_lerp(rng, r_lo, r_hi) * 0.6),
        "polyphony": float(rng.randint(*arch["poly"])),
        "lfo_1_frequency": _lerp(rng, -4.0, 0.5),
        "lfo_2_frequency": _lerp(rng, -4.5, -0.5),
    })

    # Nudge the filter into the archetype's register, unless the genre turned
    # filtering off deliberately (chiptune).
    if params.get("filter_1_on", 0.0) and "filter_1_cutoff" in params:
        register = {
            "Bass": (90.0, 500.0), "Drone": (600.0, 2500.0),
            "Pad": (800.0, 3500.0), "Keys": (900.0, 3000.0),
            "Pluck": (1200.0, 5000.0), "Stab": (1200.0, 6000.0),
            "Lead": (1800.0, 7000.0), "Sequence": (700.0, 4000.0),
        }[archetype]
        params["filter_1_cutoff"] = hz_to_semitones(_lerp(rng, *register))
        params["filter_1_resonance"] = min(
            1.0, max(0.0, params.get("filter_1_resonance", 0.4)
                     + rng.uniform(-0.15, 0.25))
        )

    # --- capability: add an unused dimension most of the time, since that is
    # where unfamiliar sounds come from. Skip if the genre already set one.
    if rng.random() < 0.75 and "osc_1_spectral_morph_type" not in params:
        p, m = spectral.spectral_morph(
            rng.choice(list(spectral.SPECTRAL_MORPHS)),
            amount=rng.uniform(0.2, 0.85),
            spread=rng.uniform(-0.3, 0.3),
            osc=1,
        )
        params.update(p); mods += m
    if rng.random() < 0.45 and "osc_2_distortion_type" not in params:
        p, m = spectral.phase_distort(
            rng.choice(list(spectral.PHASE_DISTORTIONS)),
            amount=rng.uniform(0.2, 0.7), osc=2,
        )
        params.update(p); mods += m
    if rng.random() < 0.35 and not params.get("filter_2_on"):
        p, m = spectral.second_filter(
            rng.choice(["analog", "dirty", "ladder", "digital", "diode", "comb"]),
            rng.choice(list(spectral.FILTER_STYLES)),
            cutoff=hz_to_semitones(_lerp(rng, 200.0, 5000.0)),
            resonance=rng.uniform(0.1, 0.7),
            serial=rng.random() < 0.6,
        )
        params.update(p); mods += m

    # --- movement: always at least one routing, so nothing is static
    pool = [
        ("lfo_1", "osc_1_wave_frame"), ("lfo_2", "filter_1_cutoff"),
        ("env_2", "filter_1_cutoff"), ("env_2", "osc_1_wave_frame"),
        ("lfo_1", "osc_1_spectral_morph_amount"),
        ("velocity", "filter_1_cutoff"), ("velocity", "osc_2_level"),
        ("mod_wheel", "filter_1_cutoff"), ("lfo_2", "osc_2_pan"),
        ("random_4", "osc_1_wave_frame"),
    ]
    taken = {(s, d) for s, d, _ in mods}
    for source, dest in rng.sample(pool, rng.randint(2, 4)):
        if (source, dest) not in taken:
            mods.append((source, dest, round(rng.uniform(0.15, 0.6), 3)))
            taken.add((source, dest))
    params.setdefault("random_4_style", float(rng.randint(0, 3)))
    params.setdefault("random_4_frequency", _lerp(rng, -4.0, -1.0))

    # --- treatment: the lofi vocabulary, probabilistically
    treatments = []
    if rng.random() < 0.55 and archetype != "Bass":
        treatments.append(lofi.hiss(round(rng.uniform(0.03, 0.12), 3)))
    if rng.random() < 0.70:
        depth = 0.04 if archetype == "Bass" else round(rng.uniform(0.05, 0.16), 3)
        treatments.append(lofi.drift(depth=depth,
                                     rate_hz=round(rng.uniform(0.15, 0.6), 3),
                                     random_slot=1, osc=1))
    if rng.random() < 0.60:
        treatments.append(lofi.bandlimit(
            high_cut_semitones=round(_lerp(rng, 86.0, 112.0), 1),
            high_gain_db=round(_lerp(rng, -10.0, -2.0), 1)))
    if rng.random() < 0.55 and not params.get("distortion_on"):
        treatments.append(lofi.grit(
            rng.choice(["softclip", "bitcrush", "downsample", "sinefold"]),
            drive_db=round(_lerp(rng, 2.0, 10.0), 1),
            mix=round(_lerp(rng, 0.15, 0.45), 3)))
    for p, m in treatments:
        params.update(p); mods += m

    # --- space, scaled to the role
    if rng.random() < 0.8:
        wet = {"Pad": (0.35, 0.6), "Drone": (0.45, 0.7)}.get(archetype, (0.1, 0.35))
        params.update({
            "reverb_on": 1.0,
            "reverb_size": round(_lerp(rng, 0.3, 0.95), 3),
            "reverb_decay_time": round(_lerp(rng, -1.0, 3.0), 2),
            "reverb_dry_wet": round(_lerp(rng, *wet), 3),
            "reverb_pre_low_cutoff": round(_lerp(rng, 40.0, 60.0), 1),
        })
    if rng.random() < 0.35:
        params.update({
            "delay_on": 1.0, "delay_style": float(rng.randint(0, 3)),
            "delay_sync": 1.0, "delay_tempo": float(rng.randint(5, 9)),
            "delay_feedback": round(_lerp(rng, 0.2, 0.55), 3),
            "delay_dry_wet": round(_lerp(rng, 0.12, 0.35), 3),
        })

    mods = mods[:64]
    sample = (white_noise(2048, seed=seed) if params.get("sample_on")
              else sine(2048))

    return build(
        name="placeholder",
        style=arch["style"],
        comment=f"{archetype} / {genre} / {family} wavetable (generated, seed {seed})",
        macros=["MORPH", "GRIT", "SPACE", "DRIFT"],
        params=params,
        mods=mods,
        wavetables=wavetables,
        sample=sample,
    )


def generate(count: int = 100, start_seed: int = 0) -> list[dict]:
    """Generate `count` presets, each measurably distinct from all the others."""
    arch_names = list(ARCHETYPES)
    genre_names = list(genres.ALL_GENRES)
    family_names = list(WAVE_FAMILIES)

    accepted: list[dict] = []
    vectors: list[list[float]] = []
    used_names: set = set()
    namer = random.Random(start_seed + 999)
    seed = start_seed
    rejected = 0

    for i in range(count):
        # Walk the combination space so coverage is even rather than random.
        archetype = arch_names[i % len(arch_names)]
        genre = genre_names[(i // len(arch_names)) % len(genre_names)]

        for _ in range(MAX_ATTEMPTS_PER_SLOT):
            seed += 1
            family = family_names[seed % len(family_names)]
            try:
                preset = make_candidate(archetype, genre, family, seed)
            except ValueError:
                rejected += 1
                continue

            errs, _ = validate(preset)
            if errs:
                rejected += 1
                continue

            vector = _feature_vector(preset["settings"])
            if vectors and min(_distance(vector, v) for v in vectors) < MIN_DISTANCE:
                rejected += 1
                continue

            name = _name_for(namer, used_names)
            preset["_meta"] = {
                "name": name, "archetype": archetype, "genre": genre,
                "family": family, "seed": seed,
            }
            accepted.append(preset)
            vectors.append(vector)
            break
        else:
            print(
                f"  gave up on slot {i} ({archetype}/{genre}) after "
                f"{MAX_ATTEMPTS_PER_SLOT} attempts",
                file=sys.stderr,
            )

    if rejected:
        print(f"  {rejected} candidate(s) rejected (too similar or invalid)")
    return accepted


def write(presets: list[dict]) -> list[Path]:
    from vitalkit.build import serialise

    written = []
    # Merge rather than replace. Without --clean, previously generated presets
    # are still on disk, and dropping their seed entries would orphan them --
    # no recorded recipe means no way to reproduce or --promote them.
    try:
        seeds = json.loads(SEEDS_PATH.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        seeds = {}
    LAB_DIR.mkdir(parents=True, exist_ok=True)
    for preset in presets:
        meta = preset.pop("_meta")
        # Flat, one folder below Presets/. Of the 75 installed presets, 31 sit
        # directly in Presets/ and 44 one folder down -- nothing is deeper, so
        # nothing proves Vital scans deeper, and an unscanned preset might as
        # well not exist. The archetype goes in the filename instead, which is
        # also what Vital displays, so the browser sorts by role for free.
        path = LAB_DIR / f"{meta['archetype']} - {meta['name']}.vital"
        path.write_bytes(serialise(preset))
        written.append(path)
        seeds[f"{meta['archetype']}/{meta['name']}"] = {
            k: meta[k] for k in ("archetype", "genre", "family", "seed")
        }
    SEEDS_PATH.write_text(json.dumps(seeds, indent=1, sort_keys=True))
    return written


def promote(key: str) -> str:
    """Emit a hand-editable recipe module for one generated preset.

    Triage is the real work with a palette this size: most of the 100 are
    sketches, a few are keepers. Promoting a keeper turns it into a first-class
    recipe in `recipes/` -- committed, documented, and protected from rebuilds
    -- so the exploration feeds the curated library instead of replacing it.
    """
    seeds = json.loads(SEEDS_PATH.read_text())
    if key not in seeds:
        raise KeyError(
            f"{key!r} is not in {SEEDS_PATH.name}. Expected "
            f'"<Archetype>/<Name>", e.g. "Pad/Amber Basin".'
        )

    meta = seeds[key]
    preset = make_candidate(
        meta["archetype"], meta["genre"], meta["family"], meta["seed"]
    )
    settings = preset["settings"]
    name = key.split("/", 1)[1]

    scalars = {
        k: v for k, v in sorted(settings.items())
        if not isinstance(v, (list, dict)) and not k.startswith("modulation_")
    }
    wired = [
        (m["source"], m["destination"], settings.get(f"modulation_{i + 1}_amount", 0.5))
        for i, m in enumerate(settings["modulations"])
        if m["source"]
    ]

    params_src = "\n".join(f"    {k!r}: {round(v, 6)}," for k, v in scalars.items())
    mods_src = "\n".join(f"    ({s!r}, {d!r}, {round(a, 4)})," for s, d, a in wired)

    return f'''"""{name} -- promoted from the generated palette.

Origin: {meta["archetype"]} / {meta["genre"]} / {meta["family"]} wavetable, seed {meta["seed"]}.
Reproduce the original with:
    python3 -c "from generate import make_candidate; make_candidate({meta["archetype"]!r}, {meta["genre"]!r}, {meta["family"]!r}, {meta["seed"]})"

Parameters below were generated, then are yours to tune. Replace this docstring
and fill in TUNING with what you learn -- that is the whole point of promoting
it rather than leaving it in the lab.
"""

from vitalkit.samples import sine, white_noise
from vitalkit.waves import harmonic_wave, wave_source

NAME = {name!r}
STYLE = {preset["preset_style"]!r}
COMMENT = {f"Promoted from the lab: {meta['genre']} architecture, {meta['archetype']} envelope."!r}
MACROS = ["MORPH", "GRIT", "SPACE", "DRIFT"]

# TODO: the generated wavetables are reproduced from the seed. Replace these
# with explicit harmonic lists once you know what the sound needs -- that is
# where the character lives.
from vitalkit.generate import make_candidate as _origin
WAVETABLES = _origin({meta["archetype"]!r}, {meta["genre"]!r}, {meta["family"]!r}, {meta["seed"]})["settings"]["wavetables"]
SAMPLE = _origin({meta["archetype"]!r}, {meta["genre"]!r}, {meta["family"]!r}, {meta["seed"]})["settings"]["sample"]

PARAMS = {{
{params_src}
}}

MODS = [
{mods_src}
]

TUNING = """
**What makes this sound what it is**

TODO -- write this as you tune. What is the one knob that defines it? What
breaks if you push it too far? Which parameter did you expect to matter and
didn't? See CLAUDE.md Part 2 for the vocabulary.
"""
'''


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("-n", "--count", type=int, default=100)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--clean", action="store_true", help="wipe Presets/Lab first")
    ap.add_argument(
        "--promote", metavar="ARCHETYPE/NAME",
        help='turn a keeper into a recipe, e.g. --promote "Pad/Amber Basin"',
    )
    ap.add_argument("--project", help="project directory (default: nearest with recipes/)")
    args = ap.parse_args(argv)

    global PROJECT, LAB_DIR, SEEDS_PATH
    PROJECT = project.find_project(args.project)
    LAB_DIR = project.lab_dir(PROJECT)
    SEEDS_PATH = project.seeds_path(PROJECT)
    project.ensure_importable(PROJECT)

    if args.promote:
        source = promote(args.promote)
        slug = args.promote.split("/", 1)[1].lower().replace(" ", "_")
        out = project.recipes_dir(PROJECT) / f"{slug}.py"
        if out.exists():
            print(f"{out.relative_to(PROJECT)} already exists", file=sys.stderr)
            return 1
        out.write_text(source)
        print(f"wrote {out.relative_to(PROJECT)}")
        print("Now: fill in TUNING, inline the wavetables, then `python3 build.py`")
        return 0

    if args.clean and LAB_DIR.exists():
        shutil.rmtree(LAB_DIR)

    print(f"generating {args.count} presets...")
    presets = generate(args.count, args.seed)
    paths = write(presets)

    by_arch: dict[str, int] = {}
    by_genre: dict[str, int] = {}
    for key, meta in json.loads(SEEDS_PATH.read_text()).items():
        by_arch[meta["archetype"]] = by_arch.get(meta["archetype"], 0) + 1
        by_genre[meta["genre"]] = by_genre.get(meta["genre"], 0) + 1

    print(f"\nwrote {len(paths)} presets to {LAB_DIR.relative_to(PROJECT)}/")
    print(f"recipes recorded in {SEEDS_PATH.name}\n")
    print("  by archetype:", ", ".join(f"{k} {v}" for k, v in sorted(by_arch.items())))
    print("  by genre:    ", ", ".join(f"{k} {v}" for k, v in sorted(by_genre.items())))
    return 0


def main_cli() -> int:
    """Console-script entry point (`vital-generate`)."""
    return main()


if __name__ == "__main__":
    sys.exit(main_cli())
