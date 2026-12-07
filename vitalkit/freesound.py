"""Pull CC0 drum one-shots from Freesound.

    export FREESOUND_API_KEY=...        # freesound.org/apiv2/apply
    vital-freesound                      # a kit into Samples/Freesound CC0/
    vital-freesound --per-voice 8 --dry-run

Needs a free API key. Register at https://freesound.org/apiv2/apply -- takes a
couple of minutes and the key is issued immediately.

**Licence filtering is not optional here.** Freesound hosts CC0, CC-BY and
CC-BY-NC content side by side. This tool requests CC0 only, and then *verifies*
the licence on each result before downloading, because a filter that silently
stops working would quietly fill your kit with samples you cannot legally use in
a release. Anything whose licence does not come back as CC0 is skipped and
counted.

**A real limitation:** an API key alone grants access to Freesound's *previews*,
which are lossy (HQ MP3/OGG). Downloading the lossless originals requires OAuth2
with a user authorisation step, which is beyond what a key can do. For drum
one-shots an HQ preview is usually fine, but it is not bit-identical to the
uploaded file, and you should know that rather than discover it later.

Downloads are gitignored and a manifest records the source id, uploader and
licence for every file -- CC0 waives attribution, but keeping provenance is
simply good practice.
"""

import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from vitalkit import project

API_ROOT = "https://freesound.org/apiv2"
CC0 = "http://creativecommons.org/publicdomain/zero/1.0/"

# What to search for, and the folder each lands in.
VOICE_QUERIES = {
    "kick": "kick drum one shot",
    "snare": "snare drum one shot",
    "hat_closed": "closed hihat one shot",
    "hat_open": "open hihat one shot",
    "clap": "clap one shot",
    "tom": "tom drum one shot",
    "rim": "rimshot one shot",
    "shaker": "shaker percussion one shot",
}

# Drum one-shots are short. Anything long is a loop, a field recording or a
# track, none of which belong in a one-shot kit.
MAX_DURATION_S = 3.0


class FreesoundError(RuntimeError):
    pass


def _get(path: str, token: str, **params) -> dict:
    params["token"] = token
    url = f"{API_ROOT}{path}?{urllib.parse.urlencode(params)}"
    try:
        with urllib.request.urlopen(url, timeout=45) as response:
            return json.loads(response.read())
    except urllib.error.HTTPError as exc:
        if exc.code == 401:
            raise FreesoundError(
                "Freesound rejected the key (401). Check FREESOUND_API_KEY, or "
                "get one at https://freesound.org/apiv2/apply"
            ) from exc
        if exc.code == 429:
            raise FreesoundError(
                "Freesound rate limit reached (429). Wait and retry, or lower "
                "--per-voice."
            ) from exc
        raise FreesoundError(f"Freesound returned HTTP {exc.code}") from exc


def search(voice: str, token: str, limit: int = 5) -> list[dict]:
    """CC0 results for one voice, shortest first so one-shots beat loops."""
    data = _get(
        "/search/text/",
        token,
        query=VOICE_QUERIES[voice],
        filter=f'license:"Creative Commons 0" duration:[0 TO {MAX_DURATION_S}]',
        fields="id,name,license,username,duration,previews,samplerate",
        sort="score",
        page_size=min(limit * 3, 60),
    )
    return data.get("results", [])


def is_cc0(sound: dict) -> bool:
    """Verify the licence rather than trusting the query filter."""
    return (sound.get("license") or "").rstrip("/") == CC0.rstrip("/")


def download(sound: dict, dest: Path, token: str) -> Path | None:
    """Fetch the highest-quality preview available. Returns None on failure."""
    previews = sound.get("previews") or {}
    for key in ("preview-hq-ogg", "preview-hq-mp3", "preview-lq-ogg"):
        url = previews.get(key)
        if not url:
            continue
        suffix = ".ogg" if "ogg" in key else ".mp3"
        safe = "".join(c if c.isalnum() or c in " -_" else "_"
                       for c in sound["name"])[:60].strip()
        path = dest / f"{sound['id']}_{safe}{suffix}"
        try:
            request = urllib.request.Request(
                f"{url}{'&' if '?' in url else '?'}token={token}"
            )
            with urllib.request.urlopen(request, timeout=90) as response:
                payload = response.read()
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError):
            continue
        if len(payload) < 1024:  # a truncated or error body, not audio
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(payload)
        return path
    return None


def pull(
    out_dir: Path, token: str, per_voice: int = 5, dry_run: bool = False
) -> dict:
    """Search, verify, and download. Returns a manifest."""
    manifest: dict = {"source": "freesound.org", "license": "CC0", "files": {}}
    skipped = 0

    for voice in sorted(VOICE_QUERIES):
        try:
            results = search(voice, token, limit=per_voice)
        except FreesoundError as exc:
            print(f"  {voice}: {exc}", file=sys.stderr)
            break

        taken = 0
        for sound in results:
            if taken >= per_voice:
                break
            if not is_cc0(sound):
                skipped += 1
                continue
            if dry_run:
                print(f"  {voice:12s} would take #{sound['id']:>9}  "
                      f"{sound['duration']:.2f}s  {sound['name'][:44]}")
                taken += 1
                continue

            path = download(sound, out_dir / voice, token)
            if path is None:
                continue
            manifest["files"][f"{voice}/{path.name}"] = {
                "id": sound["id"],
                "name": sound["name"],
                "uploader": sound.get("username"),
                "license": sound.get("license"),
                "duration": sound.get("duration"),
                "url": f"https://freesound.org/s/{sound['id']}/",
            }
            taken += 1
        if not dry_run:
            print(f"  {voice:12s} {taken}")

    if skipped:
        print(f"\n  {skipped} result(s) skipped: licence was not CC0 on verification")
    return manifest


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Pull CC0 drum one-shots from Freesound.")
    ap.add_argument("--api-key", default=os.environ.get("FREESOUND_API_KEY"))
    ap.add_argument("-n", "--per-voice", type=int, default=5)
    ap.add_argument("--name", default="Freesound CC0", help="kit folder name")
    ap.add_argument("--dry-run", action="store_true",
                    help="show what would be downloaded, fetch nothing")
    ap.add_argument("--project", help="project directory")
    args = ap.parse_args(argv)

    if not args.api_key:
        print(
            "No API key. Either:\n"
            "  export FREESOUND_API_KEY=...   (get one at "
            "https://freesound.org/apiv2/apply)\n"
            "  or pass --api-key\n",
            file=sys.stderr,
        )
        return 1

    proj = project.find_project(args.project)
    out_dir = proj / "Samples" / args.name

    print(f"pulling CC0 one-shots, {args.per_voice} per voice"
          f"{' (dry run)' if args.dry_run else ''}...")
    try:
        manifest = pull(out_dir, args.api_key, args.per_voice, args.dry_run)
    except FreesoundError as exc:
        print(f"\n{exc}", file=sys.stderr)
        return 1

    if args.dry_run:
        return 0

    count = len(manifest["files"])
    if not count:
        print("\nnothing downloaded", file=sys.stderr)
        return 1

    (out_dir / "ATTRIBUTION.json").write_text(json.dumps(manifest, indent=1))
    print(f"\nwrote {count} file(s) to {out_dir}/")
    print("provenance recorded in ATTRIBUTION.json")
    print("\nNote: these are HQ previews (lossy). Lossless originals need OAuth2.")
    return 0


def main_cli() -> int:
    return main()


if __name__ == "__main__":
    sys.exit(main_cli())
