"""Tests for complete lens-effect parameter packages in profiles."""

from lenswright.parameters import (
    LENS_DEFAULTS,
    neutral_lens_parameters,
    validate_parameters,
)


def test_neutral_package_is_complete_and_valid():
    parameters = neutral_lens_parameters()
    assert set(parameters) == set(LENS_DEFAULTS)
    assert validate_parameters(parameters, require_all=True) == []


def test_integer_fields_reject_json_float_spelling():
    parameters = neutral_lens_parameters()
    parameters["distortion_on"] = 1.0
    errors = validate_parameters(parameters, require_all=True)
    assert any("distortion_on" in error and "integer" in error for error in errors)


def test_missing_unknown_and_out_of_range_fields_are_rejected():
    parameters = neutral_lens_parameters()
    del parameters["vignette_on"]
    parameters["unknown_field"] = 1
    parameters["distortion_k1"] = 11.0
    errors = validate_parameters(parameters, require_all=True)
    assert any("vignette_on" in error and "missing" in error for error in errors)
    assert any("unknown_field" in error for error in errors)
    assert any("distortion_k1" in error and "above maximum" in error for error in errors)
