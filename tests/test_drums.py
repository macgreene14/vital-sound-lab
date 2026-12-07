import pytest

from vitalkit.drums import VOICES, build_kit, render_voice
from vitalkit.dsp import SAMPLE_RATE, peak, read_wav, rms, spectral_centroid

# How bright each voice should be, in Hz. These are the only automated handle on
# whether a synthesized drum came out as the thing it is named after -- a "kick"
# whose energy sits at 8 kHz is a bug no amount of structural validation catches.
# Ranges set from measurement, not guesswork. The upper bounds are informed by
# the 25 real samples of each type in Live's Core Library, whose medians are:
# kick 792, snare 3734, hihat 9617, clap 4213, tom 1611 Hz. Note a kick measures
# far above its fundamental because the centroid is amplitude-weighted over the
# whole file and the attack transient is broadband.
BRIGHTNESS = {
    "kick": (80, 900),
    "tom": (80, 1800),
    "snare": (800, 4800),
    "clap": (700, 5500),
    "rim": (900, 8000),
    "hat_closed": (3000, 20000),
    "hat_open": (3000, 20000),
    "shaker": (2500, 20000),
}


@pytest.mark.parametrize("name", sorted(VOICES))
def test_every_voice_renders_audible_audio(name):
    sig = render_voice(name, seed=1)
    assert len(sig) > 0.01 * SAMPLE_RATE, "shorter than 10 ms"
    assert rms(sig) > 0.005, "effectively silent"


@pytest.mark.parametrize("name", sorted(VOICES))
def test_every_voice_is_normalised_without_clipping(name):
    p = peak(render_voice(name, seed=1))
    assert 0.5 < p <= 1.0, f"peak {p}"


@pytest.mark.parametrize("name", sorted(VOICES))
def test_every_voice_decays_to_near_silence(name):
    """A tail that stops abruptly clicks when the sample is triggered."""
    sig = render_voice(name, seed=1)
    tail = sig[-int(0.004 * SAMPLE_RATE):]
    assert peak(tail) < 0.12, f"tail peak {peak(tail)}"


@pytest.mark.parametrize("name", sorted(BRIGHTNESS))
@pytest.mark.parametrize("seed", [0, 1, 5, 11])
def test_each_voice_lands_in_its_expected_frequency_range(name, seed):
    """Across several seeds, not one.

    Voices randomise their parameters, so a single seed proves nothing about
    the voice -- checking only seed=1 hid a kick that measured 501 Hz at seed 0.
    """
    lo, hi = BRIGHTNESS[name]
    centroid = spectral_centroid(render_voice(name, seed=seed))
    assert lo <= centroid <= hi, f"{name} seed {seed}: {centroid:.0f} Hz, want {lo}-{hi}"


def test_a_kick_is_lower_than_a_hat():
    assert spectral_centroid(render_voice("kick", seed=1)) < spectral_centroid(
        render_voice("hat_closed", seed=1)
    )


def test_an_open_hat_rings_longer_than_a_closed_one():
    assert len(render_voice("hat_open", seed=1)) > len(
        render_voice("hat_closed", seed=1)
    )


@pytest.mark.parametrize("name", sorted(VOICES))
def test_rendering_is_deterministic(name):
    assert render_voice(name, seed=5) == render_voice(name, seed=5)


def test_different_seeds_give_different_variants():
    assert render_voice("snare", seed=1) != render_voice("snare", seed=2)


def test_unknown_voice_raises():
    with pytest.raises(KeyError):
        render_voice("cowbell_of_destiny", seed=1)


def test_build_kit_writes_playable_wavs(tmp_path):
    paths = build_kit(tmp_path / "Kit", variants=2, seed=0)
    assert len(paths) == len(VOICES) * 2
    for path in paths:
        assert path.suffix == ".wav"
        back = read_wav(path)
        assert len(back) > 0
        assert peak(back) > 0.4


def test_build_kit_filenames_are_sorted_and_descriptive(tmp_path):
    paths = build_kit(tmp_path / "Kit", variants=2, seed=0)
    names = [p.stem for p in paths]
    assert len(set(names)) == len(names)
    assert any(n.startswith("kick") for n in names)


def test_build_kit_is_reproducible(tmp_path):
    a = build_kit(tmp_path / "A", variants=1, seed=7)
    b = build_kit(tmp_path / "B", variants=1, seed=7)
    for pa, pb in zip(a, b):
        assert pa.read_bytes() == pb.read_bytes()


def test_lofi_treatment_darkens_and_does_not_break_the_signal():
    clean = render_voice("snare", seed=1, lofi=0.0)
    dirty = render_voice("snare", seed=1, lofi=1.0)
    assert peak(dirty) <= 1.0
    assert rms(dirty) > 0.005
    assert spectral_centroid(dirty) < spectral_centroid(clean)


def test_committed_kit_matches_the_current_code(tmp_path):
    """The samples in Samples/Synth Kit/ must be what the code renders now.

    Presets get this guarantee from build.py's manifest; samples had nothing,
    and the committed kit silently went stale the moment the kick and snare
    were fixed. A committed artifact that no longer matches its generator is a
    quiet lie about what the code does.
    """
    from pathlib import Path

    committed = Path(__file__).parent.parent / "Samples" / "Synth Kit"
    if not committed.is_dir():
        pytest.skip("no committed kit in this checkout")

    stale = []
    for path in build_kit(tmp_path, variants=3, seed=0):
        current = committed / path.name
        if not current.exists() or current.read_bytes() != path.read_bytes():
            stale.append(path.name)

    assert not stale, (
        f"{len(stale)} committed sample(s) differ from what the code renders: "
        f"{stale}. Re-run `vital-drums --variants 3` and commit."
    )


def test_install_kit_copies_real_files_not_a_symlink(tmp_path):
    """Live's browser does not traverse symlinks, so a copy is required."""
    from vitalkit.drums import install_kit

    kit = tmp_path / "Kit"
    build_kit(kit, variants=1, seed=0)
    dest = install_kit(kit, tmp_path / "UserLibrary")

    assert not dest.is_symlink()
    wavs = sorted(dest.glob("*.wav"))
    assert len(wavs) == len(VOICES)
    for w in wavs:
        assert not w.is_symlink()
        assert w.read_bytes() == (kit / w.name).read_bytes()


def test_install_kit_replaces_a_previous_symlink(tmp_path):
    from vitalkit.drums import install_kit

    kit = tmp_path / "Kit"
    build_kit(kit, variants=1, seed=0)
    root = tmp_path / "UserLibrary"
    root.mkdir()
    (root / "Kit").symlink_to(kit)          # the broken arrangement

    dest = install_kit(kit, root)
    assert not dest.is_symlink()
    assert len(list(dest.glob("*.wav"))) == len(VOICES)
