"""Packaged proof-of-concept profile and preset checks."""

import json
from copy import deepcopy
from pathlib import Path

from lenswright.digitize import load_json, validate_profile
from lenswright.plugin import LENS_DEFAULTS, factory_preset, validate_preset
from lenswright.profile import generate_presets

ROOT = Path(__file__).parents[1]
PROFILE_PATH = ROOT / "profiles" / "leica_summicron_m_35mm_f2_asph.json"


def test_leica_profile_has_trace_provenance_and_valid_presets():
    profile = load_json(PROFILE_PATH)
    assert validate_profile(profile) == []
    assert len(profile["charts"]["distortion"]["points"]) == 48
    assert profile["charts"]["distortion"]["drawing_index"] == 31
    assert profile["charts"]["vignetting"]["curves"]["2.0"]["style"] == "dashed"
    assert profile["charts"]["vignetting"]["curves"]["5.6"]["style"] == "solid"
    assert profile["lens"]["aperture_blades"] == 11
    assert profile["lens"]["chart_max_image_height_mm"] == 21.0
    assert profile["fits"]["distortion"]["max_error_mm"] < 0.01
    assert len(profile["fits"]["distortion"]["residuals_mm"]) == 48
    assert profile["fits"]["vignetting"]["2.0"]["max_error_percent"] > 1
    assert len(profile["fits"]["vignetting"]["2.0"]["residuals_percent"]) == 48
    for aperture in ("2.0", "2.8", "5.6"):
        assert len(profile["charts"]["vignetting"]["curves"][aperture]["points"]) == 48
        assert set(profile["apertures"][aperture]["parameters"]) == set(LENS_DEFAULTS)


def test_profile_sources_do_not_retain_local_paths():
    profile = load_json(PROFILE_PATH)
    source = profile["sources"][0]
    assert source["filename"] == "Summicron-M 35 mm ASPH II Technical Data_en.pdf"
    assert "path" not in source
    assert validate_profile(profile) == []

    source["path"] = "private/datasheet.pdf"
    errors = validate_profile(profile)
    assert any("local paths are not allowed" in error for error in errors)
    del source["path"]

    source["filename"] = "private/datasheet.pdf"
    errors = validate_profile(profile)
    assert any("PDF basename" in error for error in errors)


def test_generated_presets_are_complete(tmp_path):
    profile = load_json(PROFILE_PATH)
    paths = generate_presets(profile, tmp_path)
    assert [path.name for path in paths] == [
        "leica_summicron_m_35mm_f2_asph_f2.json",
        "leica_summicron_m_35mm_f2_asph_f2.8.json",
        "leica_summicron_m_35mm_f2_asph_f5.6.json",
    ]
    for path in paths:
        preset = json.loads(path.read_text())
        assert validate_preset(preset, require_all_lens=True) == []
        assert preset["params"]["film"] == factory_preset()["params"]["film"]
        assert preset["params"]["distortion_on"] == 1
        assert preset["params"]["vignette_on"] == 1
        assert preset["params"]["bokeh_on"] == 0
        assert preset["params"]["chromatic_aberration_on"] == 0
        assert preset["params"]["coma_on"] == 0
        assert preset["params"]["swirl_on"] == 0


def test_invalid_provenance_is_rejected():
    profile = load_json(PROFILE_PATH)
    profile["charts"]["distortion"]["origin"] = "modelled"
    profile["charts"]["distortion"].pop("method", None)
    errors = validate_profile(profile)
    assert any("method" in error for error in errors)


def test_each_vignette_curve_needs_its_own_sheet_locator():
    profile = load_json(PROFILE_PATH)
    curve = profile["charts"]["vignetting"]["curves"]["2.0"]
    curve.pop("page")
    errors = validate_profile(profile)
    assert any("curves.2.0.page" in error for error in errors)
    curve.pop("origin")
    errors = validate_profile(profile)
    assert any("curves.2.0.origin" in error for error in errors)


def test_duplicate_numeric_aperture_keys_are_rejected():
    profile = load_json(PROFILE_PATH)
    profile["apertures"]["2"] = deepcopy(profile["apertures"]["2.0"])
    errors = validate_profile(profile)
    assert any("duplicates aperture key" in error for error in errors)


def test_non_finite_aperture_keys_are_rejected():
    profile = load_json(PROFILE_PATH)
    profile["apertures"]["nan"] = deepcopy(profile["apertures"]["2.0"])
    errors = validate_profile(profile)
    assert any("apertures.nan" in error for error in errors)
