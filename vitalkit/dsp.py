"""Audio DSP primitives, standard library only.

Enough to synthesize drums from scratch: oscillators, noise, envelopes, biquad
filters, saturation, bit/rate reduction, and WAV I/O. Signals are plain lists of
floats nominally in -1..1, which is slow but completely dependency-free and
fast enough for one-shots a few hundred milliseconds long.

Biquad coefficients follow the Audio EQ Cookbook (Robert Bristow-Johnson).
"""

import math
import random
import struct
import wave
from pathlib import Path

SAMPLE_RATE = 44100
_INT16_MAX = 32767


# --- generators -------------------------------------------------------------

def _samples(duration: float) -> int:
    return max(1, int(duration * SAMPLE_RATE))


def sine(duration: float, freq: float, phase: float = 0.0) -> list[float]:
    n = _samples(duration)
    w = 2.0 * math.pi * freq / SAMPLE_RATE
    return [math.sin(w * i + phase) for i in range(n)]


def sine_sweep(
    duration: float, start_hz: float, end_hz: float, curve: float = 3.0
) -> list[float]:
    """Sine whose frequency falls exponentially from start to end.

    This *is* a kick drum: an 808 kick is a sine with a fast downward pitch
    envelope. `curve` sets how quickly it drops -- higher means the pitch
    collapses sooner, which reads as more thump and less tone.
    Phase is integrated rather than recomputed per sample, otherwise the
    waveform tears audibly as the frequency changes.
    """
    n = _samples(duration)
    out = []
    phase = 0.0
    for i in range(n):
        t = i / n
        freq = end_hz + (start_hz - end_hz) * math.exp(-curve * t)
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        out.append(math.sin(phase))
    return out


def noise(duration: float, seed: int = 0) -> list[float]:
    """White noise, seeded so a kit rebuilds byte-identically."""
    rng = random.Random(seed)
    return [rng.uniform(-1.0, 1.0) for _ in range(_samples(duration))]


def metallic(duration: float, freqs: list[float]) -> list[float]:
    """Summed square waves at inharmonic ratios -- an 808 hi-hat.

    The 808's cymbal and hat are six square oscillators at deliberately
    non-integer ratios, which is why they sound metallic rather than pitched.
    """
    n = _samples(duration)
    out = [0.0] * n
    for freq in freqs:
        w = 2.0 * math.pi * freq / SAMPLE_RATE
        for i in range(n):
            out[i] += 1.0 if math.sin(w * i) >= 0.0 else -1.0
    return [s / len(freqs) for s in out]


# --- envelopes --------------------------------------------------------------

def exp_decay(duration: float, tau: float) -> list[float]:
    """Exponential decay from 1.0. `tau` is the time constant in seconds."""
    n = _samples(duration)
    return [math.exp(-(i / SAMPLE_RATE) / tau) for i in range(n)]


def attack_decay(duration: float, attack: float, tau: float) -> list[float]:
    """Short linear attack into an exponential decay.

    A few milliseconds of attack removes the click that a hard start puts on
    the transient -- unless you want the click, which a kick often does.
    """
    n = _samples(duration)
    a = max(1, int(attack * SAMPLE_RATE))
    out = []
    for i in range(n):
        env = (i / a) if i < a else math.exp(-((i - a) / SAMPLE_RATE) / tau)
        out.append(env)
    return out


def apply_env(signal: list[float], env: list[float]) -> list[float]:
    return [s * e for s, e in zip(signal, env)]


# --- filters ----------------------------------------------------------------

def _biquad(signal: list[float], b0, b1, b2, a0, a1, a2) -> list[float]:
    b0, b1, b2, a1, a2 = b0 / a0, b1 / a0, b2 / a0, a1 / a0, a2 / a0
    out = []
    x1 = x2 = y1 = y2 = 0.0
    for x0 in signal:
        y0 = b0 * x0 + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
        out.append(y0)
        x2, x1 = x1, x0
        y2, y1 = y1, y0
    return out


def lowpass(signal: list[float], freq: float, q: float = 0.707) -> list[float]:
    w0 = 2.0 * math.pi * min(freq, SAMPLE_RATE * 0.49) / SAMPLE_RATE
    cos_w0, alpha = math.cos(w0), math.sin(w0) / (2.0 * q)
    return _biquad(signal, (1 - cos_w0) / 2, 1 - cos_w0, (1 - cos_w0) / 2,
                   1 + alpha, -2 * cos_w0, 1 - alpha)


def highpass(signal: list[float], freq: float, q: float = 0.707) -> list[float]:
    w0 = 2.0 * math.pi * min(freq, SAMPLE_RATE * 0.49) / SAMPLE_RATE
    cos_w0, alpha = math.cos(w0), math.sin(w0) / (2.0 * q)
    return _biquad(signal, (1 + cos_w0) / 2, -(1 + cos_w0), (1 + cos_w0) / 2,
                   1 + alpha, -2 * cos_w0, 1 - alpha)


def bandpass(
    signal: list[float], freq: float, q: float = 1.0, stages: int = 2
) -> list[float]:
    """Band-pass, cascaded by default.

    One biquad has 6 dB/octave skirts, which over a 22 kHz span leaves enough
    residual high end that band-passed noise still measures bright -- a 1 kHz
    band on white noise comes out with a centroid near 3.5 kHz. Drum bodies and
    clap bands want a tighter band than that, so two stages is the default.
    """
    w0 = 2.0 * math.pi * min(freq, SAMPLE_RATE * 0.49) / SAMPLE_RATE
    cos_w0, sin_w0 = math.cos(w0), math.sin(w0)
    alpha = sin_w0 / (2.0 * q)
    out = signal
    for _ in range(max(1, stages)):
        out = _biquad(out, alpha, 0.0, -alpha, 1 + alpha, -2 * cos_w0, 1 - alpha)
    return out


# --- shaping ----------------------------------------------------------------

def saturate(signal: list[float], drive: float = 2.0) -> list[float]:
    """Soft clipping via tanh. Adds harmonics and glues a transient together."""
    return [math.tanh(s * drive) for s in signal]


def bitcrush(signal: list[float], bits: int = 8) -> list[float]:
    """Quantise amplitude. Gravelly; the classic lofi digital artefact."""
    levels = 2**bits
    return [max(-1.0, min(1.0, round(s * (levels / 2)) / (levels / 2)))
            for s in signal]


def decimate(signal: list[float], factor: int) -> list[float]:
    """Sample-and-hold downsampling -- aliasing, the *other* lofi artefact.

    Distinct from bitcrush: this invents false high partials rather than making
    the signal gravelly.
    """
    if factor <= 1:
        return list(signal)
    out = []
    held = 0.0
    for i, s in enumerate(signal):
        if i % factor == 0:
            held = s
        out.append(held)
    return out


# --- analysis ---------------------------------------------------------------

def peak(signal: list[float]) -> float:
    return max((abs(s) for s in signal), default=0.0)


def rms(signal: list[float]) -> float:
    if not signal:
        return 0.0
    return math.sqrt(sum(s * s for s in signal) / len(signal))


def normalize(signal: list[float], target: float = 0.95) -> list[float]:
    p = peak(signal)
    if p == 0.0:
        return list(signal)  # silence stays silent rather than dividing by zero
    return [s * (target / p) for s in signal]


def spectral_centroid(signal: list[float], bins: int = 512) -> float:
    """Amplitude-weighted mean frequency, in Hz -- "how bright is this".

    A naive DFT over `bins` bins. Used to assert that a kick really is low and
    a hat really is high, which is the only automated handle on whether a
    synthesized drum came out as intended.

    The Hann window is not optional. Without it, a rectangular window leaks
    energy across the whole spectrum and a pure 200 Hz sine measures about
    2 kHz -- useless for the comparisons this function exists to make. Windowed,
    the same sine reads near 200 Hz.
    """
    n = min(len(signal), bins * 2)
    if n == 0:
        return 0.0
    window = [
        s * 0.5 * (1.0 - math.cos(2.0 * math.pi * i / (n - 1)))
        for i, s in enumerate(signal[:n])
    ] if n > 1 else list(signal[:n])
    weighted = total = 0.0
    for k in range(1, n // 2):
        re = im = 0.0
        w = 2.0 * math.pi * k / n
        for i, s in enumerate(window):
            re += s * math.cos(w * i)
            im -= s * math.sin(w * i)
        mag = math.hypot(re, im)
        weighted += mag * (k * SAMPLE_RATE / n)
        total += mag
    return weighted / total if total else 0.0


# --- file I/O ---------------------------------------------------------------

def write_wav(path: str | Path, signal: list[float], sample_rate: int = SAMPLE_RATE):
    """16-bit mono WAV. Rejects NaN rather than writing a corrupt file."""
    frames = bytearray()
    for s in signal:
        if s != s or s in (float("inf"), float("-inf")):
            raise ValueError("signal contains NaN or infinity")
        clipped = max(-1.0, min(1.0, s))
        frames += struct.pack("<h", int(clipped * _INT16_MAX))

    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sample_rate)
        w.writeframes(bytes(frames))


def read_wav(path: str | Path) -> list[float]:
    with wave.open(str(path)) as w:
        raw = w.readframes(w.getnframes())
        count = len(raw) // 2
    return [v / _INT16_MAX for v in struct.unpack(f"<{count}h", raw)]
