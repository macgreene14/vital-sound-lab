"""Assembles a complete `.vital` preset from the pieces a recipe declares.

Vital's loader is tolerant about scalar parameters -- anything absent falls back
to `Parameters::getDetails(name).default_value`, so a 35-parameter preset is
perfectly valid -- and strict about structure. This module's job is to get the
structure right so recipes only have to say what makes their sound distinctive.
"""

LFO_COUNT = 8
WAVETABLE_COUNT = 3
MOD_SLOTS = 64
MACRO_COUNT = 4
SYNTH_VERSION = "1.5.5"

# The canonical default LFO shape: 425 of the 465 LFO entries across the
# installed packs are exactly this. `points` is flat (x, y) pairs, so
# len(points) == 2 * num_points and len(powers) == num_points.
DEFAULT_LFO = {
    "name": "Triangle",
    "num_points": 3,
    "points": [0.0, 1.0, 0.5, 0.0, 1.0, 1.0],
    "powers": [0.0, 0.0, 0.0],
    "smooth": False,
}


def build(
    name: str,
    style: str,
    comment: str,
    macros: list[str],
    params: dict,
    mods: list[tuple[str, str, float]],
    wavetables: list[dict],
    sample: dict,
) -> dict:
    """Assemble a preset dict ready to be serialised to `.vital` JSON.

    `mods` is (source, destination, amount). Slot i of the `modulations` array
    pairs with the scalar `modulation_{i+1}_amount`, so the routing and its depth
    live in two different places -- this hides that split from recipes.
    """
    if len(macros) != MACRO_COUNT:
        raise ValueError(f"expected {MACRO_COUNT} macro names, got {len(macros)}")
    if len(wavetables) != WAVETABLE_COUNT:
        raise ValueError(
            f"expected {WAVETABLE_COUNT} wavetables, got {len(wavetables)}"
        )
    if len(mods) > MOD_SLOTS:
        raise ValueError(f"at most {MOD_SLOTS} modulations, got {len(mods)}")

    settings = dict(params)

    modulations = [{"source": "", "destination": ""} for _ in range(MOD_SLOTS)]
    for i, (source, destination, amount) in enumerate(mods):
        modulations[i] = {"source": source, "destination": destination}
        settings[f"modulation_{i + 1}_amount"] = amount
        settings.setdefault(f"modulation_{i + 1}_bipolar", 0.0)
        settings.setdefault(f"modulation_{i + 1}_bypass", 0.0)
        settings.setdefault(f"modulation_{i + 1}_power", 0.0)
        settings.setdefault(f"modulation_{i + 1}_stereo", 0.0)

    settings["modulations"] = modulations
    settings["wavetables"] = list(wavetables)
    settings["lfos"] = [dict(DEFAULT_LFO) for _ in range(LFO_COUNT)]
    settings["sample"] = sample

    preset = {
        "author": "Macgreene",
        "comments": comment,
        "preset_style": style,
        "synth_version": SYNTH_VERSION,
        "settings": settings,
    }
    for i, macro in enumerate(macros, start=1):
        preset[f"macro{i}"] = macro
    return preset
