#!/usr/bin/env python3
"""Report what you changed in Vital, in recipe terms.

    python3 reimport.py "Presets/Tape Haze Pad.vital"

Tune a preset in Vital's GUI, save it, then run this. It rebuilds the recipe in
memory, compares every scalar parameter against the file, and prints what moved
with the names Vital shows you.

It deliberately does **not** rewrite recipes. A recipe is mostly comments
explaining why each value is what it is, and a machine rewrite would strip
exactly the part that makes it teach. Read the output, decide which changes you
meant, and fold those in by hand.
"""

import json
import sys
from pathlib import Path

from build import build_recipe, discover_recipes

_LABELS = json.loads((Path(__file__).parent / "vitalkit" / "param_labels.json").read_text())

TOLERANCE = 1e-9


def label_for(param: str) -> str:
    """Human label for a parameter, e.g. filter_1_cutoff -> "Cutoff".

    Most parameters are declared from a shared template in
    `synth_parameters.cpp` -- the filter block defines "cutoff" once and the
    engine prefixes it per instance -- so resolving falls back to stripping
    leading segments until something matches.
    """
    if param in _LABELS:
        return _LABELS[param]
    parts = param.split("_")
    for i in range(1, len(parts)):
        candidate = "_".join(parts[i:])
        if candidate in _LABELS:
            return _LABELS[candidate]
    return param


def diff_preset(module, path: str | Path) -> list[tuple[str, float, float]]:
    """(param, recipe value, on-disk value) for every scalar that differs."""
    recipe = build_recipe(module)["settings"]
    with open(path) as fh:
        on_disk = json.load(fh)["settings"]

    changes = []
    for key in sorted(set(recipe) | set(on_disk)):
        a, b = recipe.get(key), on_disk.get(key)
        if isinstance(a, (list, dict)) or isinstance(b, (list, dict)):
            continue
        if a is None or b is None:
            changes.append((key, a, b))
        elif abs(float(a) - float(b)) > TOLERANCE:
            changes.append((key, float(a), float(b)))
    return changes


def report(module, path: str | Path) -> str:
    changes = diff_preset(module, path)
    if not changes:
        return f"{module.NAME}: no changes since the last build."

    width = max(len(label_for(p)) for p, _, _ in changes)
    lines = [
        f"{module.NAME}: {len(changes)} parameter(s) changed in Vital",
        "",
        f"  {'PARAMETER'.ljust(width)}  {'RECIPE':>12}  {'IN VITAL':>12}   (key)",
    ]
    for param, recipe_value, disk_value in changes:
        rv = "absent" if recipe_value is None else f"{recipe_value:.4f}"
        dv = "absent" if disk_value is None else f"{disk_value:.4f}"
        lines.append(
            f"  {label_for(param).ljust(width)}  {rv:>12}  {dv:>12}   {param}"
        )
    lines += [
        "",
        "Fold the ones you meant into the recipe, then rebuild. Nothing is",
        "rewritten automatically -- the comments in a recipe are the point.",
    ]
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__)
        return 1

    target = Path(argv[0])
    if not target.exists():
        print(f"no such preset: {target}", file=sys.stderr)
        return 1

    for module in discover_recipes():
        if module.NAME == target.stem:
            print(report(module, target))
            return 0

    print(f"no recipe produces {target.stem!r}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
