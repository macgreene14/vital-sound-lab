import json

import pytest

from vitalkit.build import write_preset
from recipes import tape_haze_pad
from vitalkit.reimport import diff_preset, label_for, report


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


def test_params_the_recipe_omits_are_ignored_when_at_their_default(built):
    """Vital writes full state on save -- all 772 parameters.

    A recipe sets ~100 of them. Without filtering by default value the report
    buries the real changes under hundreds of untouched rows.
    """
    d = json.loads(built.read_text())
    d["settings"]["delay_on"] = 0.0  # Vital's default; recipe never sets it
    d["settings"]["chorus_delay_1"] = -9.0  # also a default
    built.write_text(json.dumps(d))
    assert diff_preset(tape_haze_pad, built) == []


def test_param_the_recipe_omits_is_reported_when_moved_off_its_default(built):
    d = json.loads(built.read_text())
    d["settings"]["delay_on"] = 1.0  # user switched the delay on in Vital
    built.write_text(json.dumps(d))
    changes = diff_preset(tape_haze_pad, built)
    assert ("delay_on", 0.0, 1.0) in changes


def test_a_real_vital_style_full_save_reports_only_genuine_edits(built):
    """Simulate Vital writing every parameter at its default, plus one real edit."""
    from vitalkit.validate import KNOWN_PARAMS
    from vitalkit.reimport import default_for

    d = json.loads(built.read_text())
    for name in KNOWN_PARAMS:
        if name not in d["settings"]:
            fallback = default_for(name)
            if fallback is not None:
                d["settings"][name] = fallback
    d["settings"]["filter_1_resonance"] = 0.9
    built.write_text(json.dumps(d))

    changes = diff_preset(tape_haze_pad, built)
    assert [c[0] for c in changes] == ["filter_1_resonance"]
