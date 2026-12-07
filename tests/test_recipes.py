import json

import pytest

from vitalkit.build import build_recipe, discover_recipes
from recipes import odyssey_lead, pawn_shop_keys, tape_haze_pad, wax_sub_bass
from vitalkit.validate import validate

ALL = [tape_haze_pad, wax_sub_bass, odyssey_lead, pawn_shop_keys]


@pytest.mark.parametrize("m", ALL, ids=lambda m: m.NAME)
def test_recipe_validates(m):
    assert validate(build_recipe(m))[0] == []


@pytest.mark.parametrize("m", ALL, ids=lambda m: m.NAME)
def test_recipe_contract(m):
    assert len(m.MACROS) == 4
    assert len(m.WAVETABLES) == 3
    assert m.TUNING.strip()
    assert m.COMMENT.strip()


@pytest.mark.parametrize("m", ALL, ids=lambda m: m.NAME)
def test_recipe_is_deterministic(m):
    assert json.dumps(build_recipe(m)) == json.dumps(build_recipe(m))


@pytest.mark.parametrize("m", ALL, ids=lambda m: m.NAME)
def test_every_recipe_has_degradation(m):
    # Heavy lofi was the explicit brief; assert it is actually present rather
    # than trusting that the recipe remembered to apply it.
    settings = build_recipe(m)["settings"]
    assert settings.get("sample_on") == 1.0 or settings.get("distortion_on") == 1.0


@pytest.mark.parametrize("m", ALL, ids=lambda m: m.NAME)
def test_every_recipe_drifts(m):
    # Perlin drift into osc tune is the shared signature of the set.
    mods = build_recipe(m)["settings"]["modulations"]
    assert any(
        mod["source"].startswith("random_") and mod["destination"].endswith("_tune")
        for mod in mods
    )


def test_names_are_unique():
    assert len({m.NAME for m in ALL}) == 4


def test_discovery_finds_all_four():
    assert len(discover_recipes()) == 4


def test_each_recipe_covers_a_distinct_role():
    assert {m.STYLE for m in ALL} == {"Pad", "Bass", "Lead", "Keys"}


@pytest.mark.parametrize("m", ALL, ids=lambda m: m.NAME)
def test_engaged_unison_is_actually_detuned(m):
    """unison_detune is 0..10 (default 4.47), not 0..1.

    Across the installed packs, presets with unison engaged use a median of
    2.54 and a p25 of 1.07. A value under 1.0 with several voices stacked is
    effectively no detuning -- the voices pile up in unison and the sound is
    thin, however wide the recipe's notes claim it is.
    """
    settings = build_recipe(m)["settings"]
    for osc in (1, 2, 3):
        voices = settings.get(f"osc_{osc}_unison_voices", 1.0)
        detune = settings.get(f"osc_{osc}_unison_detune")
        if voices > 1 and detune is not None:
            assert detune >= 1.0, (
                f"osc_{osc}: {voices:.0f} voices at detune {detune} is inaudible"
            )
