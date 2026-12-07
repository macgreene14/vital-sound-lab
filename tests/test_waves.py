import base64
import struct

import pytest

from vitalkit.waves import harmonic_wave, wave_data, wave_source


def test_wave_data_decodes_to_2048_float32():
    raw = base64.b64decode(wave_data(harmonic_wave([1.0])))
    assert len(raw) == 8192


def test_samples_within_unit_range():
    f = struct.unpack("<2048f", base64.b64decode(wave_data(harmonic_wave([1.0]))))
    assert min(f) >= -1.0 and max(f) <= 1.0


def test_single_harmonic_is_a_sine():
    f = harmonic_wave([1.0])
    assert abs(f[512] - 1.0) < 0.01  # peak at quarter cycle


def test_harmonic_wave_returns_2048_samples():
    assert len(harmonic_wave([1.0, 0.5, 0.25])) == 2048


def test_silent_frame_raises_rather_than_producing_nan():
    with pytest.raises(ValueError):
        wave_data([0.0] * 2048)


def test_deterministic():
    assert wave_data(harmonic_wave([1.0, 0.5])) == wave_data(harmonic_wave([1.0, 0.5]))


def test_wave_source_shape():
    wt = wave_source("Test", [harmonic_wave([1.0])])
    assert set(wt) == {
        "author",
        "full_normalize",
        "groups",
        "name",
        "remove_all_dc",
        "version",
    }
    assert wt["groups"][0]["components"][0]["type"] == "Wave Source"


def test_wave_source_keyframe_positions_are_sequential():
    wt = wave_source("Test", [harmonic_wave([1.0]), harmonic_wave([1.0, 0.5])])
    kfs = wt["groups"][0]["components"][0]["keyframes"]
    assert [k["position"] for k in kfs] == [0, 1]
