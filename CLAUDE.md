# Macgreene — Vital preset library

Hand-authored Vital presets, compiled from Python recipes. This file is the
working knowledge: what Vital's file format actually requires, how to get a
given quality out of the synth, and what makes each sound in this pack tick.

Build with `python3 build.py`. Presets land in `Presets/`, which Vital browses
as the **Macgreene** pack via a symlink from `~/Music/Vital/Macgreene`.

---

## Part 1 — The format contract

Read this before changing anything structural. It was established by reading
Vital's source (`load_save.cpp`, `synth_base.cpp`, `sample_source.cpp`,
`line_generator.cpp`) after two failed attempts at a loadable preset, and it is
not guessable from the outside.

### "Preset file is corrupted." does not mean the file is malformed

`SynthBase::loadFromFile` wraps both the JSON parse *and* the entire state load
in one `try`:

```cpp
try {
    json parsed_json_state = json::parse(preset.loadFileAsString().toStdString(), nullptr);
    if (!loadFromJson(parsed_json_state)) {
      error = "Preset was created with a newer version.";
      return false;
    }
    active_file_ = preset;
}
catch (const json::exception& e) {
    error = "Preset file is corrupted.";
    return false;
}
```

So that dialog means **any `json::exception` thrown anywhere during loading**.
Perfectly valid JSON produces it. If you see it, you have a type error
somewhere in the state, not a damaged file.

### `settings["sample"]` is required

This is the one that bites. `LoadSave::jsonToState` reads four non-scalar keys
out of `settings` without checking they exist, but the helpers differ:

| Key | Tolerance |
|-----|-----------|
| `sample` | **None.** `loadSample`'s `if (sample)` tests the C++ `Sample*` pointer, *not* the json, then calls `Sample::jsonToState` regardless. That reads `data["length"]`, `data["sample_rate"]` and `data["samples"]` unguarded, so a missing key throws. |
| `lfos` | Harmless if absent — `loadLfos` iterates with no guard, but a null json yields an empty range. Include 8 entries anyway, for parity with real presets. |
| `wavetables` | Safe — `loadWavetables` returns early without a wavetable creator. |
| `modulations` | Safe — endpoint names are validated and unknown ones skipped. |

### Two failure modes Vital never reports

Both produce a preset that loads cleanly and sounds wrong. `vitalkit/validate.py`
treats both as errors, because nothing else will tell you:

- **A misspelled scalar parameter.** `loadControls` iterates the synth's own
  control map and looks each name up in your JSON. Extra keys are never read, so
  `filter_1_cuttoff` is silently dropped and the filter stays at its default.
- **An invalid mod source or destination.** `loadModulations` checks both
  endpoints against the engine and `continue`s past anything unknown, so the
  modulation simply doesn't happen.

### Scalar parameters are optional

Anything absent falls back to `Parameters::getDetails(name).default_value`. A
35-parameter preset is completely valid — recipes only need to state what makes
their sound distinctive. There are 772 parameters in total (the union across the
installed packs, in `vitalkit/param_names.txt`).

### Encodings

| Thing | Format |
|-------|--------|
| Wave Source `wave_data` | 2048 little-endian float32, −1..1, base64 → exactly 8192 bytes decoded, ~11 KB base64 |
| `sample.samples` | base64 of `length` little-endian int16 → `length * 2` bytes |
| `lfos[n]` | 8 entries; `len(points) == 2 * num_points`, `len(powers) == num_points`, `smooth` is a bool |
| `modulations` | 64 slots of `{source, destination}`; slot *i* pairs with the scalar `modulation_{i+1}_amount` |
| `synth_version` | `"1.5.5"`. Anything newer than the installed app makes `jsonToState` return false |

A preset's **display name comes from the filename**, not the JSON —
`loadFromFile` calls `setPresetName(getFileNameWithoutExtension())`. `build.py`
derives the filename from the recipe's `NAME` so the two cannot disagree.

### No automated audio verification

Vital 1.5.5's `--render` segfaults in `processCommandLine` on any file path,
including factory presets — it is not something we are doing wrong, and seven
invocation forms were tried. Ableton has no CLI and no AppleScript dictionary,
so it can't substitute. **Correctness is checked structurally; sound is judged by
ear.** If automated rendering ever becomes worth it, hosting the Vital VST3
headlessly through `pedalboard` or `dawdreamer` is the known route.

---

## Part 2 — Tuning vocabulary

How to get a quality out of Vital. Units first, because these two are the ones
most often guessed wrong.

### Units that aren't what they look like

| Parameter | Scale | Conversion |
|-----------|-------|-----------|
| `env_*_attack` / `_decay` / `_release` | **Quartic**, raw 0..2.37842 | seconds = raw⁴, so raw 1.0 is exactly 1 s and the max is 32 s. Use `units.seconds_to_env()` |
| `filter_*_cutoff`, `phaser_center`, `eq_*_cutoff` | **Semitones** (MIDI note numbers), 8..136 | 60 is middle C. Use `units.hz_to_semitones()` |
| `phaser_mod_depth` | **Semitones**, 0..48, default 24 | A value under 1.0 is effectively no phasing |
| `lfo_*_frequency`, `random_*_frequency`, `phaser_frequency`, `reverb_decay_time` | **Exponential** (log2) | 0.0 is 1 Hz; each −1 halves the rate |
| `sample_level` | **Quadratic** | Gain is roughly the square, so raw 0.08 is about −44 dB |
| `volume` | kSquareRoot, 0..7399.44 | 5473.0404 is the source default — unity. Every factory preset clusters near it |
| `resonance` | Linear 0..1 | Displayed as a percentage |

### Qualities → parameters

**Warmth.** `grit("softclip")` at low drive and 0.2–0.3 mix, plus
`bandlimit(high_gain_db=-3..-6)`. Saturation adds even harmonics; the shelf
removes the brittle top. Also try `filter_1_model` = 1 (Dirty) over 0 (Analog).

**Haze.** The phaser, which is the Tame Impala signature. `phaser_mod_depth`
16–24 semitones for a wide swirl, 4–8 for a shimmer. `phaser_frequency` around
−3.5 is slow enough to feel like weather rather than an effect. Add
`chorus_spread` at 1.0 for width underneath.

**Wobble.** A Perlin `random_*` LFO into `osc_*_tune` — `lofi.drift()`. Perlin
drifts smoothly; Sample & Hold (style 1) steps, which sounds like a glitch not a
tape. Depth guide: **0.04** on bass (more reads as out of tune), **0.08** on
leads, **0.12** on pads, and past **0.2** anything sounds broken rather than
vintage. Two independent drifts at different rates beat against each other and
sound much more like tape than one shared drift, which just slides everything
sharp and flat together.

**Grit.** `distortion_type` 4 = **Bit Crush** quantises amplitude — gravelly,
sits well on bass. 5 = **Down Sample** decimates the sample rate and produces
*aliasing*, which reads as a cheap sampler or old digital keyboard. These are
not interchangeable; pick by whether you want gravel or false high partials.
Always keep `distortion_mix` partial (0.2–0.4) on anything with a fundamental
worth preserving — full-wet bitcrush on a sub loses the bass entirely.

**Width.** `osc_*_unison_voices` 6–7 with `unison_detune` 0.35–0.45 and
`stereo_spread` 1.0. The strongest trick is two stacks with one tuned a couple
of cents off (`osc_2_tune` = 0.02) so they beat slowly against each other.
Unison on a **sub** is the exception — it smears the fundamental.

**Movement.** `osc_*_wave_frame` under an LFO, morphing between wavetable
frames. This is more interesting than an LFO on a filter because the harmonic
content changes rather than just the brightness. The mod amount sets how far it
travels.

**Bite.** `filter_1_resonance` 0.5–0.6 puts an audible ringing peak at the
cutoff. Below 0.4 is polite; above 0.7 whistles and will fight a vocal. Pair
with `filter_1_keytrack` 0.3–0.45 so the peak tracks the melody instead of
parking on one pitch.

**Pluck.** Give `env_2` a *shorter* decay than `env_1` and route it to
`filter_1_cutoff`. The filter closing while the note still sounds is what makes
a pluck. Equal decays give you an organ.

**Air, or the lack of it.** `bandlimit()` sets an EQ high shelf. 90 semitones
(~1.7 kHz) at −8 dB is properly dark lofi; 104 (~5 kHz) at −4 dB just takes the
edge off.

### Recipe contract

A module in `recipes/` exposes: `NAME`, `STYLE`, `COMMENT`, `MACROS` (exactly 4),
`WAVETABLES` (exactly 3), `PARAMS`, `MODS` as `(source, destination, amount)`
tuples, `SAMPLE`, and `TUNING`. Randomness must be seeded — builds are
byte-reproducible so `git diff` stays meaningful.

---

## Part 3 — The sounds

<!-- generated:start -->
<!-- Regenerate with `python3 build.py --docs`. Edit the recipes' TUNING
     strings, not this region. -->

### Odyssey Lead

*Lead* — HOME "Resonance". Detuned saw stacks, resonant filter, wide chorus.

**Macros:** WOBBLE · SHIMMER · DRIVE · SPACE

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

### Pawn Shop Keys

*Keys* — Lofi Rhodes/bell pluck, octave down, Down Sample aliasing.

**Macros:** AGE · WARMTH · PLUCK · DIRT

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

### Tape Haze Pad

*Pad* — Tame Impala x Flume. Morphing wavetable under a phaser, drifting.

**Macros:** DRIFT · HAZE · WIDTH · AIR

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

### Wax Sub Bass

*Bass* — Flume-adjacent. Sine sub, bitcrushed saw, envelope-swept Ladder.

**Macros:** GROWL · GRIT · SUB · DECAY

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

<!-- generated:end -->
