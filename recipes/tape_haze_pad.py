"""Tape Haze Pad -- Tame Impala x Flume.

A slow-morphing wavetable under a phaser, drifting gently out of tune.
"""

from vitalkit import lofi
from vitalkit.samples import white_noise
from vitalkit.units import hz_to_semitones, seconds_to_env
from vitalkit.waves import harmonic_wave, wave_source

NAME = "Tape Haze Pad"
STYLE = "Pad"
COMMENT = "Tame Impala x Flume. Morphing wavetable under a phaser, drifting."
MACROS = ["DRIFT", "HAZE", "WIDTH", "AIR"]

# Three frames the morph travels between: near-sine, soft saw, hollow (odd
# harmonics only). osc_1_wave_frame under lfo_1 sweeps sine -> saw -> hollow,
# which is where all the slow movement comes from.
_NEAR_SINE = harmonic_wave([1.0, 0.1, 0.04])
_SOFT_SAW = harmonic_wave([1.0 / n for n in range(1, 33)])
_HOLLOW = harmonic_wave([1.0 / n if n % 2 else 0.0 for n in range(1, 33)])

WAVETABLES = [
    wave_source("Haze Morph", [_NEAR_SINE, _SOFT_SAW, _HOLLOW]),
    wave_source("Haze Morph", [_NEAR_SINE, _SOFT_SAW, _HOLLOW]),
    wave_source("Sine", [_NEAR_SINE]),
]

SAMPLE = white_noise(2048, seed=11)

_params = {
    "volume": 5473.0404,
    "polyphony": 8.0,
    "bypass": 0.0,
    # --- oscillator 1: the body, wide and detuned -----------------------------
    "osc_1_on": 1.0,
    "osc_1_level": 0.65,
    "osc_1_unison_voices": 6.0,
    "osc_1_unison_detune": 0.35,
    "osc_1_unison_blend": 0.8,
    "osc_1_stereo_spread": 1.0,
    "osc_1_midi_track": 1.0,
    "osc_1_destination": 0.0,
    "osc_1_wave_frame": 0.0,
    # --- oscillator 2: an octave up, quiet, random phase for thickness -------
    "osc_2_on": 1.0,
    "osc_2_level": 0.30,
    "osc_2_transpose": 12.0,
    "osc_2_unison_voices": 4.0,
    "osc_2_unison_detune": 0.45,
    "osc_2_stereo_spread": 1.0,
    "osc_2_random_phase": 1.0,
    "osc_2_destination": 0.0,
    "osc_3_on": 0.0,
    # --- filter: analogue lowpass, keytracked so high notes stay open --------
    "filter_1_on": 1.0,
    "filter_1_model": 0.0,  # Analog
    "filter_1_style": 0.0,  # 12dB
    "filter_1_cutoff": hz_to_semitones(1200.0),
    "filter_1_resonance": 0.25,
    "filter_1_keytrack": 0.3,
    "filter_1_mix": 1.0,
    "filter_1_filter_input": 0.0,
    # --- amp envelope: slow in, slow out ------------------------------------
    "env_1_attack": seconds_to_env(0.6),
    "env_1_decay": seconds_to_env(4.0),
    "env_1_sustain": 0.8,
    "env_1_release": seconds_to_env(2.0),
    # --- env 2 and the LFOs that do the moving ------------------------------
    "env_2_attack": seconds_to_env(2.0),
    "env_2_decay": seconds_to_env(6.0),
    "env_2_sustain": 0.6,
    "lfo_1_frequency": -3.0,  # exponential: very slow, ~8 bars
    "lfo_1_sync": 0.0,
    "lfo_2_frequency": -2.0,
    "lfo_2_sync": 0.0,
    # --- phaser: the Tame Impala signature ----------------------------------
    "phaser_on": 1.0,
    "phaser_center": 80.0,  # semitones
    "phaser_feedback": 0.5,
    "phaser_mod_depth": 20.0,  # semitones, NOT 0..1
    "phaser_frequency": -3.5,  # exponential, slow sweep
    "phaser_dry_wet": 0.6,
    "phaser_blend": 1.0,
    # --- chorus: width --------------------------------------------------------
    "chorus_on": 1.0,
    "chorus_voices": 3.0,
    "chorus_dry_wet": 0.45,
    "chorus_spread": 1.0,
    "chorus_frequency": -4.0,
    "chorus_feedback": 0.3,
    # --- reverb: big, with the lows pre-cut so it stays hazy not muddy -------
    "reverb_on": 1.0,
    "reverb_size": 0.85,
    "reverb_decay_time": 2.0,  # exponential secs
    "reverb_dry_wet": 0.45,
    "reverb_pre_low_cutoff": 50.0,
    "reverb_pre_high_cutoff": 105.0,
    "reverb_low_shelf_gain": -4.0,
}

_mods = [
    ("lfo_1", "osc_1_wave_frame", 0.45),  # the morph
    ("lfo_1", "osc_2_wave_frame", 0.35),
    ("lfo_2", "filter_1_cutoff", 0.20),
    ("env_2", "osc_2_level", 0.25),
    ("random_2", "phaser_center", 0.30),
]

# Heavy lofi: hiss floor, tape drift, top end rolled off, gentle saturation.
for _p, _m in (
    lofi.hiss(0.09),
    lofi.drift(depth=0.12, rate_hz=0.25, random_slot=1, osc=1),
    lofi.bandlimit(high_cut_semitones=98.0, high_gain_db=-7.0),
    lofi.grit("softclip", drive_db=4.0, mix=0.20),
):
    _params.update(_p)
    _mods += _m

# random_2 drives the phaser sweep; drift() only configured random_1.
_params.update({"random_2_style": 0.0, "random_2_frequency": -2.5})

PARAMS = _params
MODS = _mods

TUNING = """
**What makes this sound what it is**

The movement is a wavetable morph, not an LFO on a filter. `osc_1_wave_frame`
walks through three frames -- near-sine, soft saw, hollow -- and `lfo_1` drives
it at roughly eight bars per cycle. Mod slot 1's amount (0.45) sets how far it
travels: at 0.1 the pad barely breathes, at 0.9 it churns. This is the first
knob to reach for.

`DRIFT` is the tape wobble: a Perlin random LFO into `osc_1_tune` at depth 0.12.
Perlin drifts smoothly where Sample & Hold would step. Past about 0.2 it stops
sounding like tape and starts sounding like a broken tuner -- that threshold is
worth hearing once so you know where the edge is.

`HAZE` is the phaser. Note `phaser_mod_depth` is in **semitones** on a 0-48
scale, not 0-1, so the 20.0 here is a wide sweep; dropping it to 4 gives a much
subtler shimmer. `phaser_frequency` is exponential (log2 Hz), so -3.5 is slow;
each +1 doubles the rate.

The filter sits at 1200 Hz with `keytrack` at 0.3, which is why high notes stay
bright instead of getting swallowed. Set keytrack to 0 and the top octave goes
dull -- useful if you want the pad to sink under a vocal.

**To make it dirtier:** raise `grit` mix past 0.2, or switch it from `softclip`
to `bitcrush`. **To clean it up:** drop hiss to 0.03 and pull `bandlimit`'s gain
from -7 dB toward -2.

**Watch out:** the attack is 0.6 s, so this will feel broken if you audition it
with short stabs. Play long chords.
"""
