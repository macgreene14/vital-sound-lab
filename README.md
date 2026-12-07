# Macgreene — Vital presets

Hand-authored Vital presets compiled from readable Python recipes, so the
knowledge of *how* a sound is made survives alongside the sound itself.

Describe a sound, get a preset, learn to tune it. **[CLAUDE.md](CLAUDE.md)** is
the working knowledge — Vital's file-format contract and a tuning vocabulary
mapping qualities like warmth, wobble and grit onto actual parameters.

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
Presets/       curated .vital files (committed)
Presets/Lab/   generated palette (gitignored; see lab-seeds.json)
```

Vital browses `Presets/` as the **Macgreene** pack through a symlink:

```bash
ln -s ~/Documents/vital-presets ~/Music/Vital/Macgreene
```

## Usage

```bash
python3 build.py                  # build everything
python3 build.py odyssey_lead     # build one recipe
python3 build.py --docs           # regenerate CLAUDE.md's generated section
python3 -m pytest tests/ -q       # run the suite
```

### Tuning a sound

Presets are committed *and* meant to be tuned in Vital. So that a rebuild can
never silently eat your work, `build.py` records a hash of every preset it
writes and **skips any file that changed underneath it**:

```
  skipped-edited   Tape Haze Pad.vital
      edited in Vital since the last build. Run
      `python3 reimport.py "Presets/Tape Haze Pad.vital"` to see what changed,
      or --force to overwrite.
```

The workflow:

1. Tune in Vital, save over the preset
2. `python3 reimport.py "Presets/<name>.vital"` — prints every parameter that
   moved, with the names Vital shows you
3. Fold the changes you meant into the recipe, with a note on *why*
4. `python3 build.py --force` to bring the file back in line with the recipe

Step 3 is deliberately manual. A recipe is mostly comments explaining why each
value is what it is, and a machine rewrite would strip exactly the part that
makes it worth keeping.

## Exploring

```bash
python3 mine.py                           # what do the installed packs actually do?
python3 generate.py                        # 100 distinct presets into Presets/Lab/
python3 generate.py --promote "Pad/Amber Basin"   # keeper -> a real recipe
```

`generate.py` combines archetype (envelope and role) × genre (architecture) ×
wavetable family × seeded variation, and gates on **measured** distance in
parameter space so nothing is a near-duplicate. Every one is validated before
being written.

They are sketches, not finished patches — none has been heard, since Vital's
headless renderer is broken. Dig through them, and `--promote` the ones worth
keeping into `recipes/`, where they get documented and protected.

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
