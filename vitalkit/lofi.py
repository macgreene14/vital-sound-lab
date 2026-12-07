"""The shared lofi degradation vocabulary.

Four moves make up the "heavy lofi" character these presets share. Each helper
returns `(params, mods)` and owns a disjoint set of parameters, so a recipe can
merge several without conflict:

    params, mods = {}, []
    for p, m in (hiss(), drift(), bandlimit(), grit("bitcrush")):
        params.update(p)
        mods += m

Keeping them here rather than inline in each recipe means "make it dirtier" is
one change in one place, and the tuning notes can describe one vocabulary
instead of four ad-hoc versions of it.

Parameter scaling worth knowing, all from `synth_parameters.cpp`:
  * `sample_level` is kQuadratic, so gain is roughly the square of the raw
    value -- a raw 0.08 is about -44 dB, which is a tape noise floor rather
    than an audible noise layer.
  * `phaser_mod_depth` is 0..48 *semitones* (default 24), not 0..1. A value
    under 1.0 is effectively no phasing at all.
  * `phaser_frequency` and `reverb_decay_time` are exponential: the value is a
    log2 rate, so -3.0 is slow and 0.0 is 1 Hz.
"""

import math

# distortion_type, from strings::kDistortionTypeNames
_GRIT_TYPES = {
    "softclip": 0.0,
    "hardclip": 1.0,
    "linearfold": 2.0,
    "sinefold": 3.0,
    "bitcrush": 4.0,
    "downsample": 5.0,
}

MAX_DRIFT_DEPTH = 1.0


def hiss(level: float = 0.08) -> tuple[dict, list]:
    """Tape noise floor via the Sample oscillator.

    Vital's factory default sample is white noise precisely because this is
    what it's for. `level` is the raw `sample_level`, which is quadratic -- the
    0.08 default sits around -44 dB, present but not a hiss you'd notice until
    you solo it. Keytracking is off so the noise doesn't change pitch with the
    note, and loop is on so it runs continuously.
    """
    if not 0.0 <= level <= 1.0:
        raise ValueError(f"hiss level must be within 0..1, got {level}")

    return (
        {
            "sample_on": 1.0,
            "sample_level": level,
            "sample_keytrack": 0.0,
            "sample_loop": 1.0,
            "sample_random_phase": 1.0,
            "sample_destination": 1.0,  # straight out, bypassing the filters
        },
        [],
    )


def drift(
    depth: float = 0.12,
    rate_hz: float = 0.3,
    random_slot: int = 1,
    osc: int = 1,
) -> tuple[dict, list]:
    """Tape wobble: a Perlin random LFO detuning an oscillator.

    This is the single most characteristic lofi move -- pitch that is never
    quite stable. Perlin (style 0) drifts smoothly, unlike Sample & Hold which
    steps. Depth is the modulation amount into `osc_N_tune`; past about 0.2 it
    stops sounding like tape and starts sounding broken.
    """
    if not 0.0 <= depth <= MAX_DRIFT_DEPTH:
        raise ValueError(
            f"drift depth must be within 0..{MAX_DRIFT_DEPTH}, got {depth}"
        )

    # random_N_frequency is exponential (log2 Hz), so 0.3 Hz is about -1.74.
    frequency = math.log2(rate_hz) if rate_hz > 0 else -3.0

    return (
        {
            f"random_{random_slot}_style": 0.0,  # 0 = Perlin
            f"random_{random_slot}_frequency": frequency,
            f"random_{random_slot}_stereo": 0.4,
            f"random_{random_slot}_sync": 0.0,
        },
        [(f"random_{random_slot}", f"osc_{osc}_tune", depth)],
    )


def bandlimit(
    high_cut_semitones: float = 100.0, high_gain_db: float = -6.0
) -> tuple[dict, list]:
    """Roll off the top end with an EQ high shelf.

    Lofi is as much about what is missing as what is added. 100 semitones is
    roughly 6.6 kHz, so the shelf takes the air off without dulling the body.
    """
    if high_gain_db > 0.0:
        raise ValueError(
            f"bandlimit removes top end; a positive gain of {high_gain_db} dB "
            "would brighten the sound instead"
        )
    if not 8.0 <= high_cut_semitones <= 136.0:
        raise ValueError(
            f"high_cut_semitones must be within 8..136, got {high_cut_semitones}"
        )

    return (
        {
            "eq_on": 1.0,
            "eq_high_mode": 0.0,  # shelf
            "eq_high_cutoff": high_cut_semitones,
            "eq_high_gain": high_gain_db,
        },
        [],
    )


def grit(
    kind: str = "bitcrush", drive_db: float = 6.0, mix: float = 0.35
) -> tuple[dict, list]:
    """Digital or analogue dirt.

    `bitcrush` quantises amplitude -- gravelly, good on bass. `downsample`
    decimates the sample rate, producing aliasing that reads as old samplers
    and cheap keyboards. `softclip` is gentle saturation for warmth rather than
    damage. Partial `mix` keeps the clean signal underneath, which matters on a
    sub where total destruction loses the fundamental.
    """
    if kind not in _GRIT_TYPES:
        raise ValueError(
            f"unknown grit kind {kind!r}; expected one of {sorted(_GRIT_TYPES)}"
        )
    if not 0.0 <= mix <= 1.0:
        raise ValueError(f"mix must be within 0..1, got {mix}")

    return (
        {
            "distortion_on": 1.0,
            "distortion_type": _GRIT_TYPES[kind],
            "distortion_drive": drive_db,
            "distortion_mix": mix,
        },
        [],
    )
