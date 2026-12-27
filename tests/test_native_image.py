"""Synthetic tests for explicit native-image geometry and fitting."""

import math

import numpy as np
import pytest

from lenswright.fit import (
    distortion_shader_source_radius,
    fit_distortion,
    fit_vignetting,
    vignette_transmission,
)
from lenswright.native_image import (
    native_geometry,
    native_preset_parameters,
    validate_native_image,
)


def large_frame():
    return {
        "mapping": "frame",
        "frame_width_mm": 127.0,
        "frame_height_mm": 101.6,
        "aspect_ratio": 1.25,
        "image_circle_radius_mm": None,
    }


def small_frame():
    return {
        "mapping": "frame",
        "frame_width_mm": 16.0,
        "frame_height_mm": 9.0,
        "aspect_ratio": 16.0 / 9.0,
        "image_circle_radius_mm": None,
    }


def test_frame_geometry_is_explicit_and_supports_large_and_small_formats():
    for record in (large_frame(), small_frame()):
        assert validate_native_image(record) == []
        geometry = native_geometry(record)
        expected = math.hypot(
            record["frame_width_mm"] * 0.5, record["frame_height_mm"] * 0.5
        )
        assert geometry["distortion_normalisation_mm"] == pytest.approx(expected)
        assert geometry["vignette_diagonal_mm"] == pytest.approx(expected)
        assert geometry["radial_domain_mm"] == pytest.approx(expected)
    assert native_geometry(large_frame())["distortion_normalisation_mm"] > 80.0
    assert native_geometry(small_frame())["distortion_normalisation_mm"] < 10.0


def test_image_circle_requires_and_uses_its_radius():
    record = large_frame()
    record["mapping"] = "image_circle"
    record["image_circle_radius_mm"] = 81.3
    assert validate_native_image(record) == []
    geometry = native_geometry(record)
    assert geometry["distortion_normalisation_mm"] == pytest.approx(81.3)
    assert geometry["vignette_diagonal_mm"] == pytest.approx(81.3)
    parameters = native_preset_parameters(record)
    assert parameters["lens_native_image_mapping"] == 1
    assert parameters["lens_native_image_circle_radius_mm"] == pytest.approx(81.3)

    del record["image_circle_radius_mm"]
    assert validate_native_image(record)


def test_native_metadata_rejects_inconsistent_aspect_and_unknown_fields():
    record = large_frame()
    record["aspect_ratio"] = 1.5
    assert any("aspect_ratio" in error for error in validate_native_image(record))
    record = large_frame()
    record["focal_length_mm"] = 210
    assert any("unknown native-image field" in error for error in validate_native_image(record))
    record = large_frame()
    record["mapping"] = ["frame"]
    assert any("mapping" in error for error in validate_native_image(record))


def test_distortion_fit_uses_native_normalisation_and_reports_excluded_points():
    native = large_frame()
    normalisation = native_geometry(native)["distortion_normalisation_mm"]
    expected = {"k1": 0.002, "k2": -0.0003, "k3": 0.00002}
    radii = np.array([0.0, 20.0, 40.0, 60.0, 100.0])
    u = (radii / normalisation) ** 2
    relative = expected["k1"] * u + expected["k2"] * u**2 + expected["k3"] * u**3
    points = np.column_stack((radii, relative * 100.0)).tolist()
    fit = fit_distortion(points, native_image=native)
    assert fit["coefficients"] == pytest.approx(expected, abs=1e-10)
    assert fit["source_sample_count"] == 5
    assert fit["excluded_sample_count"] == 1
    assert fit["native_domain_mm"] == pytest.approx(normalisation)
    source = distortion_shader_source_radius(
        radii[:4], fit["coefficients"], normalisation_mm=normalisation
    )
    assert source == pytest.approx(radii[:4] / (1.0 + relative[:4]), abs=1e-10)


def test_native_vignette_uses_the_native_diagonal_not_the_legacy_one():
    native = large_frame()
    diagonal = native_geometry(native)["vignette_diagonal_mm"]
    parameters = {
        "vignette_amount": 1.0,
        "vignette_midpoint": 0.0,
        "vignette_softness": 1.0,
        "vignette_mechanical": 0.0,
        "vignette_edge_darkening": 0.0,
    }
    radius = diagonal * 0.5
    native_value = vignette_transmission(
        [radius], parameters, natural_falloff=False, native_image=native
    )[0]
    legacy_value = vignette_transmission([radius], parameters, natural_falloff=False)[0]
    assert 0.0 < native_value < 1.0
    assert legacy_value == pytest.approx(0.0)


def test_vignette_fit_retains_only_the_native_measured_domain():
    native = small_frame()
    diagonal = native_geometry(native)["vignette_diagonal_mm"]
    known = {
        "vignette_amount": 0.7,
        "vignette_midpoint": 0.2,
        "vignette_softness": 0.8,
        "vignette_mechanical": 0.3,
        "vignette_edge_darkening": 0.4,
    }
    radii = np.linspace(0.0, diagonal, 8)
    transmission = vignette_transmission(
        radii, known, natural_falloff=False, native_image=native
    )
    points = np.column_stack((radii, transmission * 100.0)).tolist()
    points.append([diagonal * 2.0, 0.0])
    fit = fit_vignetting(points, 2.8, natural_falloff=False, native_image=native)
    assert fit["source_sample_count"] == 9
    assert fit["excluded_sample_count"] == 1
    assert fit["rmse_percent"] < 0.01
