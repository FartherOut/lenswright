"""Tests for generic profile and preset validation using synthetic data."""

import json
from copy import deepcopy

import pytest

from lenswright.digitize import validate_profile, validate_record
from lenswright.native_image import native_preset_parameters
from lenswright.plugin import (
    LENS_DEFAULTS,
    factory_preset,
    neutral_lens_parameters,
    validate_preset,
)
from lenswright.profile import generate_presets, preset_from_profile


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


def _family():
    first = _profile()
    first["id"] = "test_210"
    first["name"] = "Test lens 210"
    first["apertures"]["2.0"]["parameters"]["distortion_k1"] = 0.1
    first["apertures"]["2.0"]["parameters"]["vignette_focal_length"] = 210.0
    second = _profile()
    second["id"] = "test_240"
    second["name"] = "Test lens 240"
    second["apertures"]["2.0"]["parameters"]["distortion_k1"] = 0.2
    second["apertures"]["2.0"]["parameters"]["vignette_focal_length"] = 240.0
    return {
        "schema": "lenswright-family",
        "version": 1,
        "id": "test_family",
        "name": "Test family",
        "manufacturer": "Test manufacturer",
        "variants": [
            {"focal_length_mm": 240, "profile": second},
            {"focal_length_mm": 210, "profile": first},
        ],
    }


def test_family_profile_generates_focal_and_aperture_presets(tmp_path):
    family = _family()
    assert validate_record(family) == []
    paths = generate_presets(family, tmp_path)
    assert [path.name for path in paths] == [
        "test_family_f210mm_f2.json",
        "test_family_f240mm_f2.json",
    ]
    presets = [json.loads(path.read_text()) for path in paths]
    assert [preset["name"] for preset in presets] == [
        "Test family 210 mm f/2",
        "Test family 240 mm f/2",
    ]
    assert presets[0]["params"]["distortion_k1"] == 0.1
    assert presets[1]["params"]["distortion_k1"] == 0.2
    assert all(validate_preset(preset, require_all_lens=True) == [] for preset in presets)


def test_family_preset_resolves_focal_length_numerically():
    family = _family()
    preset = preset_from_profile(family, "2", focal_length="210")
    assert preset["name"] == "Test family 210 mm f/2"
    assert preset["params"]["vignette_focal_length"] == 210.0
    with pytest.raises(ValueError, match="requires a focal length"):
        preset_from_profile(family, "2")
    with pytest.raises(ValueError, match="not present"):
        preset_from_profile(family, "2", focal_length=300)


def test_family_rejects_duplicate_focal_lengths():
    family = _family()
    family["variants"][1]["focal_length_mm"] = 240
    errors = validate_record(family)
    assert any("duplicates focal length" in error for error in errors)


def test_family_requires_manufacturer_and_valid_variant_profiles():
    family = _family()
    del family["manufacturer"]
    family["variants"][0]["profile"]["charts"]["distortion"]["origin"] = "modelled"
    family["variants"][0]["profile"]["charts"]["distortion"].pop("method", None)
    errors = validate_record(family)
    assert any("manufacturer" in error for error in errors)
    assert any("variants[0].profile" in error for error in errors)


def test_single_profile_rejects_focal_length_argument(tmp_path):
    profile = _profile()
    with pytest.raises(ValueError, match="only valid for a family profile"):
        generate_presets(profile, tmp_path, focal_length=210)


def test_native_profile_presets_carry_geometry_without_changing_lens_packages():
    profile = _profile()
    profile["native_image"] = {
        "mapping": "frame",
        "frame_width_mm": 127.0,
        "frame_height_mm": 101.6,
        "aspect_ratio": 1.25,
        "image_circle_radius_mm": None,
    }
    original_parameters = deepcopy(profile["apertures"]["2.0"]["parameters"])
    preset = preset_from_profile(profile, "2")
    assert preset["params"]["lens_native_image_on"] == 1
    assert preset["params"]["lens_native_frame_width_mm"] == 127.0
    assert preset["params"]["lens_native_frame_height_mm"] == 101.6
    assert preset["params"]["lens_native_image_mapping"] == 0
    assert profile["apertures"]["2.0"]["parameters"] == original_parameters
    assert validate_preset(preset, require_all_lens=True) == []


def test_legacy_profile_resets_native_geometry_from_a_base_preset():
    native = {
        "mapping": "image_circle",
        "frame_width_mm": 127.0,
        "frame_height_mm": 101.6,
        "aspect_ratio": 1.25,
        "image_circle_radius_mm": 81.3,
    }
    base = deepcopy(factory_preset())
    base["params"].update(native_preset_parameters(native))
    preset = preset_from_profile(_profile(), "2", base=base)
    assert preset["params"]["lens_native_image_on"] == 0
    assert preset["params"]["lens_native_frame_width_mm"] == 36.0
    assert preset["params"]["lens_native_frame_height_mm"] == 24.0
    assert preset["params"]["lens_native_image_circle_radius_mm"] == 0.0
    assert preset["params"]["lens_native_image_mapping"] == 0


def test_family_variant_can_override_family_native_geometry():
    family = _family()
    family["native_image"] = {
        "mapping": "frame",
        "frame_width_mm": 127.0,
        "frame_height_mm": 101.6,
        "aspect_ratio": 1.25,
        "image_circle_radius_mm": None,
    }
    family["variants"][0]["profile"]["native_image"] = {
        "mapping": "image_circle",
        "frame_width_mm": 16.0,
        "frame_height_mm": 9.0,
        "aspect_ratio": 16.0 / 9.0,
        "image_circle_radius_mm": 9.0,
    }
    inherited = preset_from_profile(family, "2", focal_length=210)
    overridden = preset_from_profile(family, "2", focal_length=240)
    assert inherited["params"]["lens_native_frame_width_mm"] == 127.0
    assert overridden["params"]["lens_native_image_mapping"] == 1
    assert overridden["params"]["lens_native_image_circle_radius_mm"] == 9.0
