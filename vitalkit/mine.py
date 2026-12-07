#!/usr/bin/env python3
"""Mine the installed packs for technique, and write what we learn to JSON.

    python3 mine.py

You own ~110 MB of professional Vital sound design. It is a corpus for learning
*technique* -- which parameters the pros actually move, how far, and in what
combinations, broken down by the kind of sound. None of their content is copied
or redistributed; this reads the numbers and throws the audio away.

Output is `vitalkit/pack_stats.json`:

    {
      "styles":     {"Bass": {"count": 12, "params": {"filter_1_cutoff": {...}}}},
      "techniques": {"spectral morph": 46, ...},
      "global":     {"osc_1_unison_detune": {"p10":..,"p50":..,"p90":..}, ...}
    }

The percentiles are what `generate.py` samples within. Guessing plausible
ranges by hand is how you end up setting `unison_detune` to 0.35 on a 0..10
scale and wondering why the stack sounds thin.
"""

import glob
import json
import os
import statistics
import sys
from pathlib import Path

from vitalkit import project

PACK_GLOB = os.path.expanduser("~/Music/Vital/*/Presets/**/*.vital")
PROJECT = project.find_project()
OUT_PATH = project.pack_stats_path(PROJECT)

# Parameters whose distribution tells us something about how a sound is built.
PARAMS_OF_INTEREST = [
    "osc_1_level", "osc_2_level", "osc_1_unison_voices", "osc_1_unison_detune",
    "osc_2_unison_detune", "osc_1_unison_blend", "osc_1_stereo_spread",
    "osc_1_transpose", "osc_1_spectral_morph_amount", "osc_1_spectral_morph_type",
    "osc_1_spectral_morph_spread", "osc_1_distortion_amount",
    "osc_1_distortion_type", "osc_1_frame_spread", "osc_1_stack_style",
    "filter_1_cutoff", "filter_1_resonance", "filter_1_drive", "filter_1_keytrack",
    "filter_1_model", "filter_1_style", "filter_2_cutoff", "filter_2_resonance",
    "env_1_attack", "env_1_decay", "env_1_sustain", "env_1_release",
    "env_2_attack", "env_2_decay", "env_2_sustain",
    "reverb_dry_wet", "reverb_size", "reverb_decay_time",
    "delay_dry_wet", "delay_feedback", "chorus_dry_wet", "chorus_voices",
    "distortion_drive", "distortion_mix", "distortion_type",
    "phaser_dry_wet", "phaser_mod_depth", "phaser_feedback",
    "eq_high_gain", "eq_low_gain", "sample_level", "volume", "polyphony",
]

# Techniques worth knowing the prevalence of. Each is (label, predicate).
TECHNIQUES = {
    "spectral morph": lambda s: s.get("osc_1_spectral_morph_type", 0) > 0
    or s.get("osc_2_spectral_morph_type", 0) > 0,
    "phase distortion": lambda s: s.get("osc_1_distortion_type", 0) > 0
    or s.get("osc_2_distortion_type", 0) > 0,
    "two filters": lambda s: bool(s.get("filter_2_on")),
    "post filter (fx slot)": lambda s: bool(s.get("filter_fx_on")),
    "formant filter": lambda s: 5.0
    in (s.get("filter_1_model"), s.get("filter_2_model")),
    "comb filter": lambda s: 6.0
    in (s.get("filter_1_model"), s.get("filter_2_model")),
    "sample oscillator": lambda s: bool(s.get("sample_on")),
    "unison stack styles": lambda s: s.get("osc_1_stack_style", 0) > 0,
    "frame spread": lambda s: abs(s.get("osc_1_frame_spread", 0)) > 0.01,
    "three oscillators": lambda s: bool(s.get("osc_3_on")),
    "flanger": lambda s: bool(s.get("flanger_on")),
    "non-perlin random": lambda s: any(
        s.get(f"random_{i}_style", 0) > 0 for i in range(1, 5)
    ),
}


def _percentiles(values: list[float]) -> dict:
    values = sorted(values)
    n = len(values)
    pick = lambda q: values[min(n - 1, int(q * n))]
    return {
        "n": n,
        "min": values[0],
        "p10": pick(0.10),
        "p25": pick(0.25),
        "p50": statistics.median(values),
        "p75": pick(0.75),
        "p90": pick(0.90),
        "max": values[-1],
    }


def load_presets() -> list[tuple[str, dict]]:
    out = []
    for path in glob.glob(PACK_GLOB, recursive=True):
        if "/Macgreene/" in path:
            continue  # our own pack is not a reference
        try:
            data = json.load(open(path))
        except (json.JSONDecodeError, OSError):
            continue
        out.append((data.get("preset_style") or "unlabelled", data["settings"]))
    return out


def mine(presets: list[tuple[str, dict]]) -> dict:
    by_style: dict[str, list[dict]] = {}
    for style, settings in presets:
        by_style.setdefault(style, []).append(settings)

    def param_stats(settings_list):
        stats = {}
        for param in PARAMS_OF_INTEREST:
            vals = [
                float(s[param])
                for s in settings_list
                if isinstance(s.get(param), (int, float))
            ]
            if len(vals) >= 3:
                stats[param] = _percentiles(vals)
        return stats

    return {
        "preset_count": len(presets),
        "global": param_stats([s for _, s in presets]),
        "styles": {
            style: {"count": len(group), "params": param_stats(group)}
            for style, group in sorted(by_style.items())
            if len(group) >= 3
        },
        "techniques": {
            label: sum(1 for _, s in presets if pred(s))
            for label, pred in TECHNIQUES.items()
        },
    }


def main() -> int:
    presets = load_presets()
    if not presets:
        print(f"no presets found under {PACK_GLOB}", file=sys.stderr)
        return 1

    stats = mine(presets)
    OUT_PATH.write_text(json.dumps(stats, indent=1, sort_keys=True))

    print(f"mined {stats['preset_count']} presets -> {OUT_PATH.name}")
    print(f"\n  styles with enough data to model:")
    for style, info in stats["styles"].items():
        print(f"    {style:16s} {info['count']:3d} presets, "
              f"{len(info['params'])} params")
    print(f"\n  technique prevalence:")
    for label, count in sorted(
        stats["techniques"].items(), key=lambda kv: -kv[1]
    ):
        pct = 100 * count / stats["preset_count"]
        print(f"    {label:24s} {count:3d}  ({pct:4.0f}%)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
