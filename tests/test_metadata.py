"""Tests for optional datasheet metadata and its preset boundary."""

from copy import deepcopy

from test_profile import _family, _profile

from lenswright.digitize import validate_profile, validate_record
from lenswright.metadata import resolve_metadata, validate_metadata
from lenswright.profile import preset_from_profile


def test_datasheet_metadata_is_valid_and_retained():
    profile = _profile()
    profile["manufacturer"] = "Test manufacturer"
    profile["metadata"] = {
        "applications": ["photography", "machine_vision"],
        "mount": "M42",
        "sensor_format": "35 mm full frame",
        "image_circle_diameter_mm": 43.27,
        "spectral_range_nm": {"min": 380, "max": 1100},
        "coatings": ["multi-coated"],
        "magnification": {"min": 0.1, "max": 1.0},
        "working_distance_mm": {"min": 100, "max": 200},
        "numerical_aperture": 0.5,
        "mtf": {
            "available": True,
            "spatial_frequency_unit": "lp/mm",
            "orientations": ["radial", "tangential"],
        },
        "spectral_transmission": {
            "origin": "sheet",
            "source_index": 0,
            "page": 2,
            "page_index": 1,
            "points": [[380, 0.8], [550, 0.9], [1100, 0.7]],
        },
        "optical_notes": "Synthetic optical note",
        "mechanical_notes": "Synthetic mechanical note",
        "extensions": {"manufacturer_part_number": "TEST-1"},
        "future_field": {"retained": True},
    }
    assert validate_profile(profile) == []
    assert profile["metadata"]["future_field"]["retained"] is True


def test_invalid_metadata_is_reported():
    metadata = {
        "applications": [],
        "mount": "",
        "spectral_range_nm": {"min": 1100, "max": 380},
        "working_distance_mm": {"min": -1, "max": 20},
        "magnification": {"min": 0, "max": 0},
        "numerical_aperture": -0.5,
        "mtf": {"available": "yes"},
        "spectral_transmission": {
            "origin": "modelled",
            "points": [[550, 0.9], [550, 0.8]],
        },
        "extensions": [],
    }
    errors = validate_metadata(metadata)
    joined = "\n".join(errors)
    assert "applications" in joined
    assert "mount" in joined
    assert "spectral_range_nm.max" in joined
    assert "working_distance_mm.min" in joined
    assert "magnification.max" in joined
    assert "numerical_aperture" in joined
    assert "mtf.available" in joined
    assert "method" in joined
    assert "wavelength" in joined
    assert "extensions" in joined


def test_metadata_does_not_change_generated_preset():
    profile = _profile()
    baseline = preset_from_profile(profile, "2")
    profile["metadata"] = {
        "applications": ["photography"],
        "mount": "M42",
        "spectral_range_nm": {"min": 380, "max": 1100},
    }
    with_metadata = preset_from_profile(profile, "2")
    assert with_metadata == baseline
    assert "metadata" not in with_metadata
    assert "metadata" not in with_metadata["params"]


def test_family_metadata_is_validated_and_resolved_without_mutation():
    family = _family()
    family["metadata"] = {
        "applications": ["machine_vision"],
        "mount": "C",
        "spectral_range_nm": {"min": 400, "max": 1000},
    }
    variant = family["variants"][0]["profile"]
    variant["metadata"] = {
        "mount": "M42",
        "coatings": ["multi-coated"],
    }
    assert validate_record(family) == []
    resolved = resolve_metadata(family, variant)
    assert resolved["applications"] == ["machine_vision"]
    assert resolved["mount"] == "M42"
    assert resolved["coatings"] == ["multi-coated"]
    assert family["metadata"]["mount"] == "C"
    assert variant["metadata"]["mount"] == "M42"
    resolved["applications"].append("photography")
    assert family["metadata"]["applications"] == ["machine_vision"]


def test_single_profile_manufacturer_must_be_non_empty_when_present():
    profile = _profile()
    profile["manufacturer"] = ""
    assert any("manufacturer" in error for error in validate_profile(profile))
    profile["manufacturer"] = 42
    assert any("manufacturer" in error for error in validate_profile(profile))


def test_metadata_validation_does_not_mutate_input():
    metadata = {"applications": ["photography"], "mount": "M42"}
    original = deepcopy(metadata)
    assert validate_metadata(metadata) == []
    assert metadata == original
