"""Freesound tests, offline.

The licence check is the part worth testing hardest: a filter that silently
stopped working would fill a kit with samples that can't legally be used in a
release, and nothing downstream would notice.
"""

import json

import pytest

from vitalkit.freesound import (
    CC0,
    MAX_DURATION_S,
    VOICE_QUERIES,
    download,
    is_cc0,
    main,
    pull,
)


def _sound(license_url=CC0, sid=1, name="kick"):
    return {
        "id": sid,
        "name": name,
        "license": license_url,
        "username": "someone",
        "duration": 0.4,
        "previews": {"preview-hq-ogg": "https://example.invalid/a.ogg"},
    }


def test_cc0_is_accepted():
    assert is_cc0(_sound())


def test_cc0_accepted_without_trailing_slash():
    assert is_cc0(_sound(CC0.rstrip("/")))


@pytest.mark.parametrize(
    "license_url",
    [
        "http://creativecommons.org/licenses/by/3.0/",
        "http://creativecommons.org/licenses/by-nc/3.0/",
        "http://creativecommons.org/licenses/by-nc-nd/4.0/",
        "http://creativecommons.org/licenses/sampling+/1.0/",
        "",
    ],
)
def test_every_non_cc0_licence_is_rejected(license_url):
    assert not is_cc0(_sound(license_url))


def test_missing_licence_field_is_rejected():
    assert not is_cc0({"id": 1, "name": "x"})


def test_all_voices_have_a_query():
    assert set(VOICE_QUERIES) >= {"kick", "snare", "hat_closed", "clap"}


def test_duration_cap_excludes_loops():
    assert MAX_DURATION_S <= 5.0


def test_pull_skips_non_cc0_results(monkeypatch, tmp_path, capsys):
    """A CC-BY result must be counted as skipped, never downloaded."""
    from vitalkit import freesound

    monkeypatch.setattr(
        freesound, "search",
        lambda voice, token, limit=5: [
            _sound("http://creativecommons.org/licenses/by/3.0/", sid=99)
        ],
    )
    downloads = []
    monkeypatch.setattr(
        freesound, "download",
        lambda s, d, t: downloads.append(s) or (d / "x"),
    )

    manifest = pull(tmp_path, token="fake", per_voice=2)
    assert downloads == [], "a non-CC0 sound was downloaded"
    assert manifest["files"] == {}
    assert "not CC0" in capsys.readouterr().out


def test_pull_records_provenance_for_accepted_files(monkeypatch, tmp_path):
    from vitalkit import freesound

    monkeypatch.setattr(freesound, "search",
                        lambda voice, token, limit=5: [_sound(sid=7, name="boom")])
    monkeypatch.setattr(freesound, "download",
                        lambda s, d, t: tmp_path / f"{s['id']}_boom.ogg")

    manifest = pull(tmp_path, token="fake", per_voice=1)
    assert manifest["license"] == "CC0"
    entry = next(iter(manifest["files"].values()))
    assert entry["id"] == 7
    assert entry["url"] == "https://freesound.org/s/7/"
    assert entry["uploader"] == "someone"


def test_download_returns_none_when_no_preview_available(tmp_path):
    assert download({"id": 1, "name": "x", "previews": {}}, tmp_path, "t") is None


def test_main_without_a_key_exits_nonzero_and_explains(monkeypatch, capsys):
    monkeypatch.delenv("FREESOUND_API_KEY", raising=False)
    assert main([]) == 1
    assert "freesound.org/apiv2/apply" in capsys.readouterr().err
