import json

import pytest

from build import write_preset
from recipes import tape_haze_pad
from reimport import diff_preset, label_for, report


@pytest.fixture
def built(tmp_path):
    _status, path = write_preset(
        tape_haze_pad,
        force=True,
        output_dir=tmp_path,
        manifest_path=tmp_path / ".manifest.json",
    )
    return path


def _tweak(path, param, value):
    d = json.loads(path.read_text())
    d["settings"][param] = value
    path.write_text(json.dumps(d))


def test_unmodified_preset_reports_no_changes(built):
    assert diff_preset(tape_haze_pad, built) == []


def test_detects_a_single_changed_param(built):
    _tweak(built, "filter_1_cutoff", 99.0)
    changes = diff_preset(tape_haze_pad, built)
    assert len(changes) == 1
    param, recipe_value, disk_value = changes[0]
    assert param == "filter_1_cutoff"
    assert disk_value == 99.0
    assert recipe_value != 99.0


def test_detects_changed_mod_amount(built):
    _tweak(built, "modulation_1_amount", 0.9)
    assert any(p == "modulation_1_amount" for p, _, _ in diff_preset(tape_haze_pad, built))


def test_detects_multiple_changes(built):
    _tweak(built, "filter_1_cutoff", 99.0)
    _tweak(built, "filter_1_resonance", 0.8)
    assert len(diff_preset(tape_haze_pad, built)) == 2


def test_report_includes_human_label(built):
    _tweak(built, "filter_1_cutoff", 99.0)
    assert "Cutoff" in report(tape_haze_pad, built)


def test_report_says_so_when_nothing_changed(built):
    assert "no changes" in report(tape_haze_pad, built).lower()


def test_label_for_resolves_templated_params():
    assert label_for("filter_1_cutoff") == "Cutoff"
    assert label_for("env_2_decay") == "Decay"


def test_label_for_falls_back_to_the_raw_name():
    assert label_for("not_a_real_param") == "not_a_real_param"
