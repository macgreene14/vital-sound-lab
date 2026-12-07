"""Odyssey Lead -- HOME, "Resonance".

Two seven-voice detuned saw stacks, resonant and very wide, with a dotted
eighth delay. Retro-futurist rather than hazy.
"""

from vitalkit import lofi
from vitalkit.samples import white_noise
from vitalkit.units import hz_to_semitones, seconds_to_env
from vitalkit.waves import harmonic_wave, wave_source

NAME = "Odyssey Lead"
STYLE = "Lead"
COMMENT = 'HOME "Resonance". Detuned saw stacks, resonant filter, wide chorus.'
MACROS = ["WOBBLE", "SHIMMER", "DRIVE", "SPACE"]

_SAW = harmonic_wave([1.0 / n for n in range(1, 41)])
_BRIGHT_SAW = harmonic_wave([1.0 / (n**0.8) for n in range(1, 41)])
_PULSE = harmonic_wave([1.0 / n if n % 2 else 0.0 for n in range(1, 41)])

WAVETABLES = [
    wave_source("Saw Stack", [_SAW, _BRIGHT_SAW]),
    wave_source("Saw Stack", [_SAW, _PULSE]),
    wave_source("Saw", [_SAW]),
]

SAMPLE = white_noise(2048, seed=23)

_params = {
    "volume": 5473.0404,
    "polyphony": 6.0,
    "bypass": 0.0,
    "portamento_time": -7.0,  # exponential; a short glide, not a slide
    "portamento_force": 0.0,
    # --- stack one ------------------------------------------------------------
    "osc_1_on": 1.0,
    "osc_1_level": 0.60,
    "osc_1_unison_voices": 7.0,
    "osc_1_unison_detune": 0.40,
    "osc_1_unison_blend": 0.85,
    "osc_1_stereo_spread": 1.0,
    "osc_1_midi_track": 1.0,
    "osc_1_destination": 0.0,
    "osc_1_wave_frame": 0.0,
    # --- stack two, barely sharp so the two beat against each other ----------
    "osc_2_on": 1.0,
    "osc_2_level": 0.55,
    "osc_2_tune": 0.02,
    "osc_2_unison_voices": 7.0,
    "osc_2_unison_detune": 0.45,
    "osc_2_unison_blend": 0.85,
    "osc_2_stereo_spread": 1.0,
    "osc_2_destination": 0.0,
    "osc_3_on": 0.0,
    # --- the resonance the track is named for --------------------------------
    "filter_1_on": 1.0,
    "filter_1_model": 0.0,  # Analog
    "filter_1_style": 0.0,  # 12dB
    "filter_1_cutoff": hz_to_semitones(2600.0),
    "filter_1_resonance": 0.55,
    "filter_1_keytrack": 0.45,
    "filter_1_mix": 1.0,
    "filter_1_filter_input": 0.0,
    # --- amp: quick in, sings, tail ------------------------------------------
    "env_1_attack": seconds_to_env(0.02),
    "env_1_decay": seconds_to_env(1.5),
    "env_1_sustain": 0.9,
    "env_1_release": seconds_to_env(0.5),
    "env_2_attack": seconds_to_env(0.3),
    "env_2_decay": seconds_to_env(2.0),
    "env_2_sustain": 0.5,
    "lfo_1_frequency": -2.5,
    "lfo_1_sync": 0.0,
    # --- chorus at full spread: the lushness ---------------------------------
    "chorus_on": 1.0,
    "chorus_voices": 4.0,
    "chorus_dry_wet": 0.5,
    "chorus_spread": 1.0,
    "chorus_frequency": -3.5,
    "chorus_feedback": 0.35,
    "chorus_mod_depth": 0.45,
    # --- dotted-eighth ping pong ---------------------------------------------
    "delay_on": 1.0,
    "delay_style": 2.0,  # Ping Pong
    "delay_sync": 1.0,
    "delay_tempo": 7.0,
    "delay_feedback": 0.35,
    "delay_dry_wet": 0.25,
    "delay_filter_cutoff": 90.0,
    "delay_filter_spread": 0.4,
    # --- modest room ---------------------------------------------------------
    "reverb_on": 1.0,
    "reverb_size": 0.55,
    "reverb_decay_time": 0.5,
    "reverb_dry_wet": 0.25,
    "reverb_pre_low_cutoff": 45.0,
}

_mods = [
    ("env_2", "osc_1_wave_frame", 0.30),
    ("lfo_1", "filter_1_cutoff", 0.12),
    ("mod_wheel", "filter_1_cutoff", 0.35),
    ("velocity", "env_1_attack", -0.15),
]

for _p, _m in (
    lofi.hiss(0.05),
    lofi.drift(depth=0.08, rate_hz=0.35, random_slot=1, osc=1),
    lofi.drift(depth=0.06, rate_hz=0.28, random_slot=2, osc=2),
    lofi.bandlimit(high_cut_semitones=104.0, high_gain_db=-4.0),
    lofi.grit("softclip", drive_db=5.0, mix=0.25),
):
    _params.update(_p)
    _mods += _m

PARAMS = _params
MODS = _mods

TUNING = """
**What makes this sound what it is**

Fourteen saw voices. `osc_1` and `osc_2` each run `unison_voices` at 7 with
detune around 0.4, and `osc_2` is tuned two cents sharp (`osc_2_tune` = 0.02).
That tiny offset is doing more work than it looks -- it makes the two stacks
beat slowly against each other, which is the difference between "wide" and
"alive". Set it to 0 and the sound collapses inward.

`filter_1_resonance` at **0.55** is the title parameter. It puts an audible peak
at the cutoff so the filter rings rather than just attenuating. Below about 0.4
the lead goes flat and polite; above 0.7 it starts whistling and will fight a
vocal. `keytrack` at 0.45 keeps that peak moving with the melody instead of
parking on one pitch.

`SHIMMER` is the chorus: 4 voices, `spread` at maximum, 50% wet. This is where
the retro-futurist gloss comes from. `SPACE` is the ping-pong delay, synced to
dotted eighths (`delay_tempo` 7 with `delay_sync` on) -- the rhythm that makes
synthwave leads feel like they're chasing themselves.

`WOBBLE` runs **two** independent drifts, one per oscillator stack at slightly
different rates (0.35 and 0.28 Hz). Two uncorrelated drifts beat against each
other, which sounds like tape; one shared drift would just slide the whole
sound sharp and flat together and read as a pitch bend.

Drift is 0.08 here -- more than the bass (0.04), less than the pad (0.12). A
lead is exposed, so wobble is noticeable, but it's the melody and has to stay
in tune enough to sit in a chord.

**To push it:** `mod_wheel` is already wired to cutoff at 0.35, so you have a
filter sweep under your left hand. **To thin it for a busy mix:** drop
`osc_2_level` and pull `chorus_dry_wet` to 0.3.
"""
