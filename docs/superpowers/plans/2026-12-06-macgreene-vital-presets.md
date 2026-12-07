# Macgreene Vital Preset Library Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A git repo at `~/Music/Vital/Macgreene/` that compiles readable Python recipes into four loadable, heavily-degraded lofi psychedelic Vital presets, with a `CLAUDE.md` that teaches how to tune them.

**Architecture:** Recipes are Python modules declaring parameters, wavetables, mod routings and prose tuning notes. `vitalkit` assembles them into `.vital` JSON that satisfies Vital's loader invariants, validates the output, and writes into `Presets/` where Vital already browses. A build manifest prevents rebuilds from clobbering tuning done in Vital's GUI; `reimport.py` reports GUI changes in recipe terms.

**Tech Stack:** Python 3.10.18 (pyenv, already present), stdlib only — `json`, `base64`, `struct`, `math`, `hashlib`, `random`. `pytest` for tests. No third-party audio libraries.

**Spec:** `docs/superpowers/specs/2026-12-06-macgreene-vital-presets-design.md`

## Global Constraints

- Repo root is `~/Music/Vital/Macgreene/`; generated presets go in `Presets/`
- `settings["sample"]` is **required** in every preset — omitting it throws `json::type_error`, reported by Vital as "Preset file is corrupted."
- `settings["lfos"]` must have exactly 8 entries; `len(points) == 2 * num_points`, `len(powers) == num_points`, `smooth` is a bool
- `settings["wavetables"]` must have exactly 3 entries
- `settings["modulations"]` must have exactly 64 slots of `{"source": str, "destination": str}`; slot *i* pairs with scalar `modulation_{i+1}_amount`
- Wave Source `wave_data`: 2048 little-endian float32 in −1..1, base64 → exactly 8192 bytes decoded
- `sample.samples`: base64 of `length` little-endian int16 → exactly `length * 2` bytes decoded
- `synth_version` is `"1.5.5"` and must never exceed the installed app version
- Envelope `attack`/`decay`/`release`: range 0.0–2.37842, **quartic** — seconds = raw⁴, max 32s
- Filter `cutoff`: range 8.0–136.0, linear, in **semitones** (MIDI note numbers), default 60
- `resonance`: 0.0–1.0. `volume`: 0.0–7399.4404, default 5473.0404
- `distortion_type`: 0=Soft Clip, 1=Hard Clip, 2=Linear Fold, 3=Sine Fold, 4=Bit Crush, 5=Down Sample
- `filter_*_model`: 0=Analog, 1=Dirty, 2=Ladder, 3=Digital, 4=Diode, 5=Formant, 6=Comb, 7=Phaser
- `filter_*_style`: 0=12dB, 1=24dB, 2=Notch Blend, 3=Notch Spread, 4=B/P/N
- `random_*_style`: 0=Perlin, 1=Sample & Hold, 2=Sine Interpolate, 3=Lorenz Attractor
- `osc_*_spectral_morph_type`: 0=None, 1=Vocode, 2=Formant Scale, 3=Harmonic Stretch, 4=Inharmonic Stretch, 5=Smear
- All randomness seeded — builds must be byte-reproducible
- No automated audio verification exists; `--render` segfaults in this build

## Review Focus

Input classes the spec implies but no obvious task exercises. Each has its test assigned to the task that owns the code.

1. **A recipe naming a parameter that doesn't exist** — `loadControls` never reads unknown keys, so the setting is silently dropped and the sound is wrong with no error. Build must surface this loudly. → Task 2
2. **A mod routing with an invalid source or destination** — `loadModulations` silently `continue`s past unknown names, so the modulation just doesn't happen. Intent lost without warning. → Task 2
3. **An envelope time outside the representable range** (negative, or > 32s) — must clamp or raise, never emit an out-of-range raw value Vital will clip unpredictably. → Task 1
4. **An all-zero or constant wavetable frame** — peak-normalisation divides by the peak; a silent frame divides by zero and yields NaN, which is not valid JSON and makes the file genuinely corrupt. → Task 1
5. **A recipe `NAME` that disagrees with its output filename** — Vital displays `getFileNameWithoutExtension()`, not the JSON name, so the two drifting apart means the browser lies. → Task 4

---

### Task 1: Repo scaffold, unit conversions, wavetable synthesis

**Files:**
- Create: `~/Music/Vital/Macgreene/.gitignore`, `vitalkit/__init__.py`, `vitalkit/units.py`, `vitalkit/waves.py`
- Test: `tests/test_units.py`, `tests/test_waves.py`

**Interfaces:**
- Consumes: nothing
- Produces:
  - `units.seconds_to_env(seconds: float) -> float` — quartic, raises `ValueError` outside 0..32
  - `units.env_to_seconds(raw: float) -> float`
  - `units.hz_to_semitones(hz: float) -> float` — clamped to 8.0..136.0
  - `units.semitones_to_hz(note: float) -> float`
  - `waves.harmonic_wave(amps: list[float], phases: list[float] | None = None) -> list[float]` — 2048 samples
  - `waves.wave_data(samples: list[float]) -> str` — base64 of 2048 LE float32, peak-normalised; raises `ValueError` on a silent frame
  - `waves.wave_source(name: str, frames: list[list[float]]) -> dict` — a complete `wavetables[n]` entry

- [ ] **Step 1: `git init` and write `.gitignore`**

```
.DS_Store
__pycache__/
*.pyc
.build-manifest.json
```

`.build-manifest.json` is local build state, not source.

- [ ] **Step 2: Write the failing tests**

```python
# tests/test_units.py
def test_one_second_is_unity():        assert seconds_to_env(1.0) == 1.0
def test_max_range_is_32_seconds():    assert round(env_to_seconds(2.37842), 1) == 32.0
def test_roundtrip():                  assert round(env_to_seconds(seconds_to_env(0.45)), 6) == 0.45
def test_negative_seconds_raises():    pytest.raises(ValueError, seconds_to_env, -1.0)
def test_over_32_seconds_raises():     pytest.raises(ValueError, seconds_to_env, 40.0)
def test_middle_c_is_semitone_60():    assert round(hz_to_semitones(261.626)) == 60
def test_cutoff_clamped_to_range():    assert hz_to_semitones(20000.0) == 136.0

# tests/test_waves.py
def test_wave_data_decodes_to_2048_float32():
    raw = base64.b64decode(wave_data(harmonic_wave([1.0])))
    assert len(raw) == 8192
def test_samples_within_unit_range():
    f = struct.unpack("<2048f", base64.b64decode(wave_data(harmonic_wave([1.0]))))
    assert min(f) >= -1.0 and max(f) <= 1.0
def test_single_harmonic_is_a_sine():
    f = harmonic_wave([1.0]); assert abs(f[512] - 1.0) < 0.01   # peak at quarter cycle
def test_silent_frame_raises_rather_than_producing_nan():
    pytest.raises(ValueError, wave_data, [0.0] * 2048)
def test_deterministic():
    assert wave_data(harmonic_wave([1.0, 0.5])) == wave_data(harmonic_wave([1.0, 0.5]))
def test_wave_source_shape():
    wt = wave_source("Test", [harmonic_wave([1.0])])
    assert set(wt) == {"author", "full_normalize", "groups", "name", "remove_all_dc", "version"}
    assert wt["groups"][0]["components"][0]["type"] == "Wave Source"
```

- [ ] **Step 3: Run tests to verify they fail**

Run: `cd ~/Music/Vital/Macgreene && python3 -m pytest tests/ -v`
Expected: FAIL, `ModuleNotFoundError: vitalkit`

- [ ] **Step 4: Implement `units.py` and `waves.py`**

`harmonic_wave` sums `a * sin(2π(n+1)t + p)` over 2048 points, `amps[0]` the fundamental. `wave_data` divides by the absolute peak, then `struct.pack("<2048f", ...)` and base64. The silent-frame guard is the Review Focus item: raise `ValueError` rather than the spike's `or 1.0` fallback, because a silent oscillator frame is always a recipe bug worth surfacing.

- [ ] **Step 5: Run tests to verify they pass**

Run: `python3 -m pytest tests/ -v`
Expected: PASS, 13 tests

- [ ] **Step 6: Commit**

```bash
git add .gitignore vitalkit/ tests/
git commit -m "feat: wavetable synthesis and Vital unit conversions"
```

---

### Task 2: Sample objects, preset assembly, validator

**Files:**
- Create: `vitalkit/samples.py`, `vitalkit/preset.py`, `vitalkit/validate.py`, `vitalkit/param_names.txt`
- Test: `tests/test_samples.py`, `tests/test_preset.py`, `tests/test_validate.py`

**Interfaces:**
- Consumes: Task 1's `waves.wave_source`
- Produces:
  - `samples.white_noise(length: int = 2048, seed: int = 0) -> dict` — a complete `sample` object
  - `samples.sine(length: int = 2048) -> dict`
  - `preset.build(name, style, comment, macros, params, mods, wavetables, sample) -> dict`
    - `mods: list[tuple[str, str, float]]` of (source, destination, amount)
  - `preset.DEFAULT_LFO: dict`
  - `validate.validate(preset: dict) -> tuple[list[str], list[str]]` — (errors, warnings)
  - `validate.KNOWN_PARAMS: set[str]`
  - `validate.MOD_SOURCES: set[str]`, `validate.MOD_DESTINATIONS: set[str]`

- [ ] **Step 1: Generate `vitalkit/param_names.txt`**

Write the union of scalar parameter names across every installed preset
(`~/Music/Vital/*/Presets/**/*.vital`) — 772 names — one per line, sorted. Also
write `vitalkit/mod_names.txt`: the union of non-empty `modulations[].source` and
`[].destination` values, two sections. A single preset is **not** an acceptable
baseline; it yields false positives like `chorus_damping`.

- [ ] **Step 2: Write the failing tests**

```python
# tests/test_samples.py
def test_samples_decode_to_length_times_two_bytes():
    s = white_noise(2048, seed=1); assert len(base64.b64decode(s["samples"])) == 4096
def test_declared_length_matches_payload():
    s = white_noise(4410, seed=1); assert s["length"] == 4410
def test_seeded_noise_is_deterministic():
    assert white_noise(2048, seed=7) == white_noise(2048, seed=7)
def test_different_seeds_differ():
    assert white_noise(2048, seed=1) != white_noise(2048, seed=2)

# tests/test_preset.py
def test_has_all_four_required_subobjects():
    p = minimal_preset()
    assert {"sample", "lfos", "wavetables", "modulations"} <= set(p["settings"])
def test_exactly_eight_lfos():        assert len(minimal_preset()["settings"]["lfos"]) == 8
def test_exactly_three_wavetables():  assert len(minimal_preset()["settings"]["wavetables"]) == 3
def test_exactly_64_mod_slots():      assert len(minimal_preset()["settings"]["modulations"]) == 64
def test_mod_amount_lands_in_paired_scalar():
    p = build(..., mods=[("env_2", "filter_1_cutoff", 0.75)])
    assert p["settings"]["modulations"][0] == {"source": "env_2", "destination": "filter_1_cutoff"}
    assert p["settings"]["modulation_1_amount"] == 0.75
def test_synth_version_is_1_5_5():    assert minimal_preset()["synth_version"] == "1.5.5"
def test_lfo_point_invariants():
    for l in minimal_preset()["settings"]["lfos"]:
        assert len(l["points"]) == 2 * l["num_points"] and len(l["powers"]) == l["num_points"]
        assert isinstance(l["smooth"], bool)
def test_more_than_64_mods_raises():
    pytest.raises(ValueError, build, ..., mods=[("env_2", "filter_1_cutoff", 0.1)] * 65)

# tests/test_validate.py  -- Review Focus items 1 and 2
def test_missing_sample_is_an_error():
    p = minimal_preset(); del p["settings"]["sample"]
    errs, _ = validate(p); assert any("sample" in e for e in errs)
def test_unknown_param_name_is_reported():
    p = minimal_preset(); p["settings"]["filter_1_cuttoff"] = 60.0
    errs, warns = validate(p); assert any("cuttoff" in m for m in errs + warns)
def test_invalid_mod_source_is_an_error():
    p = minimal_preset(); p["settings"]["modulations"][0] = {"source": "env_9", "destination": "filter_1_cutoff"}
    errs, _ = validate(p); assert any("env_9" in e for e in errs)
def test_invalid_mod_destination_is_an_error():
    p = minimal_preset(); p["settings"]["modulations"][0] = {"source": "env_2", "destination": "filter_1_cutof"}
    errs, _ = validate(p); assert any("filter_1_cutof" in e for e in errs)
def test_all_installed_factory_presets_pass():
    for f in glob(expanduser("~/Music/Vital/*/Presets/**/*.vital"), recursive=True):
        if "Macgreene" in f: continue
        errs, _ = validate(json.load(open(f)))
        assert errs == [], f"{f}: {errs}"
```

Review Focus items 1 and 2 land here: an unknown parameter name and an invalid
mod endpoint are both **silent** failures in Vital, so the validator must be the
thing that catches them. Invalid mod endpoints are errors, not warnings — a
dropped modulation means the sound is wrong.

- [ ] **Step 3: Run tests to verify they fail**

Run: `python3 -m pytest tests/ -v`
Expected: FAIL on the new modules

- [ ] **Step 4: Implement `samples.py`, `preset.py`, `validate.py`**

`samples.white_noise` uses `random.Random(seed)` for reproducibility and packs
`<{length}h` int16. `preset.build` assembles the settings dict, pads
`modulations` to 64 empty slots, and writes each mod's amount to its paired
`modulation_{i+1}_amount`. Port `validate.py` from the spike
(`/private/tmp/.../scratchpad/spike/validate.py`), adding the mod-endpoint checks
and reading its baselines from `param_names.txt` / `mod_names.txt`.

- [ ] **Step 5: Run tests to verify they pass**

Run: `python3 -m pytest tests/ -v`
Expected: PASS. The factory-preset test must pass for all 75 installed presets.

- [ ] **Step 6: Commit**

```bash
git add vitalkit/ tests/
git commit -m "feat: sample objects, preset assembly, loader-derived validator"
```

---

### Task 3: Shared lofi degradation vocabulary

**Files:**
- Create: `vitalkit/lofi.py`
- Test: `tests/test_lofi.py`

**Interfaces:**
- Consumes: Task 2's `validate.KNOWN_PARAMS`, `samples.white_noise`
- Produces, each returning `(params: dict, mods: list[tuple[str, str, float]])` so recipes can merge them:
  - `lofi.hiss(level: float = 0.08) -> tuple[dict, list]` — Sample oscillator as tape noise floor
  - `lofi.drift(depth: float = 0.12, rate_hz: float = 0.3, random_slot: int = 1, osc: int = 1) -> tuple[dict, list]` — Perlin `random_*` → `osc_*_tune`
  - `lofi.bandlimit(high_cut_semitones: float = 100.0, high_gain_db: float = -6.0) -> tuple[dict, list]` — EQ high shelf
  - `lofi.grit(kind: str = "bitcrush", drive: float = 0.4, mix: float = 0.35) -> tuple[dict, list]` — `kind` in `{"bitcrush", "downsample", "softclip"}`

- [ ] **Step 1: Write the failing tests**

```python
def test_every_emitted_param_name_is_real():
    for fn in (hiss, drift, bandlimit, grit):
        params, _ = fn()
        assert set(params) <= KNOWN_PARAMS, set(params) - KNOWN_PARAMS
def test_every_emitted_mod_endpoint_is_real():
    for fn in (hiss, drift, bandlimit, grit):
        _, mods = fn()
        for src, dest, _amt in mods:
            assert src in MOD_SOURCES and dest in MOD_DESTINATIONS
def test_hiss_enables_sample_oscillator():
    params, _ = hiss(0.08)
    assert params["sample_on"] == 1.0 and params["sample_level"] == 0.08
    assert params["sample_keytrack"] == 0.0 and params["sample_loop"] == 1.0
def test_drift_uses_perlin_style():
    params, mods = drift(random_slot=1)
    assert params["random_1_style"] == 0.0                      # 0 = Perlin
    assert ("random_1", "osc_1_tune", pytest.approx(0.12)) in mods
def test_bitcrush_selects_type_4():
    params, _ = grit("bitcrush"); assert params["distortion_type"] == 4.0
def test_downsample_selects_type_5():
    params, _ = grit("downsample"); assert params["distortion_type"] == 5.0
def test_unknown_grit_kind_raises():
    pytest.raises(ValueError, grit, "wobblecrunch")
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python3 -m pytest tests/test_lofi.py -v`
Expected: FAIL, no module `vitalkit.lofi`

- [ ] **Step 3: Implement `lofi.py`**

Each helper returns only the parameters it owns, so recipes can merge several
without conflict. `drift` takes `random_slot` and `osc` so a recipe can run two
independent drifts. `bandlimit` uses `eq_on`, `eq_high_mode`, `eq_high_cutoff`,
`eq_high_gain`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `python3 -m pytest tests/test_lofi.py -v`
Expected: PASS, 7 tests

- [ ] **Step 5: Commit**

```bash
git add vitalkit/lofi.py tests/test_lofi.py
git commit -m "feat: shared lofi degradation vocabulary"
```

---

### Task 4: Build pipeline with clobber protection, plus Tape Haze Pad

**Files:**
- Create: `build.py`, `recipes/__init__.py`, `recipes/tape_haze_pad.py`
- Test: `tests/test_build.py`

**Interfaces:**
- Consumes: Tasks 1–3
- Produces:
  - A recipe module contract: `NAME: str`, `STYLE: str`, `COMMENT: str`, `MACROS: list[str]` (exactly 4), `WAVETABLES: list[dict]` (exactly 3), `PARAMS: dict`, `MODS: list[tuple]`, `SAMPLE: dict`, `TUNING: str`
  - `build.build_recipe(module) -> dict`
  - `build.preset_path(module) -> Path` — `Presets/<NAME>.vital`
  - `build.write_preset(module, force: bool = False) -> tuple[str, Path]` — status is one of `"written"`, `"skipped-edited"`, `"unchanged"`; the path is always returned so callers never have to rebuild it
  - `build.main(argv)` — `python3 build.py [recipe_name ...] [--force]`

- [ ] **Step 1: Write the failing tests**

```python
def test_build_produces_a_valid_preset():
    errs, _ = validate(build_recipe(tape_haze_pad)); assert errs == []
def test_filename_matches_recipe_name():        # Review Focus item 5
    _status, path = write_preset(tape_haze_pad)
    assert path.stem == tape_haze_pad.NAME
def test_rebuild_is_byte_identical():
    a = write_preset(tape_haze_pad)[1].read_bytes()
    b = write_preset(tape_haze_pad, force=True)[1].read_bytes()
    assert a == b
def test_second_build_reports_unchanged():
    write_preset(tape_haze_pad)
    assert write_preset(tape_haze_pad)[0] == "unchanged"
def test_gui_edited_preset_is_not_clobbered():
    _s, path = write_preset(tape_haze_pad)
    path.write_text(path.read_text().replace('"filter_1_cutoff": 65.0', '"filter_1_cutoff": 80.0'))
    before = path.read_bytes()
    assert write_preset(tape_haze_pad)[0] == "skipped-edited"
    assert path.read_bytes() == before                # untouched
def test_force_overwrites_gui_edits():
    # ...same setup...
    assert write_preset(tape_haze_pad, force=True)[0] == "written"
def test_missing_manifest_does_not_crash():
    Path(".build-manifest.json").unlink(missing_ok=True)
    assert write_preset(tape_haze_pad)[0] in {"written", "unchanged"}
def test_recipe_declares_four_macros():
    assert len(tape_haze_pad.MACROS) == 4
def test_build_refuses_to_write_an_invalid_preset(monkeypatch):
    monkeypatch.setattr(tape_haze_pad, "PARAMS", {"filter_1_cuttoff": 60.0})
    pytest.raises(SystemExit, write_preset, tape_haze_pad, force=True)
```

The clobber tests are the heart of this task — per the spec, losing GUI tuning
silently is the one failure the design exists to prevent, so the build fails
closed.

- [ ] **Step 2: Run tests to verify they fail**

Run: `python3 -m pytest tests/test_build.py -v`
Expected: FAIL, no `build` module

- [ ] **Step 3: Implement `build.py`**

Manifest maps preset filename → sha256 of the bytes the build last wrote. On
write: if the file exists and its current hash differs from the manifest entry,
return `"skipped-edited"` unless `force`. If the newly built bytes equal the
file's bytes, return `"unchanged"`. Validate before writing and `SystemExit` on
errors; print warnings but proceed. Filename comes from `NAME`, which satisfies
Review Focus item 5 by construction.

- [ ] **Step 4: Write `recipes/tape_haze_pad.py`**

Tame Impala × Flume. Slow wavetable morph under a phaser, drifting out of tune.

- Three wavetable frames via `waves.harmonic_wave`: near-sine (`[1, 0.1, 0.04]`),
  soft saw (`1/n` for n=1..32), hollow/odd-harmonic (`1/n` for odd n only) — so
  `osc_1_wave_frame` sweeps sine → saw → hollow
- `osc_1`: unison 6, `unison_detune` ~0.35, `stereo_spread` 1.0, level 0.65
- `osc_2`: same table, `transpose` +12, level 0.3, `random_phase` 1.0
- `filter_1`: model 0 (Analog), style 0 (12dB), cutoff ~`hz_to_semitones(1200)`,
  resonance 0.25, keytrack 0.3
- `env_1`: attack `seconds_to_env(0.6)`, decay `seconds_to_env(4.0)`,
  sustain 0.8, release `seconds_to_env(2.0)`
- Mods: `lfo_1 → osc_1_wave_frame` 0.45 (slow morph), `lfo_2 → filter_1_cutoff`
  0.2, plus `lofi.drift` and `random_2 → phaser_center` 0.3
- Effects: phaser on (feedback ~0.5, mod depth ~0.6, slow frequency), chorus on
  (3 voices, wide spread), reverb on (large size, long decay,
  `reverb_pre_low_cutoff` raised to thin it), plus `lofi.hiss`,
  `lofi.bandlimit`, `lofi.grit("softclip", mix=0.2)`
- `MACROS = ["DRIFT", "HAZE", "WIDTH", "AIR"]`
- `TUNING`: prose covering which knob does what — that `osc_1_wave_frame` is the
  morph and `lfo_1`'s amount sets how far it travels; that drift depth is the
  tape-wobble control and anything past ~0.2 sounds broken rather than vintage;
  that `filter_1_keytrack` is why high notes stay bright; and what to reach for
  to make it dirtier or cleaner

- [ ] **Step 5: Run tests and build**

Run: `python3 -m pytest tests/test_build.py -v && python3 build.py tape_haze_pad`
Expected: PASS; `Presets/Tape Haze Pad.vital` written and validating clean

- [ ] **Step 6: Commit**

```bash
git add build.py recipes/ tests/test_build.py Presets/
git commit -m "feat: build pipeline with clobber protection, Tape Haze Pad"
```

---

### Task 5: The remaining three sounds

**Files:**
- Create: `recipes/wax_sub_bass.py`, `recipes/odyssey_lead.py`, `recipes/pawn_shop_keys.py`
- Test: `tests/test_recipes.py`

**Interfaces:**
- Consumes: Task 4's recipe contract and `build.build_recipe`
- Produces: three more recipe modules

- [ ] **Step 1: Write the failing tests**

```python
ALL = [tape_haze_pad, wax_sub_bass, odyssey_lead, pawn_shop_keys]

@pytest.mark.parametrize("m", ALL, ids=lambda m: m.NAME)
def test_recipe_validates(m):           assert validate(build_recipe(m))[0] == []
@pytest.mark.parametrize("m", ALL, ids=lambda m: m.NAME)
def test_recipe_contract(m):
    assert len(m.MACROS) == 4 and len(m.WAVETABLES) == 3
    assert m.TUNING.strip() and m.COMMENT.strip()
@pytest.mark.parametrize("m", ALL, ids=lambda m: m.NAME)
def test_recipe_is_deterministic(m):
    assert json.dumps(build_recipe(m)) == json.dumps(build_recipe(m))
def test_names_are_unique():            assert len({m.NAME for m in ALL}) == 4
def test_every_recipe_has_degradation():
    for m in ALL:   # heavy lofi was requested -- assert it is actually present
        p = build_recipe(m)["settings"]
        assert p.get("sample_on") == 1.0 or p.get("distortion_on") == 1.0
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python3 -m pytest tests/test_recipes.py -v`
Expected: FAIL, missing recipe modules

- [ ] **Step 3: Write `recipes/wax_sub_bass.py`**

Flume-adjacent. Sine sub with a bandlimited saw on top, filter opened by envelope.

- Wavetables: sub (`[1.0, 0.12, 0.05]`), saw (`1/n`), growl (odd harmonics with
  an inharmonic partial for movement)
- `osc_1`: transpose −12, unison 1, level 0.8. `osc_2`: saw, level 0.3,
  `transpose` 0
- `filter_1`: model 2 (Ladder), style 1 (24dB), cutoff `hz_to_semitones(180)`,
  resonance 0.5
- `env_1`: attack `seconds_to_env(0.002)`, decay `seconds_to_env(0.8)`,
  sustain 0.55. `env_2` shorter, driving the filter
- Mods: `env_2 → filter_1_cutoff` 0.5, `lfo_1 → osc_1_wave_frame` 0.35 (growl),
  `lofi.drift(depth=0.04)` — bass drifts less, or it sounds out of tune
- `lofi.grit("bitcrush", mix=0.35)`, `lofi.bandlimit`, no hiss (it muddies a sub)
- `MACROS = ["GROWL", "GRIT", "SUB", "DECAY"]`

- [ ] **Step 4: Write `recipes/odyssey_lead.py`**

HOME, *Resonance*. Two seven-voice detuned saw stacks, resonant and wide.

- Wavetables: saw, bright saw (`1/n^0.8`), pulse-ish
- `osc_1` and `osc_2`: `unison_voices` 7, `unison_detune` ~0.4, `stereo_spread`
  1.0; `osc_2` `tune` +0.02 and `transpose` 0 for beating
- `filter_1`: model 0 (Analog), style 0, cutoff `hz_to_semitones(2600)`,
  resonance **0.55** — the edge the track is named for
- `env_1`: attack `seconds_to_env(0.02)`, sustain 0.9, release
  `seconds_to_env(0.5)`; slight `portamento_time`
- Effects: chorus (4 voices, `dry_wet` 0.5, max spread), delay on (`delay_style`
  2 = Ping Pong, synced, feedback 0.35, `dry_wet` 0.25), modest reverb
- `lofi.drift(depth=0.08)`, `lofi.bandlimit(high_gain_db=-4.0)`,
  `lofi.grit("softclip", mix=0.25)`, `lofi.hiss(0.05)`
- `MACROS = ["WOBBLE", "SHIMMER", "DRIVE", "SPACE"]`

- [ ] **Step 5: Write `recipes/pawn_shop_keys.py`**

Lofi Rhodes/bell pluck, pitched down an octave.

- Wavetables: Rhodes-ish (fundamental + 3rd + 5th, `[1, 0, 0.4, 0, 0.18, 0, 0.08]`),
  bell (inharmonic — add a partial at a non-integer-ish ratio by weighting a high
  harmonic such as the 11th), soft sine
- `osc_1`: `transpose` −12, level 0.7. `osc_2`: bell table, level 0.25,
  `transpose` +12
- `filter_1`: model 1 (Dirty), style 0, cutoff `hz_to_semitones(1500)`,
  resonance 0.2
- `env_1`: attack `seconds_to_env(0.001)`, decay `seconds_to_env(0.5)`,
  sustain 0.15, release `seconds_to_env(0.4)`; `env_2` → cutoff for the pluck
- `lofi.grit("downsample", mix=0.25)` for aliasing, `lofi.hiss(0.10)`,
  `lofi.bandlimit(high_gain_db=-8.0)`, `lofi.drift(depth=0.10)`, small reverb,
  subtle phaser
- `MACROS = ["AGE", "WARMTH", "PLUCK", "DIRT"]`

- [ ] **Step 6: Run tests and build everything**

Run: `python3 -m pytest tests/ -v && python3 build.py`
Expected: PASS; four `.vital` files in `Presets/`, all validating clean

- [ ] **Step 7: Commit**

```bash
git add recipes/ tests/test_recipes.py Presets/
git commit -m "feat: Wax Sub Bass, Odyssey Lead, Pawn Shop Keys"
```

---

### Task 6: Re-import, documentation, cleanup

**Files:**
- Create: `reimport.py`, `CLAUDE.md`, `README.md`, `packs-for-inspiration.md`
- Modify: `build.py` (add `--docs` to regenerate CLAUDE.md's generated section)
- Delete: `Presets/SPIKE Test Pluck.vital`
- Test: `tests/test_reimport.py`, `tests/test_docs.py`

**Interfaces:**
- Consumes: Tasks 1–5
- Produces:
  - `reimport.diff_preset(module, path) -> list[tuple[str, float, float]]` — (param, recipe value, on-disk value)
  - `reimport.report(module, path) -> str` — human-readable, with display names
  - `build.generate_docs() -> str`

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_reimport.py
def test_detects_a_single_changed_param():
    _s, path = write_preset(tape_haze_pad, force=True)
    d = json.load(open(path)); d["settings"]["filter_1_cutoff"] = 99.0
    json.dump(d, open(path, "w"))
    assert diff_preset(tape_haze_pad, path) == [("filter_1_cutoff", pytest.approx(65.0), 99.0)]
def test_unmodified_preset_reports_no_changes():
    _s, path = write_preset(tape_haze_pad, force=True)
    assert diff_preset(tape_haze_pad, path) == []
def test_report_includes_human_label():
    # ...change filter_1_cutoff...
    assert "Cutoff" in report(tape_haze_pad, path)
def test_detects_changed_mod_amount():
    # ...change modulation_1_amount...
    assert any(p == "modulation_1_amount" for p, _, _ in diff_preset(tape_haze_pad, path))

# tests/test_docs.py
def test_every_recipe_appears_in_claude_md():
    text = Path("CLAUDE.md").read_text()
    for m in ALL: assert m.NAME in text and m.TUNING.strip()[:40] in text
def test_claude_md_documents_the_sample_requirement():
    text = Path("CLAUDE.md").read_text()
    assert "sample" in text and "corrupted" in text
def test_packs_index_lists_installed_packs_without_content():
    text = Path("packs-for-inspiration.md").read_text()
    assert "Mr Bill" in text and ".vital" not in text
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python3 -m pytest tests/test_reimport.py tests/test_docs.py -v`
Expected: FAIL

- [ ] **Step 3: Implement `reimport.py`**

Rebuild the recipe in memory, compare every scalar in `settings` against the
file, and report differences with the display name from `synth_parameters`
(e.g. `filter_1_cutoff` → "Cutoff"). Do not rewrite recipes — print for the
human to fold in, per the spec.

- [ ] **Step 4: Write `CLAUDE.md`**

Three parts, per the spec:

1. **The format contract** — the Global Constraints above, condensed, with the
   explanation that "Preset file is corrupted" means any `json::exception` and
   not malformed JSON, and that `sample` is the key that actually throws. This
   section is what stops a future session repeating the two failed fixes.
2. **The tuning vocabulary** — perceived quality → parameters and ranges:
   warmth (soft clip drive, high-shelf cut), haze (phaser depth and rate, chorus
   spread), wobble (Perlin `random_*` depth into `osc_*_tune`, with the note that
   past ~0.2 it sounds broken), grit (Bit Crush vs Down Sample and when each
   suits), width (unison voices and detune, stereo spread), movement
   (`osc_*_wave_frame` under an LFO), bite (resonance near 0.5–0.6). Include the
   quartic envelope and semitone cutoff conversions, since those are the two
   units most likely to be guessed wrong.
3. **Per-sound sections** generated from each recipe's `TUNING`, between
   `<!-- generated:start -->` and `<!-- generated:end -->` markers so `--docs`
   can rewrite only that region.

- [ ] **Step 5: Write `README.md` and `packs-for-inspiration.md`**

README: what the repo is, how to build, how to re-import, and the warning that
`build.py` skips GUI-edited presets unless forced. `packs-for-inspiration.md`:
the installed packs with preset counts and a one-line character note each, as
pointers only — no preset content, no `.vital` files, nothing copied.

- [ ] **Step 6: Delete the spike preset and run everything**

```bash
rm "Presets/SPIKE Test Pluck.vital"
python3 -m pytest tests/ -v
python3 build.py --docs
python3 -c "import vitalkit.validate as v, json, glob; [print(f, v.validate(json.load(open(f)))[0]) for f in glob.glob('Presets/*.vital')]"
```
Expected: all tests pass; four presets, no errors; no spike preset remaining

- [ ] **Step 7: Commit**

```bash
git add -A
git commit -m "feat: re-import, CLAUDE.md tuning guide, packs index"
```

---

## Verification

After Task 6, confirm by hand — there is no automated audio check:

1. `python3 -m pytest tests/ -v` — all green
2. `python3 build.py` — reports `unchanged` for all four
3. In Vital, refresh the browser, open the **Macgreene** pack, load each of the
   four presets and confirm each opens without error and sounds like its
   description
4. Tune one in the GUI, save, then `python3 reimport.py "Presets/<name>.vital"`
   and confirm it reports the parameters that changed
5. `python3 build.py` — confirm it reports `skipped-edited` for that preset and
   leaves it alone
