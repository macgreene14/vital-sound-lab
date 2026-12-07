"""Conversions between human units and Vital's raw parameter values.

Vital stores most parameters on scales that don't match how you'd describe a
sound. The two that bite hardest, both taken from `synth_parameters.cpp`:

  * Envelope attack/decay/release are `kQuartic` over a raw range of
    0.0..2.37842, displayed in seconds. Seconds = raw**4, so the full range is
    0..32 seconds and a raw value of 1.0 is exactly one second.
  * Filter cutoff is `kLinear` over 8.0..136.0 and displayed in *semitones* --
    MIDI note numbers, not hertz. The default of 60 is middle C.
"""

import math

ENV_RAW_MAX = 2.37842
ENV_SECONDS_MAX = ENV_RAW_MAX**4  # ~32.0

CUTOFF_MIN_SEMITONES = 8.0
CUTOFF_MAX_SEMITONES = 136.0

_A4_HZ = 440.0
_A4_SEMITONE = 69.0


def seconds_to_env(seconds: float) -> float:
    """Seconds -> raw envelope value. Quartic, so raw = seconds ** 0.25."""
    if seconds < 0.0:
        raise ValueError(f"envelope time cannot be negative: {seconds}")
    if seconds > ENV_SECONDS_MAX:
        raise ValueError(
            f"envelope time {seconds}s exceeds Vital's maximum of "
            f"{ENV_SECONDS_MAX:.1f}s"
        )
    return seconds**0.25


def env_to_seconds(raw: float) -> float:
    """Raw envelope value -> seconds."""
    return raw**4


def hz_to_semitones(hz: float) -> float:
    """Frequency -> filter cutoff, clamped to the parameter's 8..136 range."""
    if hz <= 0.0:
        raise ValueError(f"frequency must be positive: {hz}")
    note = _A4_SEMITONE + 12.0 * math.log2(hz / _A4_HZ)
    return max(CUTOFF_MIN_SEMITONES, min(CUTOFF_MAX_SEMITONES, note))


def semitones_to_hz(note: float) -> float:
    """Filter cutoff in semitones -> frequency."""
    return _A4_HZ * (2.0 ** ((note - _A4_SEMITONE) / 12.0))
