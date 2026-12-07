"""Drum one-shots synthesized from scratch.

No samples, no licensing question, nothing to download. This is also how the
machines everyone samples actually worked: an 808 kick is a sine with a fast
downward pitch envelope, its hat is six square waves at inharmonic ratios, and
a 909 snare is a tuned body plus a noise burst on a separate envelope. For
electronic and lofi material, synthesizing is the authentic method rather than
a substitute for recordings.

    vital-drums                        # a kit into Samples/Synth Kit/
    vital-drums --variants 4 --lofi 0.8

Each voice takes a seed, so a kit rebuilds byte-identically and any one-shot you
like can be reproduced. `lofi` (0..1) applies bit reduction, decimation,
saturation and a darkening filter -- matched to the palette the preset library
already uses.

What synthesis gives you here: tuned, consistent, instantly re-renderable
one-shots at any character. What it does not give you is a real room, a real
drummer, or the complexity of a recorded acoustic kit -- for those you want
actual recordings.
"""

import argparse
import sys
from pathlib import Path

from vitalkit import project
from vitalkit.dsp import (
    SAMPLE_RATE,
    apply_env,
    attack_decay,
    bandpass,
    bitcrush,
    decimate,
    exp_decay,
    highpass,
    lowpass,
    metallic,
    noise,
    normalize,
    peak,
    saturate,
    sine,
    sine_sweep,
    write_wav,
)

# 808-style inharmonic ratios for the metal voices. Non-integer on purpose --
# integer ratios would sound pitched rather than metallic.
_HAT_PARTIALS = [263.0, 400.0, 421.0, 474.0, 587.0, 845.0]


def _mix(*layers: list[float]) -> list[float]:
    """Sum layers of differing length, padding with silence."""
    length = max((len(layer) for layer in layers), default=0)
    out = [0.0] * length
    for layer in layers:
        for i, s in enumerate(layer):
            out[i] += s
    return out


def _fade_tail(signal: list[float], ms: float = 8.0) -> list[float]:
    """Taper the last few milliseconds to zero.

    Any one-shot that stops while still moving clicks on playback. Cheap to
    prevent, extremely audible if you don't.
    """
    n = int(ms * SAMPLE_RATE / 1000)
    if n <= 0 or n >= len(signal):
        return signal
    out = list(signal)
    for i in range(n):
        out[-1 - i] *= i / n
    return out


# --- voices -----------------------------------------------------------------

def kick(rng) -> list[float]:
    """Sine with a fast downward pitch sweep, plus a click transient."""
    start = rng.uniform(140.0, 220.0)
    end = rng.uniform(42.0, 58.0)
    length = rng.uniform(0.35, 0.60)

    body = sine_sweep(length, start, end, curve=rng.uniform(2.5, 5.0))
    # tau capped at length/4.5 so the envelope reaches ~1% by the end. An
    # uncapped tau of 0.18 s over a 0.35 s kick still sits at 14% amplitude
    # when the file stops, which clicks audibly on every trigger.
    tau = min(rng.uniform(0.09, 0.18), length / 4.5)
    body = apply_env(body, exp_decay(length, tau=tau))

    # A few ms of highpassed noise: the beater hitting the skin. Without it the
    # kick has weight but no definition on small speakers.
    # Kept deliberately quiet and short. The centroid is amplitude-weighted
    # across the whole file, so a broadband click at 0.15-0.35 dragged the
    # kick's measured brightness from ~200 Hz up past 500 -- audible as a
    # clicky kick rather than a thumping one.
    click = apply_env(highpass(noise(0.006, seed=rng.randint(0, 1 << 20)), 1000.0),
                      exp_decay(0.006, tau=0.0012))
    click = [s * rng.uniform(0.08, 0.18) for s in click]

    return saturate(_mix(body, click), drive=rng.uniform(1.4, 2.4))


def snare(rng) -> list[float]:
    """Two tuned bodies plus a bandpassed noise burst on its own envelope."""
    length = rng.uniform(0.16, 0.30)
    f1 = rng.uniform(170.0, 210.0)
    body = _mix(
        apply_env(sine(length, f1), exp_decay(length, tau=rng.uniform(0.03, 0.06))),
        [s * 0.6 for s in apply_env(
            sine(length, f1 * rng.uniform(1.45, 1.6)),
            exp_decay(length, tau=rng.uniform(0.02, 0.04)))],
    )
    seed = rng.randint(0, 1 << 20)
    # Two noise layers, not one. A single band at 1.4-2.4 kHz measured 1.8 kHz
    # against ~3.7 kHz for the 25 real snares in Live's library -- audibly dull,
    # missing the crack that sits well above the shell's body.
    rattle = apply_env(
        bandpass(noise(length, seed=seed), rng.uniform(1900.0, 3200.0),
                 q=rng.uniform(0.7, 1.3)),
        exp_decay(length, tau=rng.uniform(0.05, 0.11)),
    )
    crack = apply_env(
        highpass(noise(length, seed=seed + 1), rng.uniform(4500.0, 7000.0)),
        exp_decay(length, tau=rng.uniform(0.012, 0.03)),
    )
    return saturate(
        _mix([s * 0.5 for s in body], rattle, [s * 0.55 for s in crack]),
        drive=rng.uniform(1.2, 2.0),
    )


def _hat(rng, length: float, tau: float) -> list[float]:
    detune = rng.uniform(0.92, 1.12)
    tone = metallic(length, [f * detune for f in _HAT_PARTIALS])
    tone = highpass(tone, rng.uniform(6000.0, 9000.0))
    hiss = highpass(noise(length, seed=rng.randint(0, 1 << 20)), 7000.0)
    mixed = _mix([s * 0.7 for s in tone], [s * 0.45 for s in hiss])
    return apply_env(mixed, exp_decay(length, tau=tau))


def hat_closed(rng) -> list[float]:
    return _hat(rng, rng.uniform(0.05, 0.09), tau=rng.uniform(0.010, 0.022))


def hat_open(rng) -> list[float]:
    return _hat(rng, rng.uniform(0.30, 0.55), tau=rng.uniform(0.09, 0.18))


def clap(rng) -> list[float]:
    """Three offset noise bursts and a longer tail.

    A clap is several hands not quite in time. One burst sounds like a snare;
    the staggered repeats are what make it read as a clap.
    """
    band = rng.uniform(900.0, 1500.0)
    seed = rng.randint(0, 1 << 20)
    bursts = []
    for i in range(3):
        gap = int(rng.uniform(0.006, 0.013) * SAMPLE_RATE) * i
        burst = apply_env(
            bandpass(noise(0.03, seed=seed + i), band, q=0.8),
            exp_decay(0.03, tau=0.004),
        )
        bursts.append([0.0] * gap + burst)
    tail = apply_env(
        bandpass(noise(0.22, seed=seed + 9), band * 1.1, q=0.7),
        exp_decay(0.22, tau=rng.uniform(0.04, 0.08)),
    )
    return saturate(_mix(*bursts, [s * 0.8 for s in tail]), drive=1.3)


def tom(rng) -> list[float]:
    length = rng.uniform(0.22, 0.40)
    start = rng.uniform(150.0, 320.0)
    body = apply_env(
        sine_sweep(length, start, start * 0.72, curve=2.0),
        exp_decay(length, tau=rng.uniform(0.06, 0.13)),
    )
    skin = apply_env(
        bandpass(noise(0.04, seed=rng.randint(0, 1 << 20)), start * 3.0, q=1.0),
        exp_decay(0.04, tau=0.008),
    )
    return saturate(_mix(body, [s * 0.25 for s in skin]), drive=1.5)


def rim(rng) -> list[float]:
    """Very short, hard, high. Mostly transient."""
    length = rng.uniform(0.03, 0.06)
    seed = rng.randint(0, 1 << 20)
    click = apply_env(
        bandpass(noise(length, seed=seed), rng.uniform(1700.0, 2600.0), q=1.6),
        exp_decay(length, tau=rng.uniform(0.004, 0.009)),
    )
    ring = apply_env(sine(length, rng.uniform(380.0, 520.0)),
                     exp_decay(length, tau=0.006))
    return saturate(_mix(click, [s * 0.4 for s in ring]), drive=2.0)


def shaker(rng) -> list[float]:
    """Noise with a soft attack -- the sound is in the envelope, not the tone."""
    length = rng.uniform(0.10, 0.18)
    sig = highpass(noise(length, seed=rng.randint(0, 1 << 20)),
                   rng.uniform(4000.0, 7000.0))
    return apply_env(sig, attack_decay(length, attack=rng.uniform(0.004, 0.012),
                                       tau=rng.uniform(0.02, 0.05)))


VOICES = {
    "kick": kick,
    "snare": snare,
    "hat_closed": hat_closed,
    "hat_open": hat_open,
    "clap": clap,
    "tom": tom,
    "rim": rim,
    "shaker": shaker,
}


# --- rendering --------------------------------------------------------------

def render_voice(name: str, seed: int = 0, lofi: float = 0.35) -> list[float]:
    """Render one one-shot. `lofi` 0..1 scales the degradation."""
    if name not in VOICES:
        raise KeyError(f"unknown voice {name!r}; expected one of {sorted(VOICES)}")

    import random

    rng = random.Random(f"{name}-{seed}")
    sig = VOICES[name](rng)

    if lofi > 0.0:
        # Matches the preset library's vocabulary: bit reduction, decimation
        # (aliasing), saturation, and a darkening lowpass.
        bits = int(round(12 - 6 * lofi))
        sig = bitcrush(sig, bits=max(4, bits))
        factor = int(round(1 + 3 * lofi))
        if factor > 1:
            sig = decimate(sig, factor)
        sig = saturate(sig, drive=1.0 + 1.5 * lofi)
        # Two poles, not one. Decimation and bit reduction both *add* high
        # frequencies, and a single biquad at 6 kHz leaves enough of them that
        # the lofi version measures brighter than the clean one.
        cutoff = 16000.0 - 10000.0 * lofi
        sig = lowpass(lowpass(sig, cutoff), cutoff)

    sig = _fade_tail(normalize(sig, 0.95))
    # Normalising before the fade leaves the peak slightly under target; a
    # second pass would re-amplify the faded tail, so accept the small loss.
    return sig if peak(sig) > 0.0 else sig


def build_kit(
    out_dir: str | Path, variants: int = 3, seed: int = 0, lofi: float = 0.35
) -> list[Path]:
    """Render every voice `variants` times into `out_dir`."""
    out = Path(out_dir)
    paths = []
    for name in sorted(VOICES):
        for v in range(variants):
            sig = render_voice(name, seed=seed * 1000 + v, lofi=lofi)
            path = out / f"{name}_{v + 1:02d}.wav"
            write_wav(path, sig)
            paths.append(path)
    return paths


LIVE_USER_LIBRARY = Path.home() / "Music" / "Ableton" / "User Library" / "Samples"


def install_kit(kit_dir: str | Path, dest_root: str | Path | None = None) -> Path:
    """Copy a kit into Live's User Library so its browser can see it.

    Copies rather than symlinks on purpose. Live's browser indexes the User
    Library but does **not** traverse symlinks -- a symlinked kit never appears
    and never gets indexed, with no error to explain why. (Vital's own browser
    does follow them, which makes the difference easy to misdiagnose.)

    Re-running overwrites, so regenerating a kit and re-installing keeps the two
    copies identical.
    """
    import shutil

    kit_dir = Path(kit_dir)
    root = Path(dest_root).expanduser() if dest_root else LIVE_USER_LIBRARY
    dest = root / kit_dir.name

    if dest.is_symlink():
        dest.unlink()  # clear a previous symlink attempt
    root.mkdir(parents=True, exist_ok=True)
    dest.mkdir(exist_ok=True)

    for wav in sorted(kit_dir.glob("*.wav")):
        shutil.copy2(wav, dest / wav.name)
    return dest


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Synthesize a drum kit from scratch.")
    ap.add_argument("-v", "--variants", type=int, default=3,
                    help="one-shots per voice (default 3)")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--lofi", type=float, default=0.35,
                    help="0..1 degradation amount (default 0.35)")
    ap.add_argument("--name", default="Synth Kit", help="kit folder name")
    ap.add_argument("--project", help="project directory")
    ap.add_argument(
        "--install", nargs="?", const="auto", metavar="PATH",
        help="also copy the kit into Live's User Library (or PATH). Live's "
             "browser does not traverse symlinks, so real files are required.",
    )
    args = ap.parse_args(argv)

    if not 0.0 <= args.lofi <= 1.0:
        print("--lofi must be within 0..1", file=sys.stderr)
        return 1

    proj = project.find_project(args.project)
    out_dir = proj / "Samples" / args.name
    paths = build_kit(out_dir, variants=args.variants, seed=args.seed,
                      lofi=args.lofi)

    print(f"wrote {len(paths)} one-shots to "
          f"{out_dir.relative_to(proj) if proj in out_dir.parents else out_dir}/")
    for name in sorted(VOICES):
        made = [p for p in paths if p.stem.startswith(name)]
        print(f"  {name:12s} {len(made)}")
    if args.install:
        installed = install_kit(out_dir, None if args.install == "auto" else args.install)
        print(f"\ninstalled to {installed}")
        print("It appears in Live under User Library > Samples.")
    else:
        print("\nDrag the folder onto a Drum Rack in Live to play it.")
        print("Not showing in Live's browser? Use --install: Live's browser "
              "does not follow symlinks.")
    return 0


def main_cli() -> int:
    return main()


if __name__ == "__main__":
    sys.exit(main_cli())
