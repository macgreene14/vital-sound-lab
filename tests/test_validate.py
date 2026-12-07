import glob
import json
import os

from tests.helpers import minimal_preset
from vitalkit.validate import validate


def test_missing_sample_is_an_error():
    p = minimal_preset()
    del p["settings"]["sample"]
    errs, _ = validate(p)
    assert any("sample" in e for e in errs)


def test_missing_lfos_is_an_error():
    p = minimal_preset()
    del p["settings"]["lfos"]
    errs, _ = validate(p)
    assert any("lfos" in e for e in errs)


def test_unknown_param_name_is_reported():
    p = minimal_preset()
    p["settings"]["filter_1_cuttoff"] = 60.0
    errs, warns = validate(p)
    assert any("cuttoff" in m for m in errs + warns)


def test_invalid_mod_source_is_an_error():
    p = minimal_preset()
    p["settings"]["modulations"][0] = {
        "source": "env_9",
        "destination": "filter_1_cutoff",
    }
    errs, _ = validate(p)
    assert any("env_9" in e for e in errs)


def test_invalid_mod_destination_is_an_error():
    p = minimal_preset()
    p["settings"]["modulations"][0] = {
        "source": "env_2",
        "destination": "filter_1_cutof",
    }
    errs, _ = validate(p)
    assert any("filter_1_cutof" in e for e in errs)


def test_valid_mod_routing_is_accepted():
    p = minimal_preset(mods=[("env_2", "filter_1_cutoff", 0.5)])
    assert validate(p)[0] == []


def test_truncated_wave_data_is_an_error():
    p = minimal_preset()
    kf = p["settings"]["wavetables"][0]["groups"][0]["components"][0]["keyframes"][0]
    kf["wave_data"] = kf["wave_data"][:100]
    errs, _ = validate(p)
    assert any("wave_data" in e for e in errs)


def test_sample_payload_length_mismatch_is_an_error():
    p = minimal_preset()
    p["settings"]["sample"]["length"] = 99999
    errs, _ = validate(p)
    assert any("sample" in e for e in errs)


def test_minimal_preset_is_valid():
    assert validate(minimal_preset())[0] == []


def test_all_installed_factory_presets_pass():
    pattern = os.path.expanduser("~/Music/Vital/*/Presets/**/*.vital")
    files = [f for f in glob.glob(pattern, recursive=True) if "/Macgreene/" not in f]
    assert len(files) >= 70, f"expected the installed packs, found {len(files)}"
    for f in files:
        errs, _ = validate(json.load(open(f)))
        assert errs == [], f"{f}: {errs}"
