"""Validates a preset against what Vital's loader actually requires.

Derived from reading `load_save.cpp`, `synth_base.cpp`, `sample_source.cpp` and
`line_generator.cpp`. `LoadSave::jsonToState` pulls four non-scalar keys out of
`settings` without checking they exist, but the helpers differ in how much they
tolerate:

  loadControls    tolerant -- missing scalars fall back to their defaults, and
                  unknown json keys are never read at all
  loadWavetables  safe     -- returns early if there is no wavetable creator
  loadModulations safe     -- validates endpoint names and skips unknown ones
  loadLfos        safe in practice -- iterates with no guard, but a null json
                  yields an empty range, so a missing "lfos" key is harmless
  loadSample      NOT SAFE -- `if (sample)` tests the C++ Sample* pointer, not
                  the json, then calls Sample::jsonToState anyway, which reads
                  data["length"] unguarded. Missing "sample" throws.

Two of those tolerances are the dangerous ones, because they fail *silently*:

  * A misspelled scalar parameter is never read, so the setting is dropped and
    the sound is quietly wrong.
  * A modulation whose source or destination doesn't resolve is skipped by
    `continue`, so the movement just doesn't happen.

Neither produces an error in Vital. Both are errors here.
"""

import base64
import json
from pathlib import Path

from vitalkit import project
from vitalkit.preset import LFO_COUNT, MACRO_COUNT, MOD_SLOTS, WAVETABLE_COUNT
from vitalkit.waves import FRAME_SIZE

KNOWN_PARAMS: set[str] = {
    line.strip()
    for line in project.bundled("param_names.txt").read_text().splitlines()
    if line.strip()
}


def _load_mod_names() -> tuple[set[str], set[str]]:
    sources: set[str] = set()
    destinations: set[str] = set()
    bucket = None
    for line in project.bundled("mod_names.txt").read_text().splitlines():
        line = line.strip()
        if not line:
            continue
        if line == "[sources]":
            bucket = sources
        elif line == "[destinations]":
            bucket = destinations
        elif bucket is not None:
            bucket.add(line)
    return sources, destinations


MOD_SOURCES, _OBSERVED_DESTINATIONS = _load_mod_names()

# Modulation destinations are parameters, so the full parameter set is the right
# authority. The 221 destinations actually used by the installed packs are a
# subset of what the engine accepts, and treating that subset as exhaustive
# would reject legitimate routings -- the same false-positive trap that flagged
# `chorus_damping` when the parameter baseline came from a single preset.
MOD_DESTINATIONS: set[str] = _OBSERVED_DESTINATIONS | KNOWN_PARAMS

_LFO_KEYS = {"name", "num_points", "points", "powers", "smooth"}
_SAMPLE_KEYS = {"length", "sample_rate", "samples"}


def validate(preset: dict) -> tuple[list[str], list[str]]:
    """Return (errors, warnings). Errors mean Vital will not load it correctly."""
    errs: list[str] = []
    warns: list[str] = []

    settings = preset.get("settings")
    if settings is None:
        return ["settings: missing entirely"], warns

    if preset.get("synth_version") != "1.5.5":
        warns.append(
            f"synth_version is {preset.get('synth_version')!r}; a version newer "
            "than the installed app makes jsonToState return false"
        )

    _check_sample(settings, errs)
    _check_lfos(settings, errs)
    _check_wavetables(settings, errs)
    _check_modulations(settings, errs)
    _check_param_names(settings, errs)

    macros = [preset.get(f"macro{i}") for i in range(1, MACRO_COUNT + 1)]
    if any(m is None for m in macros):
        warns.append("macro1..macro4 should all be named")

    return errs, warns


def _check_sample(settings: dict, errs: list[str]) -> None:
    if "sample" not in settings:
        errs.append(
            'sample: MISSING - Sample::jsonToState reads ["length"] unguarded, '
            'so a null throws and Vital reports "Preset file is corrupted."'
        )
        return

    sample = settings["sample"]
    missing = _SAMPLE_KEYS - set(sample)
    if missing:
        errs.append(f"sample: missing required {sorted(missing)}")
        return

    raw = base64.b64decode(sample["samples"])
    expected = sample["length"] * 2  # int16 per frame
    if len(raw) != expected:
        errs.append(
            f"sample: samples decodes to {len(raw)}B but length={sample['length']} "
            f"implies {expected}B"
        )


def _check_lfos(settings: dict, errs: list[str]) -> None:
    if "lfos" not in settings:
        errs.append(f"lfos: MISSING - expected {LFO_COUNT} entries")
        return

    lfos = settings["lfos"]
    if len(lfos) != LFO_COUNT:
        errs.append(f"lfos: {len(lfos)} entries, loader expects {LFO_COUNT}")

    for i, lfo in enumerate(lfos):
        missing = _LFO_KEYS - set(lfo)
        if missing:
            errs.append(f"lfos[{i}]: missing {sorted(missing)}")
            continue
        n = lfo["num_points"]
        if len(lfo["points"]) != 2 * n:
            errs.append(
                f"lfos[{i}]: len(points)={len(lfo['points'])}, expected 2*{n}"
            )
        if len(lfo["powers"]) != n:
            errs.append(
                f"lfos[{i}]: len(powers)={len(lfo['powers'])}, expected {n}"
            )
        if not isinstance(lfo["smooth"], bool):
            errs.append(f"lfos[{i}]: smooth must be a bool")


def _check_wavetables(settings: dict, errs: list[str]) -> None:
    if "wavetables" not in settings:
        errs.append("wavetables: MISSING")
        return

    wavetables = settings["wavetables"]
    if len(wavetables) != WAVETABLE_COUNT:
        errs.append(
            f"wavetables: {len(wavetables)} entries, expected {WAVETABLE_COUNT}"
        )

    for i, wt in enumerate(wavetables):
        for group in wt.get("groups", []):
            for component in group.get("components", []):
                for kf in component.get("keyframes", []):
                    if "wave_data" not in kf:
                        continue
                    raw = base64.b64decode(kf["wave_data"])
                    if len(raw) != FRAME_SIZE * 4:
                        errs.append(
                            f"wavetables[{i}]: wave_data is {len(raw)}B, expected "
                            f"{FRAME_SIZE * 4} ({FRAME_SIZE} float32)"
                        )


def _check_modulations(settings: dict, errs: list[str]) -> None:
    if "modulations" not in settings:
        errs.append("modulations: MISSING")
        return

    mods = settings["modulations"]
    if len(mods) != MOD_SLOTS:
        errs.append(f"modulations: {len(mods)} slots, expected {MOD_SLOTS}")

    for i, mod in enumerate(mods):
        source = mod.get("source", "")
        destination = mod.get("destination", "")
        if not source and not destination:
            continue
        if source not in MOD_SOURCES:
            errs.append(
                f"modulations[{i}]: source {source!r} is not a known modulation "
                "source - loadModulations would silently skip this routing"
            )
        if destination not in MOD_DESTINATIONS:
            errs.append(
                f"modulations[{i}]: destination {destination!r} is not a known "
                "parameter - loadModulations would silently skip this routing"
            )


def _check_param_names(settings: dict, errs: list[str]) -> None:
    for key, value in settings.items():
        if isinstance(value, (list, dict)):
            continue
        if key not in KNOWN_PARAMS:
            errs.append(
                f"param {key!r}: not a known Vital parameter - loadControls "
                "never reads it, so this setting would be silently dropped"
            )


def validate_file(path: str | Path) -> tuple[list[str], list[str]]:
    """Convenience wrapper for validating a `.vital` file on disk."""
    with open(path) as fh:
        return validate(json.load(fh))
