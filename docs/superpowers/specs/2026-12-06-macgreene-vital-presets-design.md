# Macgreene — Vital Preset Library Design

**Date:** 2026-12-06
**Status:** awaiting approval

## Intent and why

Mac wants to describe a sound in words, get a working Vital preset back, load it,
and then *learn how to tune it*. The learning is the point — not just having the
preset. So every sound ships with a plain-language account of which knobs make it
what it is, and tuning it in Vital's GUI feeds back into that account rather than
being lost.

A git repo holds the hand-rolled presets and the knowledge. The 110 MB of
commercial packs already installed stay out of it, but get indexed as inspiration
pointers.

## Goals

- Describe a sound semantically → get a loadable `.vital` preset
- Each preset documented so Mac can tune it knowingly, not by poking
- Presets diffable and deterministic in git (same recipe → byte-identical file)
- Presets visible in Vital's own browser with no extra setup
- Tuning done in Vital's GUI can be folded back into the source of truth

## Non-goals

- Not committing or redistributing the installed commercial packs (Mr Bill,
  Billain, Databroth, Halcyon, Glorkglunk, etc.) — index only, no content
- Not cloning specific copyrighted sounds. "Inspired by" means borrowing
  technique and palette, not reproducing a recognisable patch from a record
- Not building a GUI or a Vital replacement
- Not automated audio verification — see Constraints, it isn't available

## Anti-goals

Things that would make this a failure even if it technically works:

- Presets that load cleanly but sound generic — a validator passing is not a
  sound being good
- A `CLAUDE.md` that is a parameter dump. If it reads like reference material
  rather than teaching, it has failed its purpose
- Recipes and presets drifting apart, so the documentation describes a sound
  that is no longer in the file
- Preset files so large or opaque that `git diff` is useless

## Constraints

These were established by spiking against Vital 1.5.5 and reading
`load_save.cpp`, `synth_base.cpp`, `sample_source.cpp`, and `line_generator.cpp`.
They are hard requirements, not preferences.

**Required structure.** `LoadSave::jsonToState` reads four non-scalar keys from
`settings` unconditionally. Their tolerance differs:

| Key | Behaviour if absent or malformed |
|-----|----------------------------------|
| `sample` | **Throws.** `loadSample`'s `if (sample)` tests the C++ `Sample*`, not the json, then calls `Sample::jsonToState` regardless, which reads `data["length"]` unguarded. Missing → `json::type_error` |
| `lfos` | Harmless if absent (null iterates as an empty range), but include 8 entries for parity |
| `wavetables` | Safe — `loadWavetables` returns early with no wavetable creator |
| `modulations` | Safe — validates source/destination against the engine, silently skips unknown names |

- Scalar parameters may be omitted freely; `loadControls` falls back to
  `Parameters::getDetails(name).default_value`. A 35-parameter preset is valid.
- Unknown scalar keys are never read — a typo'd parameter name is silently
  dropped, not an error. The validator must warn on these.
- `synth_version` must not exceed the app version or `jsonToState` returns false.

**Encodings.**

- `wavetables[n]` Wave Source `wave_data`: 2048 little-endian float32, −1..1,
  base64. ~11 KB per keyframe.
- `sample.samples`: base64 of `length` little-endian int16.
- `lfos[n]`: `len(points) == 2 * num_points`, `len(powers) == num_points`,
  `smooth` is a bool. 8 entries. Verified across 223 real LFO entries.
- `modulations`: 64 slots of `{source, destination}`; slot *i* pairs with the
  scalar `modulation_{i+1}_amount` (plus `_bipolar`, `_bypass`, `_power`,
  `_stereo`).

**Error reporting is misleading.** `SynthBase::loadFromFile` wraps both
`json::parse` and the whole state load in one `try`, so *any* `json::exception`
reports as "Preset file is corrupted." That message does not mean the file is
malformed JSON.

**No automated audio verification.** Vital 1.5.5's `--render` segfaults in
`processCommandLine` on any file path, including factory presets. Seven
invocation forms tried. `--help` and `--version` work; the render path in this
build does not. Ableton offers no CLI and no AppleScript dictionary, so it can't
substitute. Consequence: correctness is checked structurally, and *sound* is
judged by Mac's ears. A `pedalboard`/`dawdreamer` host is the known escape hatch
if automated rendering becomes worth the effort — explicitly out of scope here.

**Available building blocks** (confirmed present in the installed build):
distortion types include Bit Crush and Down Sample; `random_1..4` styles include
Perlin; filter models include Analog, Dirty, Ladder, Digital, Diode, Formant.
`sample_on`/`sample_level`/`sample_loop` mean the Sample oscillator can serve as
a native tape-hiss layer.

## Approaches

**A — Presets as source.** Repo holds the `.vital` JSON directly. Simplest
possible; GUI saves land straight in git. Rejected: a 775-parameter JSON blob
teaches nothing, which is the whole point of the project.

**B — Recipes compile to presets.** Repo holds a short recipe per sound plus a
builder; presets are generated artifacts. Readable and diffable. Rejected
alone: tuning in the GUI then rebuilding silently discards the tweaks.

**C — Recipes compile, presets commit, GUI edits re-import. (chosen)**
B plus the generated presets are committed, and a `reimport` step reads a
GUI-edited `.vital` and reports what changed in recipe terms so it can be folded
back. Costs one more script. Chosen because it is the only option where tuning
in Vital produces durable knowledge rather than a one-off patch.

Mac picked C.

## Design

### Layout

```
~/Music/Vital/Macgreene/          <- repo root, inside Vital's data_directory
  CLAUDE.md                         <- how to achieve sounds (part generated)
  README.md
  build.py                          <- build all recipes, or one by name
  .gitignore                        <- .DS_Store, __pycache__
  vitalkit/
    preset.py                       <- assembly, required-key invariants
    waves.py                        <- harmonics/math -> wave_data
    samples.py                      <- white noise, sine -> sample object
    lofi.py                         <- shared degradation helpers
    validate.py                     <- loader-derived validator (from the spike)
    reimport.py                     <- diff a GUI-edited preset vs its recipe
  recipes/
    tape_haze_pad.py
    wax_sub_bass.py
    odyssey_lead.py
    pawn_shop_keys.py
  Presets/                          <- generated .vital, committed; Vital reads here
  packs-for-inspiration.md          <- index of installed packs, no content
  docs/superpowers/specs/           <- this document
```

Repo root sits at `Macgreene/` because Vital's config declares
`data_directory: ~/Music/Vital` and browses `<Pack>/Presets`. No symlink, so
nothing depends on untested symlink-following behaviour. Vital only looks for
`.vital` inside `Presets/`, so the Python alongside it is ignored.

### Recipe format

Python modules, not YAML or JSON. Wavetables need real computation — harmonic
amplitude lists, math functions — and a declarative data format would need an
expression language bolted on to express them. A recipe is a module exposing:

```python
NAME, STYLE, COMMENT, MACROS      # metadata
WAVETABLES = [...]                # built with vitalkit.waves helpers
PARAMS = {...}                    # only the parameters this sound needs
MODS = [(source, destination, amount), ...]
SAMPLE = ...                      # vitalkit.samples helper
TUNING = """prose: which knobs matter, what they do, what to try"""
```

`TUNING` is the teaching text. `CLAUDE.md`'s per-sound sections are generated
from these blocks, so documentation cannot drift from the recipe that produced
the preset — it lives in the same file.

Randomness (noise samples, drift tables) is seeded, so builds are
byte-deterministic. Confirmed working in the spike.

### Build and verify

- `build.py` renders every recipe into `Presets/`, then runs `validate.py` over
  the output and refuses to write anything that fails.
- **Build will not clobber GUI edits.** This matters: approach C commits
  generated presets *and* expects them to be tuned in Vital, so a naive rebuild
  would destroy tuning before it could be re-imported. `build.py` keeps a
  `.build-manifest.json` of the hash it last wrote for each preset. On build, if
  a preset's current hash doesn't match, it has been edited in the GUI — the
  build skips it and says so, pointing at `reimport.py`. `--force` overrides
  per-preset. Without this, approach C quietly eats the user's work, which is the
  one failure the whole design exists to prevent.
- Preset display name comes from the filename, not the JSON:
  `SynthBase::loadFromFile` calls
  `setPresetName(preset.getFileNameWithoutExtension())`. So the filename is
  derived from the recipe's `NAME` and the two cannot be allowed to disagree.
- `validate.py` encodes the loader's actual requirements (table above) and warns
  on unknown parameter names. Its parameter baseline is the union across all
  installed presets — 772 names — not a single file. Built from the spike, where
  it correctly failed two broken presets and passed 76/76 good ones.
- Sound is judged by ear. The build prints the per-sound tuning notes so there's
  something to read while listening.

### Re-import

`reimport.py <preset.vital>` rebuilds the recipe's preset in memory, diffs it
against the file on disk, and prints the changed scalar parameters and mod slots
with their human-readable labels and both values. Output is meant to be read and
folded into the recipe by hand — it does not rewrite recipes automatically,
because an automatic rewrite would discard the comments that make a recipe
teach.

### CLAUDE.md

Three parts:

1. **Hand-written: the format contract.** The Constraints section above,
   condensed — what's required, what the encodings are, why "corrupted" lies.
   This is what stops the next session repeating the two failed fixes.
2. **Hand-written: a tuning vocabulary.** Which Vital modules produce which
   perceived qualities — how to get warmth, haze, wobble, grit, width — with the
   parameters and sensible ranges for each. This is the part that answers "how do
   I achieve a certain sound."
3. **Generated: per-sound sections** from each recipe's `TUNING` block.

### The four sounds

Heavy degradation throughout, per Mac's choice. Shared lofi vocabulary from
`vitalkit/lofi.py`: a white-noise hiss layer on the Sample oscillator, Perlin
pitch drift via `random_*` → `osc_*_tune`, a high-shelf cut to bandlimit, and
Bit Crush or Down Sample for digital grit.

**1. Tape Haze Pad** — Tame Impala × Flume. Slow-morphing wavetable under a
phaser, drifting out of tune. Two detuned saw/triangle oscillators with wide
unison, hiss layer, long attack and release, Analog lowpass. `lfo_1` →
`osc_1_wave_frame` for the morph, Perlin `random_1` → `osc_1_tune` for tape
wobble, `random_2` → `phaser_center`. Phaser plus chorus plus a large reverb
with its lows pre-cut. Macros: DRIFT, HAZE, WIDTH, AIR.

**2. Wax Sub Bass** — Flume-adjacent. Sine-dominant sub an octave down with a
bandlimited saw on top, Ladder lowpass opened by `env_2`, Bit Crush at partial
mix for grit without losing the fundamental. `lfo_1` → `osc_1_wave_frame` for
growl. Macros: GROWL, GRIT, SUB, DECAY.

**3. Odyssey Lead** — HOME, *Resonance*. Two seven-voice detuned saw stacks,
Analog lowpass with resonance pushed to ~0.55 for the edge that gives the track
its name, four-voice chorus at full spread, dotted-eighth delay, slight
portamento. Perlin drift keeps it from sounding too clean. Macros: WOBBLE,
SHIMMER, DRIVE, SPACE.

**4. Pawn Shop Keys** — lofi Rhodes/bell pluck, pitched down an octave. Harmonic
wavetable with an inharmonic upper partial for the bell component, fast attack
and short decay with `env_2` → cutoff, Dirty lowpass, Down Sample distortion for
aliasing, hiss layer, small room. Macros: AGE, WARMTH, PLUCK, DIRT.

## What's left to the builder

- **Indexed-parameter values.** `distortion_type`, `filter_*_model`,
  `filter_*_style`, `random_*_style` are `kIndexed`. The display names are
  confirmed present but the dump order from the binary is not necessarily array
  order. Confirm each index against an installed preset that uses it before
  relying on it.
- **Parameter units and scaling.** `filter_*_cutoff` is on a MIDI-note-like
  scale; envelope times are power-scaled rather than seconds
  (`env_1_decay_power` exists alongside `env_1_decay`); `volume` clusters around
  4100–5800 in real presets. Derive the mapping from installed presets rather
  than guessing, and record what you find in `CLAUDE.md`.
- **`effect_chain_order`** encoding is unexamined. Default is probably fine;
  check if effect ordering matters for a sound.
- Exact macro → parameter assignments per sound, within the stated intent.
- Whether the hiss layer wants the full 44100-frame white noise (~117 KB of
  base64) or a shorter loop. Start short; lengthen if the loop is audible.

## Calls I made

Flagged so they can be overridden on reading:

- Repo at `~/Music/Vital/Macgreene/` rather than a code directory, to stay
  inside Vital's `data_directory` and avoid depending on symlink behaviour
- Python recipe modules rather than a data format, because wavetables need math
- `CLAUDE.md` per-sound sections generated from recipe `TUNING` blocks, so docs
  can't drift from the presets
- Commercial packs indexed in a separate `packs-for-inspiration.md`, not in
  `CLAUDE.md`, to keep the teaching document focused
- Seeded randomness everywhere, for byte-reproducible builds
- Four sounds, one per role requested, rather than several variations of one
- Build refuses to overwrite GUI-edited presets rather than warning after the
  fact, with `--force` as the escape hatch — losing tuning silently is the worst
  outcome this design can produce, so it fails closed
