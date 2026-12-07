import pytest

from vitalkit.units import (
    env_to_seconds,
    hz_to_semitones,
    semitones_to_hz,
    seconds_to_env,
)


def test_one_second_is_unity():
    assert seconds_to_env(1.0) == 1.0


def test_max_range_is_32_seconds():
    assert round(env_to_seconds(2.37842), 1) == 32.0


def test_roundtrip():
    assert round(env_to_seconds(seconds_to_env(0.45)), 6) == 0.45


def test_negative_seconds_raises():
    with pytest.raises(ValueError):
        seconds_to_env(-1.0)


def test_over_32_seconds_raises():
    with pytest.raises(ValueError):
        seconds_to_env(40.0)


def test_middle_c_is_semitone_60():
    assert round(hz_to_semitones(261.626)) == 60


def test_cutoff_clamped_at_top():
    # 30 kHz is ~138.8 semitones, genuinely above the 8..136 parameter range.
    # (20 kHz is only ~135.1 and must NOT clamp -- see the test below.)
    assert hz_to_semitones(30000.0) == 136.0


def test_audible_top_end_is_not_clamped():
    assert 135.0 < hz_to_semitones(20000.0) < 136.0


def test_cutoff_clamped_at_bottom():
    assert hz_to_semitones(1.0) == 8.0


def test_semitones_to_hz_is_inverse_of_hz_to_semitones():
    assert round(semitones_to_hz(hz_to_semitones(1200.0))) == 1200
