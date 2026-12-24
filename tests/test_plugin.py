"""Tests for the packaged spektrafilm preset contract."""

import pytest

from lenswright.plugin import (
    LENS_DEFAULTS,
    factory_preset,
    make_preset,
    neutral_lens_parameters,
    resolve_aperture,
    validate_preset,
)


def test_factory_preset_is_complete_and_valid():
    preset = factory_preset()
    assert preset["format"] == "spektrafilm-preset"
    assert preset["version"] == 1
    assert validate_preset(preset, require_all_lens=True) == []
    assert all(key in preset["params"] for key in LENS_DEFAULTS)


def test_preset_overlay_does_not_inherit_previous_lens_values():
    profile = {
        "id": "test_lens",
        "name": "Test lens",
        "apertures": {"2.0": {"parameters": neutral_lens_parameters()}},
    }
    preset = make_preset(profile, 2)
    assert preset["params"]["film"] == factory_preset()["params"]["film"]
    assert preset["params"]["distortion_on"] == 0
    assert preset["params"]["bokeh_on"] == 0
    assert preset["name"] == "Test lens f/2.0"
    assert resolve_aperture(profile["apertures"], "2") == "2.0"


def test_integer_fields_reject_json_float_spelling():
    parameters = neutral_lens_parameters()
    parameters["distortion_on"] = 1.0
    profile = {
        "id": "test_lens",
        "name": "Test lens",
        "apertures": {"2.0": {"parameters": parameters}},
    }
    with pytest.raises(ValueError, match="must be an integer"):
        make_preset(profile, "2.0")
