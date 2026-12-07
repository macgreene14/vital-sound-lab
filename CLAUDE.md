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
| `osc_*_unison_detune` | **Quadratic 0..10**, default 4.47 | Not 0..1. Under 1.0 with voices stacked is inaudible. Packs median 2.54 when unison is engaged |
| `filter_*_drive` | Linear **0..20** dB | Not 0..1. Packs sit at 0 median, 4.0 at p75 |
| `phaser_center`, `eq_*_cutoff` | Semitones 8..136 | Same scale as filter cutoff |
| `osc_*_frame_spread` | ±70 | Half the wavetable frame count |

The first two of those were originally written as if their range were 0..1,
which made the "detuned saw stacks" barely detuned and the filter drive
inaudible. When a parameter's behaviour seems weaker than it should, check its
range in `synth_parameters.cpp` before turning something else up.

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

## Part 3 — Reaching past the obvious 30% of Vital

The first four recipes used two oscillators, one filter, effects and mod
routings. That is maybe 30% of the synth. Mining the installed packs showed
exactly what was being left out — `python3 mine.py` regenerates this into
`vitalkit/pack_stats.json`:

| Technique | Share of the 75 installed presets | Our first four |
|---|---|---|
| Spectral morph | 69% | unused |
| Three oscillators | 57% | unused |
| Phase distortion | 55% | unused |
| Two filters | 55% | unused |
| Post filter (fx slot) | 36% | unused |
| Sample oscillator | 35% | used (as hiss) |
| Comb filter | 28% | unused |
| Non-Perlin random | 23% | unused |
| Unison stack styles | 16% | unused |
| Frame spread | 8% | unused |
| Formant filter | 1% | unused |

`vitalkit/spectral.py` wraps these as composable helpers. The ones worth
reaching for first:

- **`spectral_morph(kind, amount, spread)`** — the biggest source of unfamiliar
  sound. Transforms the *harmonic content* of whatever table is playing, which
  is a different thing from frame morphing (crossfading between tables you
  designed). `harmonic_stretch` and `inharmonic_stretch` pull partials off
  integer ratios, which is how a saw becomes a bell. `smear` blurs partials
  into noise clouds. `spread` offsets the morph per unison voice and thickens
  it considerably.
- **`second_filter(model, style, cutoff, resonance, serial)`** — two filters in
  series carve a band instead of just rolling off a top end.
- **`phase_distort(kind, amount)`** — warps the read position rather than the
  spectrum. `sync` is the classic hard-sync tear, `pulse` gives variable-width
  pulse, `quantize` a lo-fi staircase.
- **`formant_filter(x, y)`** — vowel space. Used by **1 of 75** installed
  presets, so it is the most distinctive territory available.
- **`stacked_unison(style, voices, detune)`** — stacks octaves and fifths
  inside one oscillator rather than a flat detune cluster.

### Genre vocabularies

`vitalkit/genres.py` holds *architecture* — the oscillator, filter and routing
structure behind a recognisable sound — where `lofi` holds *treatment*. They
compose, and genres deliberately leave envelopes alone so any genre can be
built as any archetype:

```python
params, mods = {}, []
for p, m in (genres.reese(), lofi.drift(), spectral.spectral_morph("smear")):
    params.update(p); mods += m
```

`reese` (detuned saws through a notch — the notch is the part people miss),
`acid` (diode filter, high resonance, legato), `supersaw`, `hoover` (sync tear),
`fm_bell` (inharmonic stretch instead of FM operators), `organ` (stacked
fifths), `vocal_formant`, `granular_texture` (smear + phase disperse),
`karplus_pluck` (comb filter as a physical string model), `wobble`, `chiptune`
(no filter at all — that absence *is* the character).

### The lab

```bash
python3 generate.py                      # 100 presets into Presets/Lab/
python3 generate.py -n 30 --clean
python3 generate.py --promote "Pad/Amber Basin"
```

Combines archetype (envelope and role) × genre (architecture) × wavetable
family × seeded variation, then gates on **measured** distance in parameter
space so no two are near-duplicates. Everything is validated before it is
written.

These are **exploration, not finished patches** — nothing in `Presets/Lab/` has
been heard, because Vital's headless renderer is broken. They are gitignored;
`lab-seeds.json` records each recipe so any keeper is reproducible.

When you find one worth keeping, `--promote` turns it into a real recipe in
`recipes/` with its parameters inlined and a `TUNING` stub to fill in. That is
how the lab feeds the curated library rather than replacing it: the four
hand-written sounds stay the library, and the lab is where new ones are found.

---

## Part 4 — Drums, synthesized from scratch

`vitalkit/dsp.py` and `vitalkit/drums.py` synthesize drum one-shots as WAV
files. No samples, no downloads, no licensing question — and this is how the
machines everyone samples actually worked, so for electronic and lofi material
it is the authentic method rather than a substitute.

```bash
vital-drums                              # 3 variants per voice -> Samples/Synth Kit/
vital-drums --variants 6 --lofi 0.8      # more, dirtier
vital-drums --lofi 0                     # clean and bright
```

```bash
vital-drums --install                    # also copy into Live's User Library
```

**Live's browser does not follow symlinks; Vital's does.** This asymmetry is
easy to misdiagnose. A kit symlinked into `~/Music/Ableton/User Library/Samples`
never appears in Live's browser and never enters its index
(`~/Library/Application Support/Ableton/Live Database/Live-files-*.db`), with no
error explaining why — whereas the preset pack symlinked at
`~/Music/Vital/Macgreene` works fine, because Vital does its own scanning. Use
`--install`, which copies real files. Folder nesting itself is fine in both.

Then drag the folder onto a Drum Rack in Live.

### How each voice is actually made

- **Kick** — a sine whose frequency falls exponentially from ~180 Hz to ~50 Hz.
  That pitch envelope *is* the kick. Plus a few milliseconds of highpassed
  noise for the beater, and soft clipping to glue it. The click must stay quiet:
  at 0.15–0.35 relative level it dragged the measured brightness from 200 Hz
  past 500, which reads as clicky rather than thumping.
- **Snare** — two tuned sines (a fundamental around 190 Hz plus a partial near
  1.5×) for the shell, a bandpassed noise burst at 1.9–3.2 kHz for the rattle,
  and a *separate* highpassed layer above 4.5 kHz for the crack. The three
  envelopes differ, which is what stops it sounding like a filtered noise hit.
- **Hats** — six square waves at deliberately inharmonic ratios (263, 400, 421,
  474, 587, 845 Hz), highpassed. Non-integer ratios are the point; integer ones
  sound pitched instead of metallic. Closed and open differ only in decay.
- **Clap** — three noise bursts offset 6–13 ms apart, plus a longer tail. One
  burst sounds like a snare; the stagger is what makes it read as hands.
- **Tom** — like a kick but a gentler sweep (to 72% of start rather than to 25%)
  with a touch of skin noise.
- **Rim** — almost pure transient: a tight 1.7–2.6 kHz band decaying in under
  10 ms, with a short ring under it.
- **Shaker** — noise with a soft *attack*. The sound is in the envelope, not
  the tone.

Every voice ends with an 8 ms taper. A one-shot that stops while the waveform is
still moving clicks on every trigger — cheap to prevent, very audible if you
don't. An uncapped kick decay sat at 14% amplitude when the file ended.

### Calibration against real samples

Spectral centroid, in Hz — "how bright". Measured against the 25 real samples of
each type in Live's Core Library:

| Voice | `--lofi 0` | `--lofi 0.35` (default) | `--lofi 0.8` | Live's median |
|---|---|---|---|---|
| kick | 318 | 357 | 461 | 792 |
| snare | 8997 | 4474 | — | 3734 |
| hat (closed/open) | 13579 | 6227 | 3874 | 9617 |
| clap | 2871 | 2756 | 2514 | 4213 |
| tom | 247 | 322 | 440 | 1611 |

Read that as calibration, not a target. The raw voices are plenty bright — it is
the lofi lowpass that darkens them, which is the point for this palette. For a
modern, bright kit use `--lofi 0`; for tape-worn use 0.6–0.8. Our kicks and toms
sit darker than Live's, which mostly reflects that Live's "kick" folder includes
a lot of clicky electro kicks.

Spectral centroid is the only automated handle on whether a synthesized drum came
out as the thing it is named after — a "kick" whose energy sits at 8 kHz is a bug
no structural check would catch. The tests assert a range per voice across four
seeds, because checking one seed hid a kick that measured 501 Hz at another.

### Pulling real samples instead

`vital-freesound` pulls CC0 one-shots, given a free key from
<https://freesound.org/apiv2/apply>. Two things to know:

- **Licence filtering is verified, not trusted.** Freesound mixes CC0, CC-BY and
  CC-BY-NC. The tool requests CC0 and then re-checks the licence on every
  result, skipping and counting anything else. A filter that silently broke
  would fill a kit with samples you cannot use in a release.
- **A key only grants previews**, which are lossy HQ MP3/OGG. Lossless originals
  need OAuth2 with a user authorisation step. Usually fine for one-shots, but
  worth knowing up front.

More generally: much of the "free" CC audio online is **NC-ND**, and the ND
clause forbids derivatives — which makes it unusable for sampling, whatever the
site says about being free. Downloads land in `Samples/Freesound CC0/` with an
`ATTRIBUTION.json`, and are gitignored because they are third-party content.

---

## Part 5 — The curated sounds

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
