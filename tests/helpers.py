"""Shared test fixtures."""

from vitalkit.preset import build
from vitalkit.samples import sine
from vitalkit.waves import harmonic_wave, wave_source

SILENT_TABLE_SUBSTITUTE = [0.0] * 2047 + [1e-6]


def minimal_preset(**overrides) -> dict:
    """The smallest preset that satisfies Vital's loader."""
    kwargs = dict(
        name="Test",
        style="Bass",
        comment="",
        macros=["M1", "M2", "M3", "M4"],
        params={"osc_1_on": 1.0, "filter_1_cutoff": 60.0},
        mods=[],
        wavetables=[
            wave_source("A", [harmonic_wave([1.0])]),
            wave_source("B", [harmonic_wave([1.0])]),
            wave_source("C", [harmonic_wave([1.0])]),
        ],
        sample=sine(2048),
    )
    kwargs.update(overrides)
    return build(**kwargs)
