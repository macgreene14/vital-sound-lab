import pytest

from tests.helpers import minimal_preset


def test_has_all_four_required_subobjects():
    p = minimal_preset()
    assert {"sample", "lfos", "wavetables", "modulations"} <= set(p["settings"])


def test_exactly_eight_lfos():
    assert len(minimal_preset()["settings"]["lfos"]) == 8


def test_exactly_three_wavetables():
    assert len(minimal_preset()["settings"]["wavetables"]) == 3


def test_exactly_64_mod_slots():
    assert len(minimal_preset()["settings"]["modulations"]) == 64


def test_mod_amount_lands_in_paired_scalar():
    p = minimal_preset(mods=[("env_2", "filter_1_cutoff", 0.75)])
    assert p["settings"]["modulations"][0] == {
        "source": "env_2",
        "destination": "filter_1_cutoff",
    }
    assert p["settings"]["modulation_1_amount"] == 0.75


def test_unused_mod_slots_are_empty():
    p = minimal_preset(mods=[("env_2", "filter_1_cutoff", 0.75)])
    assert p["settings"]["modulations"][1] == {"source": "", "destination": ""}


def test_synth_version_is_1_5_5():
    assert minimal_preset()["synth_version"] == "1.5.5"


def test_lfo_point_invariants():
    for lfo in minimal_preset()["settings"]["lfos"]:
        assert len(lfo["points"]) == 2 * lfo["num_points"]
        assert len(lfo["powers"]) == lfo["num_points"]
        assert isinstance(lfo["smooth"], bool)


def test_more_than_64_mods_raises():
    with pytest.raises(ValueError):
        minimal_preset(mods=[("env_2", "filter_1_cutoff", 0.1)] * 65)


def test_wrong_wavetable_count_raises():
    with pytest.raises(ValueError):
        minimal_preset(wavetables=[])


def test_macros_land_in_top_level_keys():
    p = minimal_preset(macros=["DRIFT", "HAZE", "WIDTH", "AIR"])
    assert p["macro1"] == "DRIFT" and p["macro4"] == "AIR"


def test_wrong_macro_count_raises():
    with pytest.raises(ValueError):
        minimal_preset(macros=["ONE", "TWO"])
