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

from vitalkit import project
from vitalkit.build import build_recipe, discover_recipes

_LABELS = json.loads(project.bundled("param_labels.json").read_text())
_DEFAULTS = json.loads(project.bundled("param_defaults.json").read_text())

TOLERANCE = 1e-9


def _resolve(param: str, table: dict):
    """Look a parameter up, falling back to stripping leading name segments.

    Most parameters come from a shared template in `synth_parameters.cpp` -- the
    filter block declares "cutoff" once and the engine prefixes it per instance
    -- so `filter_1_cutoff` resolves via `cutoff`.
    """
    if param in table:
        return table[param]
    parts = param.split("_")
    for i in range(1, len(parts)):
        candidate = "_".join(parts[i:])
        if candidate in table:
            return table[candidate]
    return None


def default_for(param: str) -> float | None:
    """Vital's default for a parameter, or None if it isn't known."""
    return _resolve(param, _DEFAULTS)


def label_for(param: str) -> str:
    """Human label for a parameter, e.g. filter_1_cutoff -> "Cutoff"."""
    return _resolve(param, _LABELS) or param


def diff_preset(module, path: str | Path) -> list[tuple[str, float, float]]:
    """(param, baseline value, on-disk value) for every scalar that moved.

    Vital writes *all* 772 parameters when it saves, while a recipe sets around
    a hundred. So the baseline differs by parameter:

      * the recipe sets it  -> compare against the recipe's value
      * the recipe doesn't  -> compare against Vital's own default, since that
                               is what the preset was loading with

    Without the second rule every GUI save would report hundreds of untouched
    default-valued parameters and bury the handful you actually changed.
    Parameters whose default isn't known are skipped; `unchecked_count` reports
    how many, so the omission is visible rather than silent.
    """
    recipe = build_recipe(module)["settings"]
    with open(path) as fh:
        on_disk = json.load(fh)["settings"]

    changes = []
    for key in sorted(set(recipe) | set(on_disk)):
        mine, theirs = recipe.get(key), on_disk.get(key)
        if isinstance(mine, (list, dict)) or isinstance(theirs, (list, dict)):
            continue

        if mine is None:
            baseline = default_for(key)
            if baseline is None:
                continue  # no known default; counted by unchecked_count
        else:
            baseline = mine

        if theirs is None:
            changes.append((key, float(baseline), None))
        elif abs(float(baseline) - float(theirs)) > TOLERANCE:
            changes.append((key, float(baseline), float(theirs)))
    return changes


def unchecked_count(module, path: str | Path) -> int:
    """Parameters on disk that the recipe omits and whose default is unknown."""
    recipe = build_recipe(module)["settings"]
    with open(path) as fh:
        on_disk = json.load(fh)["settings"]
    return sum(
        1
        for key, value in on_disk.items()
        if key not in recipe
        and not isinstance(value, (list, dict))
        and default_for(key) is None
    )


def report(module, path: str | Path) -> str:
    changes = diff_preset(module, path)
    if not changes:
        return f"{module.NAME}: no changes since the last build."

    width = max(len(label_for(p)) for p, _, _ in changes)
    lines = [
        f"{module.NAME}: {len(changes)} parameter(s) changed in Vital",
        "",
        f"  {'PARAMETER'.ljust(width)}  {'BASELINE':>12}  {'IN VITAL':>12}   (key)",
    ]
    for param, baseline, disk_value in changes:
        bv = "absent" if baseline is None else f"{baseline:.4f}"
        dv = "absent" if disk_value is None else f"{disk_value:.4f}"
        lines.append(
            f"  {label_for(param).ljust(width)}  {bv:>12}  {dv:>12}   {param}"
        )

    skipped = unchecked_count(module, path)
    if skipped:
        lines += [
            "",
            f"  ({skipped} parameter(s) the recipe omits have no known default "
            "and were not compared.)",
        ]

    lines += [
        "",
        "BASELINE is the recipe's value where it sets one, otherwise Vital's",
        "default. Fold the changes you meant into the recipe, then rebuild.",
        "Nothing is rewritten automatically -- a recipe's comments are the point.",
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


def main_cli() -> int:
    """Console-script entry point (`vital-reimport`)."""
    return main(sys.argv[1:])


if __name__ == "__main__":
    sys.exit(main_cli())
