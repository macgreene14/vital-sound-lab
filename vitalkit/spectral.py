"""The dimensions our hand-written recipes never touched.

Mining the installed packs showed how much of Vital we were leaving on the
table. Of 75 professional presets:

    spectral morph        69%      three oscillators     57%
    phase distortion      55%      two filters           55%
    post filter (fx)      36%      sample oscillator     35%
    comb filter           28%      non-Perlin random     23%
    unison stack styles   16%      frame spread           8%

Our first four recipes used **none** of these. They are where unfamiliar sounds
come from, because they change the *spectrum* rather than just filtering it.

Each helper returns `(params, mods)` like `lofi`, so they compose the same way.

Indexed values are from `strings::` arrays in `synth_strings.h`:
  spectral_morph_type: 0 None, 1 Vocode, 2 Formant Scale, 3 Harmonic Stretch,
                       4 Inharmonic Stretch, 5 Smear, 6 Random Amplitudes,
                       7 Low Pass, 8 High Pass, 9 Phase Disperse,
                       10 Shepard Tone, 11 Spectral Time Skew
  osc distortion_type: 0 None, 1 Sync, 2 Formant, 3 Quantize, 4 Bend,
                       5 Squeeze, 6 Pulse  (7+ are FM/RM from another source)
  filter model:        0 Analog, 1 Dirty, 2 Ladder, 3 Digital, 4 Diode,
                       5 Formant, 6 Comb, 7 Phaser
  filter style:        0 12dB, 1 24dB, 2 Notch Blend, 3 Notch Spread, 4 B/P/N
"""

SPECTRAL_MORPHS = {
    "vocode": 1.0,
    "formant_scale": 2.0,
    "harmonic_stretch": 3.0,
    "inharmonic_stretch": 4.0,
    "smear": 5.0,
    "random_amplitudes": 6.0,
    "spectral_lowpass": 7.0,
    "spectral_highpass": 8.0,
    "phase_disperse": 9.0,
    "shepard": 10.0,
    "time_skew": 11.0,
}

PHASE_DISTORTIONS = {
    "sync": 1.0,
    "formant": 2.0,
    "quantize": 3.0,
    "bend": 4.0,
    "squeeze": 5.0,
    "pulse": 6.0,
}

FILTER_MODELS = {
    "analog": 0.0,
    "dirty": 1.0,
    "ladder": 2.0,
    "digital": 3.0,
    "diode": 4.0,
    "formant": 5.0,
    "comb": 6.0,
    "phaser": 7.0,
}

FILTER_STYLES = {
    "12db": 0.0,
    "24db": 1.0,
    "notch_blend": 2.0,
    "notch_spread": 3.0,
    "bpn": 4.0,
}

STACK_STYLES = 11  # 0..10, indexed; octave/fifth/unison variants


def spectral_morph(
    kind: str, amount: float = 0.5, spread: float = 0.0, osc: int = 1
) -> tuple[dict, list]:
    """Reshape an oscillator's spectrum in real time.

    This is the single biggest source of sounds you haven't heard before, and
    it is a different kind of movement from frame morphing: frame morphing
    crossfades between tables you designed, while spectral morph transforms the
    harmonic content of whichever table is playing.

    `Harmonic Stretch` and `Inharmonic Stretch` are the most dramatic -- they
    pull partials away from integer ratios, which is how you get bell and metal
    timbres out of a saw. `Smear` blurs partials into noise-like clouds, good
    for textures. `Vocode` imposes formant-like peaks. `amount` is 0..1;
    `spread` is -0.5..0.5 and offsets the morph per unison voice, which
    thickens it considerably.
    """
    if kind not in SPECTRAL_MORPHS:
        raise ValueError(
            f"unknown spectral morph {kind!r}; expected one of "
            f"{sorted(SPECTRAL_MORPHS)}"
        )
    if not 0.0 <= amount <= 1.0:
        raise ValueError(f"amount must be within 0..1, got {amount}")
    if not -0.5 <= spread <= 0.5:
        raise ValueError(f"spread must be within -0.5..0.5, got {spread}")

    return (
        {
            f"osc_{osc}_spectral_morph_type": SPECTRAL_MORPHS[kind],
            f"osc_{osc}_spectral_morph_amount": amount,
            f"osc_{osc}_spectral_morph_spread": spread,
            f"osc_{osc}_spectral_unison": 1.0,
        },
        [],
    )


def phase_distort(
    kind: str, amount: float = 0.5, phase: float = 0.5, osc: int = 1
) -> tuple[dict, list]:
    """Per-oscillator phase distortion -- Casio CZ territory.

    Warps the read position through the wavetable rather than its spectrum.
    `sync` gives the classic hard-sync tear, `pulse` turns anything into a
    variable-width pulse, `quantize` steps it into a lo-fi staircase, and
    `bend`/`squeeze` skew the waveform asymmetrically.
    """
    if kind not in PHASE_DISTORTIONS:
        raise ValueError(
            f"unknown phase distortion {kind!r}; expected one of "
            f"{sorted(PHASE_DISTORTIONS)}"
        )
    if not 0.0 <= amount <= 1.0:
        raise ValueError(f"amount must be within 0..1, got {amount}")

    return (
        {
            f"osc_{osc}_distortion_type": PHASE_DISTORTIONS[kind],
            f"osc_{osc}_distortion_amount": amount,
            f"osc_{osc}_distortion_phase": phase,
        },
        [],
    )


def second_filter(
    model: str = "comb",
    style: str = "12db",
    cutoff: float = 60.0,
    resonance: float = 0.5,
    serial: bool = True,
) -> tuple[dict, list]:
    """Engage filter 2 -- used by 55% of the installed packs, by none of ours.

    Two filters in series let you carve a band rather than just roll off a top
    end. `serial` feeds filter 1's output into filter 2; otherwise they run in
    parallel on the oscillators, which keeps more of the raw signal.
    """
    if model not in FILTER_MODELS:
        raise ValueError(f"unknown filter model {model!r}")
    if style not in FILTER_STYLES:
        raise ValueError(f"unknown filter style {style!r}")
    if not 8.0 <= cutoff <= 136.0:
        raise ValueError(f"cutoff must be within 8..136 semitones, got {cutoff}")

    return (
        {
            "filter_2_on": 1.0,
            "filter_2_model": FILTER_MODELS[model],
            "filter_2_style": FILTER_STYLES[style],
            "filter_2_cutoff": cutoff,
            "filter_2_resonance": resonance,
            "filter_2_mix": 1.0,
            # filter_2_filter_input: 1 = take filter 1's output (serial)
            "filter_2_filter_input": 1.0 if serial else 0.0,
        },
        [],
    )


def formant_filter(
    x: float = 0.5, y: float = 0.5, transpose: float = 0.0, slot: int = 1
) -> tuple[dict, list]:
    """Vowel filtering -- used by exactly 1 of 75 installed presets.

    The formant model maps `x`/`y` onto a vowel space, so modulating them is
    how you get talking, "ooh-aah" synths. Being almost absent from the packs
    makes it unusually distinctive territory.
    """
    return (
        {
            f"filter_{slot}_on": 1.0,
            f"filter_{slot}_model": FILTER_MODELS["formant"],
            f"filter_{slot}_formant_x": x,
            f"filter_{slot}_formant_y": y,
            f"filter_{slot}_formant_transpose": transpose,
            f"filter_{slot}_formant_resonance": 0.85,
            f"filter_{slot}_mix": 1.0,
        },
        [],
    )


def stacked_unison(
    style: int, voices: int = 6, detune: float = 3.0, osc: int = 1
) -> tuple[dict, list]:
    """Unison stacking in octaves/fifths rather than a flat detune cluster.

    `stack_style` is indexed 0..10 -- unison, octaves, fifths and combinations.
    Stacking a chord into one oscillator is how a single note becomes a pad.

    Note `unison_detune` is 0..10 **quadratic** with a default of 4.47, not
    0..1. Values under 1.0 with several voices stacked are inaudible; the
    installed packs sit at a median of 2.54 when unison is engaged.
    """
    if not 0 <= style < STACK_STYLES:
        raise ValueError(f"stack_style must be 0..{STACK_STYLES - 1}, got {style}")
    if not 1 <= voices <= 16:
        raise ValueError(f"voices must be 1..16, got {voices}")
    if not 0.0 <= detune <= 10.0:
        raise ValueError(f"detune must be within 0..10, got {detune}")

    return (
        {
            f"osc_{osc}_stack_style": float(style),
            f"osc_{osc}_unison_voices": float(voices),
            f"osc_{osc}_unison_detune": detune,
            f"osc_{osc}_unison_blend": 0.8,
            f"osc_{osc}_stereo_spread": 1.0,
        },
        [],
    )


def frame_spread(amount: float, osc: int = 1) -> tuple[dict, list]:
    """Spread unison voices across different wavetable frames.

    Each voice reads a different point in the table, so one note sounds like
    several related timbres at once. Only 8% of the installed packs use it,
    and it is the cheapest way to make a stack sound like an ensemble rather
    than a chorus.
    """
    return ({f"osc_{osc}_frame_spread": amount}, [])
