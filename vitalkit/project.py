"""Locating the project a command is operating on.

`vitalkit` has two roles, and they need different homes:

  * **Library** -- wavetable synthesis, preset assembly, validation, and the
    three vocabularies. Ships inside the installed package, read-only.
  * **Project** -- your `recipes/` and the `Presets/` they compile into. Lives
    in a directory you own and write to.

Before packaging, both were the same directory and `Path(__file__).parent` was
good enough. Installed via pip it is `site-packages`, which is the wrong place
to write presets and may not be writable at all. So commands resolve a project
directory instead:

  1. `--project PATH` on the command line
  2. `$VITAL_PROJECT`
  3. the nearest ancestor of the working directory containing `recipes/`
  4. the working directory

Bundled read-only data (`param_names.txt`, `param_labels.json`,
`param_defaults.json`) always comes from the package. Generated data
(`pack_stats.json`, `lab-seeds.json`, `.build-manifest.json`) always goes to
the project.
"""

import os
import sys
from pathlib import Path

PACKAGE_DIR = Path(__file__).parent

_MARKERS = ("recipes", "pyproject.toml", ".git")


def find_project(explicit: str | Path | None = None) -> Path:
    """Resolve the project directory. See the module docstring for the order."""
    if explicit:
        path = Path(explicit).expanduser().resolve()
        if not path.is_dir():
            raise NotADirectoryError(f"--project {path} is not a directory")
        return path

    env = os.environ.get("VITAL_PROJECT")
    if env:
        return Path(env).expanduser().resolve()

    cwd = Path.cwd().resolve()
    for candidate in (cwd, *cwd.parents):
        if (candidate / "recipes").is_dir():
            return candidate
    return cwd


def presets_dir(project: Path) -> Path:
    return project / "Presets"


def lab_dir(project: Path) -> Path:
    return presets_dir(project) / "Lab"


def recipes_dir(project: Path) -> Path:
    return project / "recipes"


def manifest_path(project: Path) -> Path:
    return project / ".build-manifest.json"


def seeds_path(project: Path) -> Path:
    return project / "lab-seeds.json"


def claude_md(project: Path) -> Path:
    return project / "CLAUDE.md"


def pack_stats_path(project: Path) -> Path:
    """Mined statistics are an output, so they belong to the project."""
    return project / "pack_stats.json"


def bundled(name: str) -> Path:
    """Read-only data shipped inside the package."""
    path = PACKAGE_DIR / name
    if not path.exists():
        raise FileNotFoundError(f"bundled data missing: {name}")
    return path


def ensure_importable(project: Path) -> None:
    """Put the project on `sys.path` so `import recipes.foo` works.

    Recipes are Python modules in the user's project, not in the package, so
    they are not importable until their parent directory is on the path.
    """
    entry = str(project)
    if entry not in sys.path:
        sys.path.insert(0, entry)
