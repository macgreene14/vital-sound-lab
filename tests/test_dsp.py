import math
import struct
import wave

import pytest

from vitalkit.dsp import (
    SAMPLE_RATE,
    bandpass,
    bitcrush,
    decimate,
    exp_decay,
    highpass,
    lowpass,
    noise,
    normalize,
    peak,
    read_wav,
    rms,
    saturate,
    sine_sweep,
    spectral_centroid,
    write_wav,
)


def test_exp_decay_starts_at_one_and_ends_near_zero():
    env = exp_decay(0.1, tau=0.02)
    assert env[0] == pytest.approx(1.0)
    assert env[-1] < 0.01


def test_exp_decay_length_matches_duration():
    assert len(exp_decay(0.25, tau=0.05)) == int(0.25 * SAMPLE_RATE)


def test_spectral_centroid_is_accurate_enough_to_compare_with():
    import math as _m

    pure = [_m.sin(2 * _m.pi * 200 * i / SAMPLE_RATE) for i in range(8192)]
    assert 150.0 < spectral_centroid(pure) < 300.0


def test_sine_sweep_falls_in_pitch():
    """A kick is a sine sweeping down; check it really descends."""
    sig = sine_sweep(0.3, 200.0, 50.0)
    early = spectral_centroid(sig[:2048])
    late = spectral_centroid(sig[-2048:])
    assert late < early


def test_noise_is_deterministic_under_a_seed():
    assert noise(0.05, seed=3) == noise(0.05, seed=3)


def test_different_seeds_give_different_noise():
    assert noise(0.05, seed=3) != noise(0.05, seed=4)


def test_lowpass_reduces_spectral_centroid():
    n = noise(0.2, seed=1)
    assert spectral_centroid(lowpass(n, 400.0)[:4096]) < spectral_centroid(n[:4096])


def test_highpass_raises_spectral_centroid():
    n = noise(0.2, seed=1)
    assert spectral_centroid(highpass(n, 6000.0)[:4096]) > spectral_centroid(n[:4096])


def test_bandpass_centres_energy_near_its_frequency():
    n = noise(0.3, seed=2)
    centroid = spectral_centroid(bandpass(n, 1000.0, q=4.0)[:8192])
    assert 400.0 < centroid < 2600.0


def test_normalize_hits_the_requested_peak():
    assert peak(normalize([0.1, -0.05, 0.02], 0.9)) == pytest.approx(0.9)


def test_normalize_leaves_silence_alone_rather_than_dividing_by_zero():
    assert normalize([0.0] * 100, 0.9) == [0.0] * 100


def test_saturate_never_exceeds_unity():
    assert peak(saturate([5.0, -5.0, 0.3], drive=4.0)) <= 1.0


def test_saturate_adds_harmonics():
    """Soft clipping a sine must create energy that wasn't there."""
    pure = [math.sin(2 * math.pi * 200 * i / SAMPLE_RATE) for i in range(8192)]
    assert spectral_centroid(saturate(pure, drive=8.0)) > spectral_centroid(pure)


def test_bitcrush_quantises_to_the_requested_depth():
    # Midtread quantisation over -1..1 gives 2**bits intervals and therefore
    # 2**bits + 1 distinct boundary values.
    crushed = set(bitcrush([i / 500 - 1 for i in range(1000)], bits=3))
    assert len(crushed) <= 2**3 + 1


def test_decimate_holds_samples():
    out = decimate([i / 100 for i in range(100)], factor=4)
    assert out[0] == out[1] == out[2] == out[3]
    assert len(out) == 100


def test_wav_roundtrips(tmp_path):
    sig = normalize(noise(0.1, seed=9), 0.8)
    path = tmp_path / "t.wav"
    write_wav(path, sig)
    back = read_wav(path)
    assert len(back) == len(sig)
    # 16-bit quantisation, so allow one LSB of error
    assert all(abs(a - b) < 2 / 32767 for a, b in zip(sig, back))


def test_written_wav_is_a_valid_16bit_file(tmp_path):
    path = tmp_path / "t.wav"
    write_wav(path, noise(0.1, seed=1))
    with wave.open(str(path)) as w:
        assert w.getnchannels() == 1
        assert w.getsampwidth() == 2
        assert w.getframerate() == SAMPLE_RATE


def test_write_wav_rejects_nan():
    with pytest.raises(ValueError):
        write_wav("/tmp/should-not-exist.wav", [0.0, float("nan"), 0.0])


def test_rms_of_silence_is_zero():
    assert rms([0.0] * 10) == 0.0
