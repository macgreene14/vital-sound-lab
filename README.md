# vital-sound-lab

Author [Vital](https://vital.audio) synth presets from readable Python recipes,
so the knowledge of *how* a sound is made survives alongside the sound itself.

A `.vital` file is JSON and a wavetable is 2048 floats, so this needs no
dependencies — just Python 3.10+. Wavetables are **synthesized from harmonic
series**, not sampled, which is why presets here are 57–90 KB where
sample-based commercial packs average 1.2 MB.

Describe a sound, get a preset, learn to tune it. **[CLAUDE.md](CLAUDE.md)** is
the working knowledge: Vital's file-format contract (including the parts that
are not guessable from outside) and a tuning vocabulary mapping qualities like
warmth, wobble and grit onto actual parameters.

## Install

```bash
pip install -e .
```

Four commands, each resolving the project directory from `--project`,
`$VITAL_PROJECT`, or the nearest ancestor containing `recipes/`:

```bash
vital-build                        # compile recipes -> Presets/
vital-generate                     # explore: 100 distinct presets -> Presets/Lab/
vital-drums                        # synthesize a drum kit -> Samples/
vital-mine                         # learn technique from installed packs
vital-reimport "Presets/X.vital"   # report what you changed in Vital
vital-freesound                    # pull CC0 one-shots (needs a free API key)
```

Or run them as modules without installing: `python3 -m vitalkit.build`.

## Using it as a library

```python
from vitalkit import genres, lofi, spectral
from vitalkit.preset import build
from vitalkit.units import hz_to_semitones, seconds_to_env
from vitalkit.waves import harmonic_wave, wave_source

params, mods = {}, []
for p, m in (genres.reese(), lofi.drift(depth=0.08),
             spectral.spectral_morph("harmonic_stretch", amount=0.6)):
    params.update(p)
    mods += m

params["filter_1_cutoff"] = hz_to_semitones(400.0)
params["env_1_decay"] = seconds_to_env(0.8)      # quartic, not seconds

preset = build(
    name="My Sound", style="Bass", comment="", macros=["A", "B", "C", "D"],
    params=params, mods=mods,
    wavetables=[wave_source("Saw", [harmonic_wave([1 / n for n in range(1, 33)])])] * 3,
    sample=__import__("vitalkit.samples", fromlist=["sine"]).sine(),
)
```

`vitalkit.validate.validate(preset)` returns `(errors, warnings)` and catches
the two things Vital fails at **silently**: a misspelled parameter name (never
read, so the setting vanishes) and an unresolvable modulation endpoint (skipped,
so the movement never happens).

## Layout

```
build.py       compile recipes -> Presets/
generate.py    explore: 100s of distinct presets -> Presets/Lab/ (gitignored)
mine.py        learn technique from the installed packs -> pack_stats.json
reimport.py    report what you changed in Vital, in recipe terms
docs_gen.py    regenerate CLAUDE.md's per-sound section from recipe TUNING notes
recipes/       one module per curated sound
vitalkit/      waves, samples, assembly, validation + three vocabularies:
                 lofi.py      treatment  (hiss, drift, bandlimit, grit)
                 genres.py    architecture (reese, acid, supersaw, ...)
                 spectral.py  capability (spectral morph, phase distortion, ...)
               plus audio synthesis:
                 dsp.py       oscillators, biquads, envelopes, WAV I/O
                 drums.py     drum one-shots from scratch
                 freesound.py CC0 sample pulling, licence-verified
Presets/       curated .vital files (committed)
Presets/Lab/   100 generated presets (committed)
Samples/       synthesized drum kits (committed)
```

## Making Vital see the presets

Vital browses `~/Music/Vital/<Pack>/Presets`, so symlink the project in:

```bash
ln -s "$PWD" ~/Music/Vital/Macgreene        # macOS
```

Only one folder level below `Presets/` is known to be scanned, which is why the
generated palette is flat with the archetype in each filename.

## Usage

```bash
python3 build.py                  # build everything
python3 build.py odyssey_lead     # build one recipe
python3 build.py --docs           # regenerate CLAUDE.md's generated section
python3 -m pytest tests/ -q       # run the suite (139 tests)
```

### Tuning a sound

Presets are committed *and* meant to be tuned in Vital. So that a rebuild can
never silently eat your work, `vital-build` records a hash of every preset it
writes and **skips any file that changed underneath it**:

```
  skipped-edited   Tape Haze Pad.vital
      edited in Vital since the last build. Run
      `vital-reimport "Presets/Tape Haze Pad.vital"` to see what changed,
      or --force to overwrite.
```

The workflow:

1. Tune in Vital, save over the preset
2. `vital-reimport "Presets/<name>.vital"` — prints every parameter that
   moved, with the names Vital shows you
3. Fold the changes you meant into the recipe, with a note on *why*
4. `vital-build --force` to bring the file back in line with the recipe

Step 3 is deliberately manual. A recipe is mostly comments explaining why each
value is what it is, and a machine rewrite would strip exactly the part that
makes it worth keeping.

## Exploring

```bash
vital-mine                                 # what do the installed packs actually do?
vital-generate                             # 100 distinct presets into Presets/Lab/
vital-generate --promote "Pad/Amber Basin" # keeper -> a real recipe
```

`generate.py` combines archetype (envelope and role) × genre (architecture) ×
wavetable family × seeded variation, and gates on **measured** distance in
parameter space so nothing is a near-duplicate. Every one is validated before
being written.

They are sketches, not finished patches — none has been heard, since Vital's
headless renderer is broken. Dig through them, and `--promote` the ones worth
keeping into `recipes/`, where they get documented and protected.

## Drums

```bash
vital-drums                           # 3 variants per voice -> Samples/Synth Kit/
vital-drums --variants 6 --lofi 0.8   # more, dirtier
vital-drums --lofi 0                  # clean and bright
vital-drums --install                 # copy into Live's User Library
```

Use `--install` to get them into Live's browser. **Live does not follow
symlinks** (Vital does), so a symlinked kit silently never appears.

Eight voices — kick, snare, closed and open hat, clap, tom, rim, shaker —
synthesized from oscillators, noise and biquad filters. No samples, no
licensing question. This is how the machines everyone samples actually worked:
an 808 kick is a sine with a downward pitch envelope, its hat is six square
waves at inharmonic ratios. Drag the folder onto a Drum Rack.

Tests assert each voice lands in the right frequency range across several
seeds, calibrated against the real samples in Live's library — see CLAUDE.md
Part 4 for the numbers and for how each voice is built.

For recorded samples instead, `vital-freesound` pulls CC0 one-shots given a free
API key. It re-verifies the licence on every result rather than trusting the
search filter, and tells you that a key only grants lossy previews.

## The four curated sounds

| Sound | Reference | Character |
|-------|-----------|-----------|
| **Tape Haze Pad** | Tame Impala × Flume | Morphing wavetable under a phaser, drifting out of tune |
| **Wax Sub Bass** | Flume-adjacent | Sine sub, bitcrushed saw, envelope-swept Ladder filter |
| **Odyssey Lead** | HOME, *Resonance* | Fourteen detuned saw voices, resonant, dotted-eighth delay |
| **Pawn Shop Keys** | lofi Rhodes/bell | Inharmonic tine, Down Sample aliasing, octave down |

All four share one degradation vocabulary (`vitalkit/lofi.py`): tape hiss on the
Sample oscillator, Perlin pitch drift, a high-shelf cut, and Bit Crush or Down
Sample grit.

## A caveat worth knowing

There is no automated audio test. Vital 1.5.5's `--render` segfaults in argument
parsing on any file path — including its own factory presets — and Ableton
exposes no CLI. The test suite verifies *structure*: that presets satisfy
Vital's loader, that parameter and modulation names resolve, that builds are
byte-reproducible. Whether a sound is any good is still a question for your
ears. See CLAUDE.md for the details and the escape hatch if that ever needs to
change.

## License

GPLv3 — see [LICENSE](LICENSE). The project includes small reference tables of
Vital's parameter names, defaults and display labels, extracted from Vital's own
GPLv3 source; [NOTICE](NOTICE) records their provenance. Vital itself is not
redistributed here.
