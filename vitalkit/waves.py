"""Wavetable synthesis.

A Vital Wave Source keyframe carries `wave_data`: 2048 little-endian float32
samples normalised to -1..1, base64 encoded -- 8192 bytes decoded, ~11 KB of
base64. Building these numerically rather than copying an Audio File Source blob
out of an existing preset is what keeps presets small and diffable (tens of KB
instead of ~1 MB).
"""

import base64
import math
import struct

FRAME_SIZE = 2048
WAVETABLE_VERSION = "1.5.5"


def harmonic_wave(
    amps: list[float], phases: list[float] | None = None
) -> list[float]:
    """One cycle built from a harmonic amplitude list. amps[0] is the fundamental.

    Not normalised -- `wave_data` does that. A saw is `[1/n for n in 1..N]`;
    a square or hollow tone is the same over odd harmonics only.
    """
    if phases is None:
        phases = [0.0] * len(amps)
    if len(phases) != len(amps):
        raise ValueError(
            f"phases must match amps in length: {len(phases)} vs {len(amps)}"
        )

    out = []
    for i in range(FRAME_SIZE):
        t = i / FRAME_SIZE
        out.append(
            sum(
                a * math.sin(2.0 * math.pi * (n + 1) * t + p)
                for n, (a, p) in enumerate(zip(amps, phases))
                if a
            )
        )
    return out


def wave_data(samples: list[float]) -> str:
    """2048 floats -> base64 of little-endian float32, peak-normalised to -1..1.

    A silent frame raises rather than normalising by zero. Dividing by a zero
    peak yields NaN, which Python's json module will happily write as the bare
    token `NaN` -- not valid JSON, and Vital's parser rejects it, producing the
    same misleading "Preset file is corrupted." dialog as a structural fault.
    A silent oscillator frame is always a recipe bug, so it's worth surfacing.
    """
    if len(samples) != FRAME_SIZE:
        raise ValueError(f"expected {FRAME_SIZE} samples, got {len(samples)}")

    peak = max(abs(min(samples)), abs(max(samples)))
    if peak == 0.0:
        raise ValueError(
            "refusing to build a silent wavetable frame: normalising by a zero "
            "peak produces NaN, which is not valid JSON"
        )

    normalised = [s / peak for s in samples]
    return base64.b64encode(
        struct.pack(f"<{FRAME_SIZE}f", *normalised)
    ).decode("ascii")


def wave_source(name: str, frames: list[list[float]]) -> dict:
    """A complete `settings["wavetables"][n]` entry of type Wave Source.

    Several frames make a morphable table: `osc_N_wave_frame` sweeps between
    them, which is the main source of movement in these presets.
    """
    if not frames:
        raise ValueError("a wavetable needs at least one frame")

    return {
        "author": "",
        "full_normalize": True,
        "groups": [
            {
                "components": [
                    {
                        "type": "Wave Source",
                        "interpolation": 1,
                        "interpolation_style": 1,
                        "keyframes": [
                            {"position": i, "wave_data": wave_data(f)}
                            for i, f in enumerate(frames)
                        ],
                    }
                ]
            }
        ],
        "name": name,
        "remove_all_dc": True,
        "version": WAVETABLE_VERSION,
    }
