"""Tests for generic profile and preset validation using synthetic data."""

import json
from copy import deepcopy

from lenswright.digitize import validate_profile
from lenswright.plugin import (
    LENS_DEFAULTS,
    factory_preset,
    neutral_lens_parameters,
    validate_preset,
)
from lenswright.profile import generate_presets


def _axis(label):
    return {
        "label": label,
        "units": "synthetic",
        "calibration": {"origin": 0.0, "scale": 1.0},
    }


def _parameters():
    parameters = neutral_lens_parameters()
    parameters["distortion_on"] = 1
    parameters["vignette_on"] = 1
    return parameters


def _profile():
    return {
        "schema": "lenswright-profile",
        "version": 1,
        "id": "test_lens",
        "name": "Test lens",
        "sources": [
            {
                "document": "Synthetic chart",
                "publisher": "lenswright tests",
                "filename": "synthetic.pdf",
                "pages": [1],
            }
        ],
        "charts": {
            "distortion": {
                "origin": "sheet",
                "page": 1,
                "page_index": 0,
                "drawing_index": 0,
                "style": "solid",
                "x_axis": _axis("x"),
                "y_axis": _axis("y"),
                "points": [[0.0, 0.0], [1.0, 1.0]],
            },
            "vignetting": {
                "origin": "sheet",
                "page": 1,
                "page_index": 0,
                "x_axis": _axis("x"),
                "y_axis": _axis("y"),
                "curves": {
                    "2.0": {
                        "origin": "sheet",
                        "page": 1,
                        "page_index": 0,
                        "drawing_index": 1,
                        "style": "solid",
                        "points": [[0.0, 100.0], [1.0, 90.0]],
                    }
                },
            },
        },
        "apertures": {"2.0": {"parameters": _parameters()}},
    }


def test_synthetic_profile_is_valid():
    profile = _profile()
    assert validate_profile(profile) == []
    assert len(profile["charts"]["distortion"]["points"]) == 2
    assert set(profile["apertures"]["2.0"]["parameters"]) == set(LENS_DEFAULTS)


def test_profile_sources_do_not_retain_local_paths():
    profile = _profile()
    source = profile["sources"][0]
    assert source["filename"] == "synthetic.pdf"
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
    profile = _profile()
    paths = generate_presets(profile, tmp_path)
    assert [path.name for path in paths] == ["test_lens_f2.json"]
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
    profile = _profile()
    profile["charts"]["distortion"]["origin"] = "modelled"
    profile["charts"]["distortion"].pop("method", None)
    errors = validate_profile(profile)
    assert any("method" in error for error in errors)


def test_each_vignette_curve_needs_its_own_sheet_locator():
    profile = _profile()
    curve = profile["charts"]["vignetting"]["curves"]["2.0"]
    curve.pop("page")
    errors = validate_profile(profile)
    assert any("curves.2.0.page" in error for error in errors)
    curve.pop("origin")
    errors = validate_profile(profile)
    assert any("curves.2.0.origin" in error for error in errors)


def test_duplicate_numeric_aperture_keys_are_rejected():
    profile = _profile()
    profile["apertures"]["2"] = deepcopy(profile["apertures"]["2.0"])
    errors = validate_profile(profile)
    assert any("duplicates aperture key" in error for error in errors)


def test_non_finite_aperture_keys_are_rejected():
    profile = _profile()
    profile["apertures"]["nan"] = deepcopy(profile["apertures"]["2.0"])
    errors = validate_profile(profile)
    assert any("apertures.nan" in error for error in errors)
