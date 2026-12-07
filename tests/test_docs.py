from pathlib import Path

from vitalkit.build import discover_recipes

REPO = Path(__file__).parent.parent
ALL = discover_recipes()


def test_every_recipe_appears_in_claude_md():
    text = (REPO / "CLAUDE.md").read_text()
    for m in ALL:
        assert m.NAME in text, f"{m.NAME} missing from CLAUDE.md"


def test_every_recipe_tuning_text_appears_in_claude_md():
    text = (REPO / "CLAUDE.md").read_text()
    for m in ALL:
        opening = m.TUNING.strip().splitlines()[0]
        assert opening in text, f"{m.NAME} tuning notes missing"


def test_claude_md_documents_the_sample_requirement():
    text = (REPO / "CLAUDE.md").read_text()
    assert "sample" in text
    assert "corrupted" in text


def test_claude_md_documents_the_unit_scalings():
    text = (REPO / "CLAUDE.md").read_text()
    assert "quartic" in text.lower()
    assert "semitone" in text.lower()


def test_claude_md_has_generated_markers():
    text = (REPO / "CLAUDE.md").read_text()
    assert text.count("<!-- generated:start -->") == 1
    assert text.count("<!-- generated:end -->") == 1


def test_packs_index_lists_installed_packs_without_content():
    text = (REPO / "packs-for-inspiration.md").read_text()
    assert "Mr Bill" in text
    assert ".vital" not in text


def test_readme_warns_about_the_clobber_behaviour():
    text = (REPO / "README.md").read_text()
    assert "--force" in text


def test_spike_preset_is_gone():
    assert not (REPO / "Presets" / "SPIKE Test Pluck.vital").exists()
