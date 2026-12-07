"""Pawn Shop Keys -- lofi Rhodes/bell pluck, pitched down an octave.

Down Sample aliasing for cheap-sampler character, hiss floor, short plucky decay.
"""

from vitalkit import lofi
from vitalkit.samples import white_noise
from vitalkit.units import hz_to_semitones, seconds_to_env
from vitalkit.waves import harmonic_wave, wave_source

NAME = "Pawn Shop Keys"
STYLE = "Keys"
COMMENT = "Lofi Rhodes/bell pluck, octave down, Down Sample aliasing."
MACROS = ["AGE", "WARMTH", "PLUCK", "DIRT"]

# A Rhodes tine is mostly fundamental plus odd harmonics. The bell frame leans
# on a high partial (the 11th) to get the inharmonic clang without a real
# inharmonic oscillator.
_RHODES = harmonic_wave([1.0, 0.0, 0.40, 0.0, 0.18, 0.0, 0.08])
_BELL = harmonic_wave(
    [1.0, 0.05, 0.12, 0.0, 0.3, 0.0, 0.0, 0.0, 0.0, 0.0, 0.55, 0.0, 0.2]
)
_SOFT = harmonic_wave([1.0, 0.08])

WAVETABLES = [
    wave_source("Tine Morph", [_RHODES, _BELL]),
    wave_source("Bell", [_BELL]),
    wave_source("Soft Sine", [_SOFT]),
]

SAMPLE = white_noise(2048, seed=37)

_params = {
    "volume": 5473.0404,
    "polyphony": 8.0,
    "bypass": 0.0,
    # --- the tine, an octave down --------------------------------------------
    "osc_1_on": 1.0,
    "osc_1_level": 0.70,
    "osc_1_transpose": -12.0,
    "osc_1_unison_voices": 2.0,
    "osc_1_unison_detune": 0.15,
    "osc_1_stereo_spread": 0.5,
    "osc_1_midi_track": 1.0,
    "osc_1_destination": 0.0,
    "osc_1_wave_frame": 0.0,
    # --- the bell component an octave up, quiet ------------------------------
    "osc_2_on": 1.0,
    "osc_2_level": 0.25,
    "osc_2_transpose": 12.0,
    "osc_2_unison_voices": 1.0,
    "osc_2_stereo_spread": 0.6,
    "osc_2_random_phase": 1.0,
    "osc_2_destination": 0.0,
    "osc_3_on": 0.0,
    # --- Dirty filter model: grubbier than Analog ----------------------------
    "filter_1_on": 1.0,
    "filter_1_model": 1.0,  # Dirty
    "filter_1_style": 0.0,  # 12dB
    "filter_1_cutoff": hz_to_semitones(1500.0),
    "filter_1_resonance": 0.20,
    "filter_1_drive": 0.25,
    "filter_1_keytrack": 0.4,
    "filter_1_mix": 1.0,
    "filter_1_filter_input": 0.0,
    # --- amp: instant attack, short decay, small tail ------------------------
    "env_1_attack": seconds_to_env(0.001),
    "env_1_decay": seconds_to_env(0.5),
    "env_1_sustain": 0.15,
    "env_1_release": seconds_to_env(0.4),
    # --- env_2 closes the filter faster than the note decays ----------------
    "env_2_attack": seconds_to_env(0.001),
    "env_2_decay": seconds_to_env(0.30),
    "env_2_sustain": 0.0,
    "env_2_release": seconds_to_env(0.25),
    "lfo_1_frequency": -3.0,
    "lfo_1_sync": 0.0,
    # --- subtle phaser: movement without the pad's full haze -----------------
    "phaser_on": 1.0,
    "phaser_center": 75.0,
    "phaser_feedback": 0.3,
    "phaser_mod_depth": 8.0,  # semitones; much narrower than the pad's 20
    "phaser_frequency": -4.0,
    "phaser_dry_wet": 0.3,
    # --- light chorus and a small room ---------------------------------------
    "chorus_on": 1.0,
    "chorus_voices": 2.0,
    "chorus_dry_wet": 0.3,
    "chorus_spread": 0.7,
    "chorus_frequency": -4.0,
    "reverb_on": 1.0,
    "reverb_size": 0.35,
    "reverb_decay_time": -0.5,
    "reverb_dry_wet": 0.22,
    "reverb_pre_low_cutoff": 48.0,
}

_mods = [
    ("env_2", "filter_1_cutoff", 0.45),
    ("velocity", "osc_2_level", 0.35),  # harder hits ring the bell
    ("velocity", "filter_1_cutoff", 0.30),
    ("lfo_1", "osc_1_wave_frame", 0.18),
]

# The heaviest degradation of the four: Down Sample aliasing is the cheap-digital
# sound, and the hiss floor is pushed up to 0.10.
for _p, _m in (
    lofi.hiss(0.10),
    lofi.drift(depth=0.10, rate_hz=0.22, random_slot=1, osc=1),
    lofi.bandlimit(high_cut_semitones=90.0, high_gain_db=-8.0),
    lofi.grit("downsample", drive_db=4.0, mix=0.25),
):
    _params.update(_p)
    _mods += _m

PARAMS = _params
MODS = _mods

TUNING = """
**What makes this sound what it is**

A Rhodes tine is mostly fundamental plus *odd* harmonics -- that's the
`[1.0, 0, 0.40, 0, 0.18, 0, 0.08]` frame, with every even harmonic at zero. The
bell frame instead leans hard on the 11th harmonic, which is what produces the
metallic clang. `osc_2` plays that bell an octave up at low level, and velocity
is wired to its level at 0.35, so hitting harder brings out the clang the way a
real tine does.

`PLUCK` is `env_2` into `filter_1_cutoff`. As with the bass, env_2's decay
(0.30 s) is shorter than env_1's (0.50 s), so the filter shuts while the note is
still ringing. That mismatch is the pluck. Make them equal and it becomes an
organ.

`DIRT` is **Down Sample**, not Bit Crush. The two are often used
interchangeably and shouldn't be: Bit Crush quantises amplitude and sounds
gravelly, while Down Sample decimates the sample rate and produces *aliasing* --
false high partials that read as a cheap sampler or an old digital keyboard.
This sound wants aliasing. At 0.25 mix it's character; at 0.6 it's a broken
ROM chip.

`AGE` is the combination doing the heavy lifting: hiss at 0.10 (the highest of
the four), bandlimit at -8 dB from 90 semitones (~1.7 kHz, quite dark), and
0.10 drift. Together they place it on worn tape rather than in a studio.

The phaser is here too but at `mod_depth` 8 semitones against the pad's 20 --
enough to keep it from sitting still, not enough to swirl.

**Pitched down an octave** via `osc_1_transpose` = -12, which is why it sits
where lofi hip-hop keys usually do. Play it two octaves up and it becomes a
bell/glockenspiel instead -- genuinely useful, and the same recipe.

**To make it cleaner:** `grit` mix to 0.1 and `bandlimit` gain to -3 gives you a
usable electric piano with just a hint of age.
"""
