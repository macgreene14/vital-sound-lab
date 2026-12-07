"""Genre vocabularies: the signature architecture behind a recognisable sound.

Where `lofi` is *treatment* (what you do to a sound to age it) and `spectral`
is *capability* (dimensions of the synth), this module is *architecture* -- the
oscillator, filter and modulation structure that makes a Reese a Reese.

Each returns `(params, mods)` and composes with the others:

    params, mods = {}, []
    for p, m in (genres.reese(), lofi.drift(), spectral.spectral_morph("smear")):
        params.update(p); mods += m

They deliberately leave envelopes alone. Envelope shape is what makes something
a pad or a pluck, and that is the archetype's job in `generate.py` -- so any
genre can be built as any archetype.
"""

from vitalkit import spectral
from vitalkit.units import hz_to_semitones

__all__ = [
    "acid",
    "chiptune",
    "fm_bell",
    "granular_texture",
    "hoover",
    "karplus_pluck",
    "organ",
    "reese",
    "supersaw",
    "vocal_formant",
    "wobble",
]


def reese() -> tuple[dict, list]:
    """Reese bass -- jungle, drum & bass, neurofunk.

    Two saws detuned far enough to beat audibly against each other, then run
    through a notch so the beating becomes a moving hollow sweep rather than a
    simple chorus. The notch is the part people miss: with a plain lowpass you
    get a thick saw, not a Reese.
    """
    params, mods = {}, []
    params.update({
        "osc_1_on": 1.0, "osc_1_level": 0.8, "osc_1_transpose": -12.0,
        "osc_1_unison_voices": 2.0, "osc_1_unison_detune": 5.5,
        "osc_1_stereo_spread": 0.35,
        "osc_2_on": 1.0, "osc_2_level": 0.7, "osc_2_transpose": -12.0,
        "osc_2_tune": 0.06, "osc_2_unison_voices": 2.0,
        "osc_2_unison_detune": 6.2, "osc_2_stereo_spread": 0.45,
        "filter_1_on": 1.0, "filter_1_model": 0.0,
        "filter_1_style": spectral.FILTER_STYLES["notch_blend"],
        "filter_1_cutoff": hz_to_semitones(420.0), "filter_1_resonance": 0.35,
        "filter_1_mix": 1.0,
    })
    p, m = spectral.second_filter("ladder", "24db", hz_to_semitones(900.0), 0.3)
    params.update(p); mods += m
    mods += [("lfo_1", "filter_1_cutoff", 0.35)]
    return params, mods


def acid() -> tuple[dict, list]:
    """TB-303 acid line -- techno, acid house.

    One oscillator, a steep resonant lowpass, and a short envelope slamming the
    cutoff. The squelch is entirely in the interaction of high resonance with a
    fast decay, plus `legato` so notes slide instead of retriggering.
    """
    return (
        {
            "osc_1_on": 1.0, "osc_1_level": 0.9, "osc_1_unison_voices": 1.0,
            "osc_2_on": 0.0, "osc_3_on": 0.0,
            "filter_1_on": 1.0,
            "filter_1_model": spectral.FILTER_MODELS["diode"],
            "filter_1_style": spectral.FILTER_STYLES["24db"],
            "filter_1_cutoff": hz_to_semitones(220.0),
            "filter_1_resonance": 0.82, "filter_1_drive": 8.0,
            "filter_1_keytrack": 0.35, "filter_1_mix": 1.0,
            "legato": 1.0, "polyphony": 1.0, "portamento_time": -6.0,
        },
        [("env_2", "filter_1_cutoff", 0.75), ("velocity", "filter_1_cutoff", 0.3)],
    )


def supersaw() -> tuple[dict, list]:
    """Supersaw -- trance, festival, synthwave leads.

    Seven voices per oscillator, two oscillators, detuned near the top of the
    usable range and spread hard across the stereo field. Bright by design;
    the filter is almost open.
    """
    params, mods = {}, []
    params.update({
        "osc_1_on": 1.0, "osc_1_level": 0.6, "osc_1_unison_voices": 7.0,
        "osc_1_unison_detune": 4.6, "osc_1_unison_blend": 0.9,
        "osc_1_stereo_spread": 1.0,
        "osc_2_on": 1.0, "osc_2_level": 0.55, "osc_2_unison_voices": 7.0,
        "osc_2_unison_detune": 5.1, "osc_2_tune": 0.03,
        "osc_2_stereo_spread": 1.0,
        "filter_1_on": 1.0, "filter_1_model": 0.0, "filter_1_style": 0.0,
        "filter_1_cutoff": hz_to_semitones(6000.0), "filter_1_resonance": 0.2,
        "filter_1_keytrack": 0.5, "filter_1_mix": 1.0,
        "chorus_on": 1.0, "chorus_voices": 4.0, "chorus_dry_wet": 0.4,
        "chorus_spread": 1.0,
    })
    p, m = spectral.frame_spread(12.0)
    params.update(p); mods += m
    return params, mods


def hoover() -> tuple[dict, list]:
    """Hoover / Dominator stab -- rave, hardcore, jungle.

    A detuned saw stack with hard sync phase distortion, swept downward by an
    envelope. The sync tear is what makes it scream rather than just buzz.
    """
    params, mods = {}, []
    params.update({
        "osc_1_on": 1.0, "osc_1_level": 0.75, "osc_1_unison_voices": 5.0,
        "osc_1_unison_detune": 6.0, "osc_1_stereo_spread": 0.8,
        "osc_2_on": 1.0, "osc_2_level": 0.5, "osc_2_transpose": -12.0,
        "osc_2_unison_voices": 3.0, "osc_2_unison_detune": 4.0,
        "filter_1_on": 1.0, "filter_1_model": 2.0, "filter_1_style": 0.0,
        "filter_1_cutoff": hz_to_semitones(2400.0), "filter_1_resonance": 0.45,
        "filter_1_mix": 1.0,
    })
    p, m = spectral.phase_distort("sync", amount=0.62, osc=1)
    params.update(p); mods += m
    mods += [("env_2", "osc_1_distortion_amount", -0.35),
             ("env_2", "filter_1_cutoff", 0.4)]
    return params, mods


def fm_bell() -> tuple[dict, list]:
    """Inharmonic bell / metallic -- ambient, IDM, soundtrack.

    Vital has no FM operator stack, so the bell comes from Inharmonic Stretch
    pulling partials off their integer ratios. That is genuinely a different
    route to the same timbre, and it morphs continuously, which an FM ratio
    cannot.
    """
    params, mods = {}, []
    params.update({
        "osc_1_on": 1.0, "osc_1_level": 0.7, "osc_1_unison_voices": 2.0,
        "osc_1_unison_detune": 1.8,
        "osc_2_on": 1.0, "osc_2_level": 0.3, "osc_2_transpose": 19.0,  # +octave+fifth
        "osc_2_unison_voices": 1.0, "osc_2_random_phase": 1.0,
        "filter_1_on": 1.0, "filter_1_model": 3.0, "filter_1_style": 0.0,
        "filter_1_cutoff": hz_to_semitones(4200.0), "filter_1_resonance": 0.15,
        "filter_1_keytrack": 0.6, "filter_1_mix": 1.0,
    })
    p, m = spectral.spectral_morph("inharmonic_stretch", amount=0.55, spread=0.2)
    params.update(p); mods += m
    mods += [("env_2", "osc_1_spectral_morph_amount", -0.3)]
    return params, mods


def organ() -> tuple[dict, list]:
    """Drawbar organ -- gospel, house, psych rock.

    Harmonics stacked at octaves and fifths rather than detuned. `stack_style`
    does it inside one oscillator, which is both cheaper and tighter than
    layering three.
    """
    params, mods = {}, []
    params.update({
        "osc_1_on": 1.0, "osc_1_level": 0.75,
        "osc_2_on": 1.0, "osc_2_level": 0.35, "osc_2_transpose": 12.0,
        "filter_1_on": 1.0, "filter_1_model": 0.0, "filter_1_style": 0.0,
        "filter_1_cutoff": hz_to_semitones(3200.0), "filter_1_resonance": 0.1,
        "filter_1_mix": 1.0,
        "chorus_on": 1.0, "chorus_voices": 2.0, "chorus_dry_wet": 0.35,
        "chorus_frequency": -1.0,  # faster: closer to a rotary speaker
    })
    p, m = spectral.stacked_unison(style=4, voices=4, detune=0.6)
    params.update(p); mods += m
    return params, mods


def vocal_formant() -> tuple[dict, list]:
    """Talking synth -- the formant filter, used by 1 of 75 installed presets.

    `formant_x`/`formant_y` map onto a vowel space, so modulating them makes
    the sound move between vowels. Being nearly absent from the packs makes
    this the most distinctive territory available.
    """
    params, mods = {}, []
    params.update({
        "osc_1_on": 1.0, "osc_1_level": 0.8, "osc_1_unison_voices": 3.0,
        "osc_1_unison_detune": 2.4, "osc_1_stereo_spread": 0.6,
        "osc_2_on": 0.0,
    })
    p, m = spectral.formant_filter(x=0.4, y=0.55, slot=1)
    params.update(p); mods += m
    p, m = spectral.spectral_morph("vocode", amount=0.45)
    params.update(p); mods += m
    mods += [("lfo_1", "filter_1_formant_x", 0.45),
             ("lfo_2", "filter_1_formant_y", 0.3)]
    return params, mods


def granular_texture() -> tuple[dict, list]:
    """Smeared texture -- ambient, drone, Flume-style beds.

    `Smear` blurs partials into a noise-like cloud, which is the closest Vital
    gets to granular without a sampler. Paired with Phase Disperse on the
    second oscillator so the two decorrelate.
    """
    params, mods = {}, []
    params.update({
        "osc_1_on": 1.0, "osc_1_level": 0.6, "osc_1_unison_voices": 6.0,
        "osc_1_unison_detune": 3.4, "osc_1_stereo_spread": 1.0,
        "osc_2_on": 1.0, "osc_2_level": 0.45, "osc_2_transpose": 7.0,
        "osc_2_unison_voices": 4.0, "osc_2_unison_detune": 2.8,
        "osc_2_random_phase": 1.0, "osc_2_stereo_spread": 1.0,
        "filter_1_on": 1.0, "filter_1_model": 0.0, "filter_1_style": 0.0,
        "filter_1_cutoff": hz_to_semitones(2800.0), "filter_1_resonance": 0.2,
        "filter_1_mix": 1.0,
        "reverb_on": 1.0, "reverb_size": 0.95, "reverb_decay_time": 3.0,
        "reverb_dry_wet": 0.55, "reverb_pre_low_cutoff": 55.0,
    })
    for p, m in (
        spectral.spectral_morph("smear", amount=0.6, spread=0.3, osc=1),
        spectral.spectral_morph("phase_disperse", amount=0.5, osc=2),
        spectral.frame_spread(24.0, osc=1),
    ):
        params.update(p); mods += m
    mods += [("lfo_1", "osc_1_spectral_morph_amount", 0.3),
             ("random_3", "osc_2_spectral_morph_amount", 0.25)]
    params.update({"random_3_style": 2.0, "random_3_frequency": -3.0})
    return params, mods


def karplus_pluck() -> tuple[dict, list]:
    """Plucked string -- the comb filter, used by 28% of the installed packs.

    A comb filter is a delay line with feedback, which is the physical model of
    a plucked string. Excite it with a short burst and you get a string tone
    nothing in the oscillator section can produce.
    """
    params, mods = {}, []
    params.update({
        "osc_1_on": 1.0, "osc_1_level": 0.7, "osc_1_unison_voices": 1.0,
        "osc_2_on": 0.0,
        "sample_on": 1.0, "sample_level": 0.35, "sample_keytrack": 0.0,
        "sample_loop": 0.0, "sample_destination": 0.0,  # noise burst, into filter
    })
    p, m = spectral.second_filter("comb", "12db", hz_to_semitones(500.0), 0.8)
    params.update(p); mods += m
    params.update({
        "filter_1_on": 1.0, "filter_1_model": 6.0, "filter_1_style": 0.0,
        "filter_1_cutoff": hz_to_semitones(700.0), "filter_1_resonance": 0.75,
        "filter_1_keytrack": 1.0, "filter_1_mix": 1.0,
    })
    return params, mods


def wobble() -> tuple[dict, list]:
    """Dubstep wobble -- a tempo-synced LFO slamming a resonant lowpass.

    The wobble is the LFO; the growl is the wavetable morph underneath it. Sync
    matters -- a free-running LFO drifts out of time with the track.
    """
    return (
        {
            "osc_1_on": 1.0, "osc_1_level": 0.85, "osc_1_transpose": -12.0,
            "osc_1_unison_voices": 3.0, "osc_1_unison_detune": 2.2,
            "osc_2_on": 1.0, "osc_2_level": 0.4, "osc_2_transpose": -12.0,
            "osc_2_tune": 0.04,
            "filter_1_on": 1.0, "filter_1_model": 2.0, "filter_1_style": 1.0,
            "filter_1_cutoff": hz_to_semitones(200.0), "filter_1_resonance": 0.6,
            "filter_1_drive": 6.0, "filter_1_mix": 1.0,
            "lfo_1_sync": 1.0, "lfo_1_tempo": 6.0,
            "distortion_on": 1.0, "distortion_type": 0.0,
            "distortion_drive": 9.0, "distortion_mix": 0.45,
        },
        [("lfo_1", "filter_1_cutoff", 0.7), ("lfo_2", "osc_1_wave_frame", 0.4)],
    )


def chiptune() -> tuple[dict, list]:
    """Chiptune -- NES/C64. Pulse-width phase distortion, no filter at all.

    The character is the *absence* of filtering plus hard quantisation. Any
    lowpass immediately makes it sound like a synth imitating a chip instead of
    a chip.
    """
    params, mods = {}, []
    params.update({
        "osc_1_on": 1.0, "osc_1_level": 0.8, "osc_1_unison_voices": 1.0,
        "osc_2_on": 1.0, "osc_2_level": 0.4, "osc_2_transpose": 12.0,
        "osc_2_unison_voices": 1.0,
        "filter_1_on": 0.0, "filter_2_on": 0.0,
        "polyphony": 3.0,
    })
    for p, m in (
        spectral.phase_distort("pulse", amount=0.35, osc=1),
        spectral.phase_distort("quantize", amount=0.6, osc=2),
    ):
        params.update(p); mods += m
    mods += [("lfo_1", "osc_1_distortion_amount", 0.3)]
    return params, mods


ALL_GENRES = {
    "reese": reese,
    "acid": acid,
    "supersaw": supersaw,
    "hoover": hoover,
    "fm_bell": fm_bell,
    "organ": organ,
    "vocal_formant": vocal_formant,
    "granular_texture": granular_texture,
    "karplus_pluck": karplus_pluck,
    "wobble": wobble,
    "chiptune": chiptune,
}
