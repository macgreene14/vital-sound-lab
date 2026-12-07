import pytest

from vitalkit.lofi import bandlimit, drift, grit, hiss
from vitalkit.validate import KNOWN_PARAMS, MOD_DESTINATIONS, MOD_SOURCES

ALL_HELPERS = (hiss, drift, bandlimit, grit)


@pytest.mark.parametrize("fn", ALL_HELPERS, ids=lambda f: f.__name__)
def test_every_emitted_param_name_is_real(fn):
    params, _ = fn()
    assert set(params) <= KNOWN_PARAMS, set(params) - KNOWN_PARAMS


@pytest.mark.parametrize("fn", ALL_HELPERS, ids=lambda f: f.__name__)
def test_every_emitted_mod_endpoint_is_real(fn):
    _, mods = fn()
    for source, destination, _amount in mods:
        assert source in MOD_SOURCES
        assert destination in MOD_DESTINATIONS


def test_hiss_enables_sample_oscillator():
    params, _ = hiss(0.08)
    assert params["sample_on"] == 1.0
    assert params["sample_level"] == 0.08
    assert params["sample_keytrack"] == 0.0
    assert params["sample_loop"] == 1.0


def test_drift_uses_perlin_style():
    params, mods = drift(random_slot=1)
    assert params["random_1_style"] == 0.0  # 0 = Perlin
    assert ("random_1", "osc_1_tune", pytest.approx(0.12)) in mods


def test_drift_can_target_a_second_oscillator_and_slot():
    params, mods = drift(depth=0.05, random_slot=2, osc=2)
    assert "random_2_style" in params
    assert ("random_2", "osc_2_tune", pytest.approx(0.05)) in mods


def test_bitcrush_selects_type_4():
    params, _ = grit("bitcrush")
    assert params["distortion_type"] == 4.0


def test_downsample_selects_type_5():
    params, _ = grit("downsample")
    assert params["distortion_type"] == 5.0


def test_softclip_selects_type_0():
    params, _ = grit("softclip")
    assert params["distortion_type"] == 0.0


def test_unknown_grit_kind_raises():
    with pytest.raises(ValueError):
        grit("wobblecrunch")


def test_bandlimit_cuts_the_top_end():
    params, _ = bandlimit(high_gain_db=-8.0)
    assert params["eq_on"] == 1.0
    assert params["eq_high_gain"] == -8.0


def test_bandlimit_rejects_a_boost():
    # This helper exists to remove top end; a positive gain means the caller
    # meant something else and would get a brighter sound, not a lofi one.
    with pytest.raises(ValueError):
        bandlimit(high_gain_db=6.0)


def test_drift_rejects_absurd_depth():
    with pytest.raises(ValueError):
        drift(depth=5.0)
