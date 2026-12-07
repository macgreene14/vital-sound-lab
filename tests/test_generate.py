"""Invariants for the generator.

Written after `generate.py` rather than before it -- the generator is
exploratory code whose output shape emerged from running it. These lock the
properties that actually matter, since nobody can listen to 100 presets to
check them.
"""

import itertools

import pytest

from vitalkit.generate import (
    ARCHETYPES,
    MIN_DISTANCE,
    WAVE_FAMILIES,
    _distance,
    _feature_vector,
    generate,
    make_candidate,
)
from vitalkit import genres
from vitalkit.validate import validate

BATCH = 16  # two per archetype; enough to exercise the gate without being slow


@pytest.fixture(scope="module")
def batch():
    return generate(BATCH, start_seed=4242)


def test_generates_the_requested_count(batch):
    assert len(batch) == BATCH


def test_every_generated_preset_is_valid(batch):
    for preset in batch:
        errs, _ = validate(preset)
        assert errs == [], f"{preset['_meta']['name']}: {errs}"


def test_no_two_presets_are_within_the_distance_gate(batch):
    vectors = [_feature_vector(p["settings"]) for p in batch]
    for a, b in itertools.combinations(vectors, 2):
        assert _distance(a, b) >= MIN_DISTANCE


def test_names_are_unique(batch):
    names = [p["_meta"]["name"] for p in batch]
    assert len(set(names)) == len(names)


def test_archetype_coverage_is_even(batch):
    seen = {p["_meta"]["archetype"] for p in batch}
    assert seen == set(ARCHETYPES)


def test_same_seed_reproduces_identical_output():
    a = make_candidate("Pad", "granular_texture", "saw", 77)
    b = make_candidate("Pad", "granular_texture", "saw", 77)
    assert a == b


def test_different_seeds_produce_different_output():
    a = make_candidate("Pad", "granular_texture", "saw", 77)
    b = make_candidate("Pad", "granular_texture", "saw", 78)
    assert a != b


def test_every_archetype_and_genre_combination_builds():
    """No combination may raise -- the generator walks all of them."""
    for archetype in ARCHETYPES:
        for genre in genres.ALL_GENRES:
            preset = make_candidate(archetype, genre, "saw", 11)
            errs, _ = validate(preset)
            assert errs == [], f"{archetype}/{genre}: {errs}"


def test_every_wavetable_family_builds():
    for family in WAVE_FAMILIES:
        preset = make_candidate("Lead", "supersaw", family, 5)
        assert validate(preset)[0] == []


def test_batch_exercises_previously_unused_dimensions(batch):
    """The whole point of the generator: reach past the hand recipes' 30% of Vital."""
    settings = [p["settings"] for p in batch]
    used = lambda pred: any(pred(s) for s in settings)
    assert used(lambda s: s.get("osc_1_spectral_morph_type", 0) > 0)
    assert used(lambda s: s.get("filter_2_on", 0) > 0)
    assert used(
        lambda s: s.get("osc_1_distortion_type", 0) > 0
        or s.get("osc_2_distortion_type", 0) > 0
    )


def test_every_preset_has_at_least_one_modulation(batch):
    """A static preset is a dead preset."""
    for preset in batch:
        wired = [m for m in preset["settings"]["modulations"] if m["source"]]
        assert wired, f"{preset['_meta']['name']} has no modulation"


def test_bass_archetype_stays_in_its_register(batch):
    for preset in batch:
        if preset["_meta"]["archetype"] != "Bass":
            continue
        s = preset["settings"]
        if s.get("filter_1_on") and "filter_1_cutoff" in s:
            assert s["filter_1_cutoff"] < 80.0, "bass filter is too bright"


def test_envelope_values_stay_in_range(batch):
    for preset in batch:
        s = preset["settings"]
        for key, value in s.items():
            if key.startswith("env_") and key.split("_")[-1] in {
                "attack", "decay", "release"
            }:
                assert 0.0 <= value <= 2.37842, f"{key}={value} out of range"


def test_generated_presets_sit_at_an_attested_folder_depth(tmp_path, monkeypatch):
    """Vital is only known to scan one folder level below Presets/.

    Of the 75 installed presets, 31 sit directly in `Presets/` and 44 one
    folder down. Nothing is two levels deep, so nothing proves Vital looks
    there -- and a preset Vital cannot see is a preset that does not exist.
    """
    from vitalkit import generate

    monkeypatch.setattr(generate, "LAB_DIR", tmp_path / "Presets" / "Lab")
    monkeypatch.setattr(generate, "SEEDS_PATH", tmp_path / "lab-seeds.json")
    paths = generate.write(generate.generate(3, start_seed=909))

    for path in paths:
        depth = path.relative_to(tmp_path / "Presets").as_posix().count("/")
        assert depth <= 1, f"{path} is {depth} folders below Presets/"


def test_generated_filenames_carry_their_archetype(tmp_path, monkeypatch):
    """The filename is what Vital displays, so it has to do the sorting."""
    from vitalkit import generate

    monkeypatch.setattr(generate, "LAB_DIR", tmp_path / "Presets" / "Lab")
    monkeypatch.setattr(generate, "SEEDS_PATH", tmp_path / "lab-seeds.json")
    paths = generate.write(generate.generate(3, start_seed=909))

    archetypes = set(ARCHETYPES)
    for path in paths:
        assert any(path.stem.startswith(a) for a in archetypes), path.stem


def test_second_generate_run_preserves_earlier_seeds(tmp_path, monkeypatch):
    """lab-seeds.json is what makes a generated preset reproducible.

    Running the generator again without --clean must not drop the entries for
    presets already on disk, or those files become orphans with no recorded
    recipe and no way to rebuild or promote them.
    """
    import json

    from vitalkit import generate

    monkeypatch.setattr(generate, "LAB_DIR", tmp_path / "Presets" / "Lab")
    monkeypatch.setattr(generate, "SEEDS_PATH", tmp_path / "lab-seeds.json")

    generate.write(generate.generate(3, start_seed=100))
    first = set(json.loads((tmp_path / "lab-seeds.json").read_text()))

    generate.write(generate.generate(3, start_seed=500))
    after = set(json.loads((tmp_path / "lab-seeds.json").read_text()))

    assert first <= after, f"lost seeds: {first - after}"
    assert len(after) == 6
