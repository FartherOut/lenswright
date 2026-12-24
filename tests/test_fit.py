"""Numerical tests for the plugin-equation fits."""

import numpy as np
import pytest

from lenswright.fit import (
    FRAME_DIAGONAL_RADIUS_MM,
    distortion_shader_source_radius,
    fit_distortion,
    fit_vignetting,
    vignette_transmission,
)


def test_distortion_fit_recovers_inverse_coefficients():
    expected = {"k1": -0.004, "k2": 0.007, "k3": -0.0002}
    real = np.linspace(0, 21, 30)
    u = (real / 18.0) ** 2
    relative = expected["k1"] * u + expected["k2"] * u**2 + expected["k3"] * u**3
    points = np.column_stack((real, relative * 100)).tolist()
    fit = fit_distortion(points)
    assert fit["coefficients"] == pytest.approx(expected, abs=1e-10)
    assert fit["rmse_mm"] == pytest.approx(0, abs=1e-10)
    source = distortion_shader_source_radius(real, fit["coefficients"])
    assert source == pytest.approx(real / (1 + relative), abs=1e-10)


def test_ideal_image_height_fit_uses_forward_radius_consistently():
    expected = {"k1": -0.003, "k2": 0.005, "k3": -0.0001}
    ideal = np.linspace(0, 21, 30)
    # Generate the chart in the ideal-radius convention, then refit it.
    real = ideal.copy()
    for _ in range(8):
        u = (real / 18.0) ** 2
        relative = expected["k1"] * u + expected["k2"] * u**2 + expected["k3"] * u**3
        real = ideal * (1 + relative)
    points = np.column_stack((ideal, relative * 100)).tolist()
    fit = fit_distortion(points, convention="ideal_image_height")
    assert fit["coefficients"] == pytest.approx(expected, abs=1e-8)
    assert fit["rmse_mm"] == pytest.approx(0, abs=1e-8)
    assert len(fit["residuals_mm"]) == len(points)


def test_distortion_fit_rejects_underdetermined_design():
    with pytest.raises(ValueError, match="underdetermined"):
        fit_distortion([[0, 0], [1, 0], [2, 0]])


def test_vignette_transmission_has_neutral_centre():
    parameters = {
        "vignette_amount": 1.0,
        "vignette_midpoint": 0.0,
        "vignette_softness": 1.0,
        "vignette_mechanical": 0.0,
        "vignette_edge_darkening": 0.0,
    }
    transmission = vignette_transmission(
        np.array([0.0, 0.5 * FRAME_DIAGONAL_RADIUS_MM / np.sqrt(2)]),
        parameters,
        natural_falloff=False,
    )
    assert transmission == pytest.approx([1.0, 0.5])


def test_vignette_fit_stays_in_plugin_ranges():
    radius = np.linspace(0, 21, 20)
    known = {
        "vignette_amount": 0.7,
        "vignette_midpoint": 0.2,
        "vignette_softness": 0.8,
        "vignette_mechanical": 0.3,
        "vignette_edge_darkening": 0.4,
    }
    transmission = vignette_transmission(
        radius, known, natural_falloff=False
    )
    points = np.column_stack((radius, transmission * 100)).tolist()
    fit = fit_vignetting(points, 2.8, natural_falloff=False)
    parameters = fit["parameters"]
    assert 0 <= parameters["vignette_amount"] <= 1
    assert 0 <= parameters["vignette_midpoint"] <= 1
    assert 0.001 <= parameters["vignette_softness"] <= 1
    assert 0 <= parameters["vignette_mechanical"] <= 1
    assert 0 <= parameters["vignette_edge_darkening"] <= 1
    assert fit["rmse_percent"] < 0.01
    assert len(fit["residuals_percent"]) == len(points)
    assert len(fit["predicted_percent"]) == len(points)
