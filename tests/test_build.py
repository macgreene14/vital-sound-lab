import json

import pytest

from vitalkit.build import build_recipe, preset_path, write_preset
from recipes import tape_haze_pad
from vitalkit.validate import validate


@pytest.fixture
def out(tmp_path):
    """An isolated output dir so tests never touch the real Presets/."""
    return {"output_dir": tmp_path, "manifest_path": tmp_path / ".manifest.json"}


def _edit_on_disk(path, param, value):
    """Simulate a GUI tweak: change one parameter and save."""
    d = json.loads(path.read_text())
    d["settings"][param] = value
    path.write_text(json.dumps(d))


def test_build_produces_a_valid_preset():
    errs, _ = validate(build_recipe(tape_haze_pad))
    assert errs == []


def test_filename_matches_recipe_name(out):
    _status, path = write_preset(tape_haze_pad, **out)
    assert path.stem == tape_haze_pad.NAME


def test_preset_path_agrees_with_write(out):
    _status, path = write_preset(tape_haze_pad, **out)
    assert path == preset_path(tape_haze_pad, output_dir=out["output_dir"])


def test_rebuild_is_byte_identical(out):
    a = write_preset(tape_haze_pad, **out)[1].read_bytes()
    b = write_preset(tape_haze_pad, force=True, **out)[1].read_bytes()
    assert a == b


def test_first_build_reports_written(out):
    assert write_preset(tape_haze_pad, **out)[0] == "written"


def test_second_build_reports_unchanged(out):
    write_preset(tape_haze_pad, **out)
    assert write_preset(tape_haze_pad, **out)[0] == "unchanged"


def test_gui_edited_preset_is_not_clobbered(out):
    _s, path = write_preset(tape_haze_pad, **out)
    _edit_on_disk(path, "filter_1_cutoff", 99.0)
    before = path.read_bytes()
    assert write_preset(tape_haze_pad, **out)[0] == "skipped-edited"
    assert path.read_bytes() == before  # untouched


def test_force_overwrites_gui_edits(out):
    _s, path = write_preset(tape_haze_pad, **out)
    _edit_on_disk(path, "filter_1_cutoff", 99.0)
    assert write_preset(tape_haze_pad, force=True, **out)[0] == "written"
    assert json.loads(path.read_text())["settings"]["filter_1_cutoff"] != 99.0


def test_missing_manifest_does_not_crash(out):
    write_preset(tape_haze_pad, **out)
    out["manifest_path"].unlink(missing_ok=True)
    assert write_preset(tape_haze_pad, **out)[0] in {"written", "unchanged"}


def test_recipe_declares_four_macros():
    assert len(tape_haze_pad.MACROS) == 4


def test_build_refuses_to_write_an_invalid_preset(monkeypatch, out):
    monkeypatch.setattr(tape_haze_pad, "PARAMS", {"filter_1_cuttoff": 60.0})
    with pytest.raises(SystemExit):
        write_preset(tape_haze_pad, force=True, **out)


def test_recipe_is_deterministic():
    assert json.dumps(build_recipe(tape_haze_pad)) == json.dumps(
        build_recipe(tape_haze_pad)
    )


def test_unrecorded_preset_is_not_clobbered(out):
    """A preset on disk with no manifest entry must be treated as possibly edited.

    The manifest is gitignored, so a fresh clone has none. Clone, tune in Vital,
    build -- without this the tuning is silently overwritten, which is the exact
    failure the manifest exists to prevent.
    """
    _s, path = write_preset(tape_haze_pad, **out)
    _edit_on_disk(path, "filter_1_cutoff", 99.0)
    out["manifest_path"].unlink(missing_ok=True)  # simulate a fresh clone
    before = path.read_bytes()
    assert write_preset(tape_haze_pad, **out)[0] == "skipped-edited"
    assert path.read_bytes() == before


def test_unmodified_preset_without_manifest_is_unchanged(out):
    """A fresh clone must not report every committed preset as edited.

    Builds are byte-reproducible, so an untouched committed preset hashes equal
    to what the recipe produces and needs no manifest entry to be recognised.
    """
    write_preset(tape_haze_pad, **out)
    out["manifest_path"].unlink(missing_ok=True)
    assert write_preset(tape_haze_pad, **out)[0] == "unchanged"
