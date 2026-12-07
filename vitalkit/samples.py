"""The `settings["sample"]` object -- required in every preset.

This is the key that actually breaks a hand-authored preset. `loadSample`'s
`if (sample)` tests the C++ `Sample*` pointer, not the json, and then calls
`Sample::jsonToState` regardless, which reads `data["length"]`,
`data["sample_rate"]` and `data["samples"]` with no guard. Omit the key and you
get a `json::type_error`, which Vital reports as "Preset file is corrupted." --
a message that has nothing to do with the file being malformed.

`samples` is base64 of `length` little-endian int16. Doubling as the Sample
oscillator's content means white noise here *is* the tape hiss layer when
`sample_on` is enabled.

Lengths: 2048 is attested in installed presets (the "Sine" default) and costs
~5.5 KB of base64. The 44100-frame "White Noise" default costs ~117 KB, which is
a lot of base64 to carry in git for a noise floor -- use the short loop unless
the repetition is audible.
"""

import base64
import math
import random
import struct

DEFAULT_LENGTH = 2048
DEFAULT_SAMPLE_RATE = 44100

_INT16_PEAK = 32767


def _sample(name: str, pcm: list[int], sample_rate: int) -> dict:
    return {
        "name": name,
        "length": len(pcm),
        "sample_rate": sample_rate,
        "samples": base64.b64encode(
            struct.pack(f"<{len(pcm)}h", *pcm)
        ).decode("ascii"),
    }


def white_noise(
    length: int = DEFAULT_LENGTH,
    seed: int = 0,
    sample_rate: int = DEFAULT_SAMPLE_RATE,
    amplitude: float = 0.9,
) -> dict:
    """White noise, seeded so builds stay byte-reproducible.

    Used as the tape-hiss layer via the Sample oscillator. An unseeded
    `random` here would make every build produce a different file and turn
    `git diff` into noise, so the seed is not optional.
    """
    rng = random.Random(seed)
    peak = int(_INT16_PEAK * amplitude)
    pcm = [rng.randint(-peak, peak) for _ in range(length)]
    return _sample("White Noise", pcm, sample_rate)


def sine(
    length: int = DEFAULT_LENGTH,
    sample_rate: int = DEFAULT_SAMPLE_RATE,
    amplitude: float = 0.5,
) -> dict:
    """A single sine cycle. The cheap default when a preset doesn't use hiss."""
    pcm = [
        int(_INT16_PEAK * amplitude * math.sin(2.0 * math.pi * i / length))
        for i in range(length)
    ]
    return _sample("Sine", pcm, sample_rate)
