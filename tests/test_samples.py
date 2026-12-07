import base64

from vitalkit.samples import sine, white_noise


def test_samples_decode_to_length_times_two_bytes():
    s = white_noise(2048, seed=1)
    assert len(base64.b64decode(s["samples"])) == 4096


def test_declared_length_matches_payload():
    s = white_noise(4410, seed=1)
    assert s["length"] == 4410
    assert len(base64.b64decode(s["samples"])) == 8820


def test_seeded_noise_is_deterministic():
    assert white_noise(2048, seed=7) == white_noise(2048, seed=7)


def test_different_seeds_differ():
    assert white_noise(2048, seed=1) != white_noise(2048, seed=2)


def test_sample_has_the_keys_the_loader_reads():
    # Sample::jsonToState reads length, sample_rate and samples unguarded.
    assert {"length", "sample_rate", "samples"} <= set(white_noise(2048).keys())


def test_sine_is_deterministic():
    assert sine(2048) == sine(2048)
