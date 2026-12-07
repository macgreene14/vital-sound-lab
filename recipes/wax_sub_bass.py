"""Wax Sub Bass -- Flume-adjacent.

Sine sub with a bandlimited saw on top, filter opened by an envelope, bitcrushed
without losing the fundamental.
"""

from vitalkit import lofi
from vitalkit.samples import sine
from vitalkit.units import hz_to_semitones, seconds_to_env
from vitalkit.waves import harmonic_wave, wave_source

NAME = "Wax Sub Bass"
STYLE = "Bass"
COMMENT = "Flume-adjacent. Sine sub, bitcrushed saw, envelope-swept Ladder."
MACROS = ["GROWL", "GRIT", "SUB", "DECAY"]

# Sub is nearly pure sine -- a bass that morphs its fundamental sounds unstable.
# The growl frame carries an inharmonic partial so the morph has somewhere to go.
_SUB = harmonic_wave([1.0, 0.12, 0.05])
_SAW = harmonic_wave([1.0 / n for n in range(1, 25)])
_GROWL = harmonic_wave(
    [1.0, 0.0, 0.45, 0.0, 0.3, 0.0, 0.22, 0.0, 0.0, 0.0, 0.35, 0.0, 0.18]
)

WAVETABLES = [
    wave_source("Sub Morph", [_SUB, _GROWL]),
    wave_source("Saw", [_SAW]),
    wave_source("Sine", [_SUB]),
]

# No hiss on a sub -- a noise floor under 100 Hz just muddies it.
SAMPLE = sine(2048)

_params = {
    "volume": 5473.0404,
    "polyphony": 4.0,
    "bypass": 0.0,
    "legato": 1.0,
    # --- the sub: an octave down, mono, no unison -----------------------------
    "osc_1_on": 1.0,
    "osc_1_level": 0.85,
    "osc_1_transpose": -12.0,
    "osc_1_unison_voices": 1.0,
    "osc_1_stereo_spread": 0.0,
    "osc_1_midi_track": 1.0,
    "osc_1_destination": 0.0,
    "osc_1_wave_frame": 0.0,
    # --- the saw on top for definition ---------------------------------------
    "osc_2_on": 1.0,
    "osc_2_level": 0.30,
    "osc_2_transpose": 0.0,
    "osc_2_unison_voices": 2.0,
    "osc_2_unison_detune": 0.12,
    "osc_2_stereo_spread": 0.3,
    "osc_2_destination": 0.0,
    "osc_3_on": 0.0,
    # --- Ladder lowpass, 24 dB, swept by env_2 -------------------------------
    "filter_1_on": 1.0,
    "filter_1_model": 2.0,  # Ladder
    "filter_1_style": 1.0,  # 24dB
    "filter_1_cutoff": hz_to_semitones(180.0),
    "filter_1_resonance": 0.5,
    "filter_1_drive": 0.35,
    "filter_1_keytrack": 0.2,
    "filter_1_mix": 1.0,
    "filter_1_filter_input": 0.0,
    # --- amp: immediate, with body -------------------------------------------
    "env_1_attack": seconds_to_env(0.002),
    "env_1_decay": seconds_to_env(0.8),
    "env_1_sustain": 0.55,
    "env_1_release": seconds_to_env(0.3),
    # --- env_2: the filter sweep, shorter than the amp so it snaps ----------
    "env_2_attack": seconds_to_env(0.001),
    "env_2_decay": seconds_to_env(0.25),
    "env_2_sustain": 0.0,
    "env_2_release": seconds_to_env(0.2),
    "lfo_1_frequency": -1.0,
    "lfo_1_sync": 1.0,
    # --- keep the low end tight ---------------------------------------------
    "eq_low_cutoff": hz_to_semitones(28.0),
    "eq_low_gain": -3.0,
    "compressor_on": 1.0,
}

_mods = [
    ("env_2", "filter_1_cutoff", 0.50),
    ("lfo_1", "osc_1_wave_frame", 0.35),  # the growl
    ("velocity", "filter_1_cutoff", 0.20),
]

# Bitcrush at partial mix: grit without losing the fundamental. Drift is kept
# small -- a sub that wanders in pitch reads as out of tune, not as tape.
for _p, _m in (
    lofi.drift(depth=0.04, rate_hz=0.2, random_slot=1, osc=1),
    lofi.bandlimit(high_cut_semitones=92.0, high_gain_db=-5.0),
    lofi.grit("bitcrush", drive_db=7.0, mix=0.35),
):
    _params.update(_p)
    _mods += _m

PARAMS = _params
MODS = _mods

TUNING = """
**What makes this sound what it is**

Two jobs split between two oscillators. `osc_1` is the sub -- nearly pure sine,
an octave down, mono, no unison. That last part matters: unison on a sub smears
the fundamental and the low end stops being solid. `osc_2` is a quiet saw at
pitch that gives the note definition on small speakers where the sub is
inaudible.

`GROWL` is `lfo_1` into `osc_1_wave_frame` at 0.35, morphing the sub toward a
frame with an inharmonic partial. It is tempo-synced (`lfo_1_sync` = 1), so the
growl locks to the grid.

The snap comes from `env_2` into `filter_1_cutoff` at 0.5. Note env_2's decay
(0.25 s) is deliberately much shorter than env_1's (0.8 s) -- the filter closes
while the note is still sounding, which is what makes it pluck rather than just
sustain. Lengthen env_2's decay and it turns into a pad; shorten it and it
clicks.

`GRIT` is Bit Crush at **0.35 mix**, not 1.0. That fraction is the whole trick:
full-wet bitcrush on a sub destroys the fundamental and you lose the bass
entirely. Dry signal underneath keeps the weight.

Drift is only 0.04 here against 0.12 on the pad. Bass is where pitch instability
reads as *wrong* rather than vintage -- push it past about 0.06 and it sounds
out of tune with the track instead of tape-worn.

**Watch out:** `legato` is on and polyphony is 4, so overlapping notes glide
rather than retrigger. Set `legato` to 0 if you want each note to snap.
"""
