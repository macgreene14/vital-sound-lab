#!/usr/bin/env python3
"""Compile recipes into `.vital` presets.

    python3 build.py                 # build everything
    python3 build.py odyssey_lead    # build one recipe
    python3 build.py --force         # overwrite presets edited in Vital
    python3 build.py --docs          # regenerate CLAUDE.md's generated section

A recipe module declares: NAME, STYLE, COMMENT, MACROS (4), WAVETABLES (3),
PARAMS, MODS, SAMPLE, TUNING.

**Why the manifest exists.** Presets are committed *and* meant to be tuned in
Vital's GUI, so a naive rebuild would silently destroy your tuning. The manifest
records the hash this tool last wrote for each preset; if the file on disk no
longer matches, it was edited elsewhere and the build leaves it alone. Losing
tuning without being told is the one failure this whole design exists to
prevent, so it fails closed and `--force` is the explicit way through.
"""

import hashlib
import importlib
import json
import pkgutil
import sys
from pathlib import Path

from vitalkit import project
from vitalkit.preset import build
from vitalkit.validate import validate

# Resolved from the working directory at import time; the CLI overrides it from
# --project. See vitalkit/project.py for why this is not Path(__file__).parent.
PROJECT = project.find_project()
PRESETS_DIR = project.presets_dir(PROJECT)
MANIFEST_PATH = project.manifest_path(PROJECT)

RECIPE_FIELDS = (
    "NAME",
    "STYLE",
    "COMMENT",
    "MACROS",
    "WAVETABLES",
    "PARAMS",
    "MODS",
    "SAMPLE",
    "TUNING",
)


def discover_recipes(proj: Path | None = None) -> list:
    """Every module under the project's `recipes/`, sorted for stable output."""
    project.ensure_importable(proj or PROJECT)
    import recipes

    found = []
    for info in pkgutil.iter_modules(recipes.__path__):
        found.append(importlib.import_module(f"recipes.{info.name}"))
    return sorted(found, key=lambda m: m.NAME)


def build_recipe(module) -> dict:
    """Turn a recipe module into a preset dict."""
    missing = [f for f in RECIPE_FIELDS if not hasattr(module, f)]
    if missing:
        raise ValueError(f"{module.__name__}: recipe is missing {missing}")

    return build(
        name=module.NAME,
        style=module.STYLE,
        comment=module.COMMENT,
        macros=module.MACROS,
        params=module.PARAMS,
        mods=module.MODS,
        wavetables=module.WAVETABLES,
        sample=module.SAMPLE,
    )


def serialise(preset: dict) -> bytes:
    """Stable, diff-friendly bytes. Sorted keys so reordering never shows up."""
    return json.dumps(preset, indent=1, sort_keys=True).encode("utf-8")


def preset_path(module, output_dir: Path | None = None) -> Path:
    """`<output>/<NAME>.vital`.

    The filename carries the name Vital displays -- `loadFromFile` calls
    `setPresetName(getFileNameWithoutExtension())` and ignores the JSON's own
    name -- so deriving it from NAME keeps the browser honest by construction.
    """
    return (output_dir or PRESETS_DIR) / f"{module.NAME}.vital"


def _load_manifest(path: Path) -> dict:
    try:
        return json.loads(path.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def write_preset(
    module,
    force: bool = False,
    output_dir: Path | None = None,
    manifest_path: Path | None = None,
) -> tuple[str, Path]:
    """Build, validate and write one recipe.

    Returns (status, path) where status is "written", "unchanged" or
    "skipped-edited". Exits on validation errors rather than writing a preset
    Vital would mis-load or silently mangle.
    """
    path = preset_path(module, output_dir)
    manifest_file = manifest_path or MANIFEST_PATH

    preset = build_recipe(module)
    errs, warns = validate(preset)
    for warning in warns:
        print(f"  warn  {module.NAME}: {warning}")
    if errs:
        for err in errs:
            print(f"  ERROR {module.NAME}: {err}", file=sys.stderr)
        raise SystemExit(f"{module.NAME} failed validation; nothing written")

    payload = serialise(preset)
    digest = hashlib.sha256(payload).hexdigest()
    manifest = _load_manifest(manifest_file)

    if path.exists():
        current = hashlib.sha256(path.read_bytes()).hexdigest()
        if current == digest:
            return "unchanged", path

        # The file differs from what the recipe now produces. Two reasons are
        # possible and they need opposite handling, which is the whole reason a
        # manifest exists:
        #
        #   current == recorded  -> the file is exactly what we last wrote, so
        #                           the difference came from editing the recipe.
        #                           Write it.
        #   current != recorded  -> something else changed the file. Leave it.
        #
        # A missing manifest entry falls into the second case deliberately. The
        # manifest is gitignored, so a fresh clone has none -- and silently
        # overwriting on a clone-tune-build sequence is exactly the data loss
        # this is here to prevent. An untouched committed preset is caught by
        # the `current == digest` check above, because builds are reproducible,
        # so failing closed here costs nothing in the normal case.
        recorded = manifest.get(path.name)
        if not force and current != recorded:
            return "skipped-edited", path

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)
    manifest[path.name] = digest
    manifest_file.write_text(json.dumps(manifest, indent=1, sort_keys=True))
    return "written", path


def _apply_project(argv: list[str]) -> list[str]:
    """Honour --project PATH by repointing this module's resolved paths."""
    global PROJECT, PRESETS_DIR, MANIFEST_PATH
    if "--project" in argv:
        i = argv.index("--project")
        PROJECT = project.find_project(argv[i + 1])
        PRESETS_DIR = project.presets_dir(PROJECT)
        MANIFEST_PATH = project.manifest_path(PROJECT)
        argv = argv[:i] + argv[i + 2:]
    return argv


def main(argv: list[str]) -> int:
    argv = _apply_project(argv)
    force = "--force" in argv
    docs_only = "--docs" in argv
    names = [a for a in argv if not a.startswith("--")]

    modules = discover_recipes()
    if names:
        modules = [m for m in modules if m.__name__.split(".")[-1] in names]
        if not modules:
            print(f"no recipes matched {names}", file=sys.stderr)
            return 1

    if not docs_only:
        for module in modules:
            status, path = write_preset(module, force=force)
            print(f"  {status:16s} {path.name}")
            if status == "skipped-edited":
                print(
                    f"      edited in Vital since the last build. Run "
                    f'`python3 reimport.py "{path}"` to see what changed, '
                    f"or --force to overwrite."
                )

    try:
        from vitalkit.docs_gen import generate_docs

        generate_docs(discover_recipes())
        print("  docs             CLAUDE.md")
    except ImportError:
        pass

    return 0


def main_cli() -> int:
    """Console-script entry point (`vital-build`)."""
    return main(sys.argv[1:])


if __name__ == "__main__":
    sys.exit(main_cli())
