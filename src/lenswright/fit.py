"""Fit datasheet curves to the plugin's actual lens-effect equations.

Two conventions are easy to confuse here:

* The distortion shader samples through an *inverse* radial map.  Its denominator
  is ``1 + k1*r^2 + k2*r^4 + k3*r^6`` in normalised coordinates.
* The vignette shader combines a raised-cosine ramp, optional natural cos^4
  falloff, mechanical falloff, cat's-eye, and edge darkening with ``max()``.
  It is not a general polynomial illuminance curve.

The fits below deliberately use only parameters supported by the inspected
plugin.  Raw datasheet points remain in the profile even when the approximation
error is large.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
from scipy.optimize import differential_evolution, least_squares

from .native_image import native_geometry

FRAME_HALF_WIDTH_MM = 18.0
FRAME_HALF_HEIGHT_MM = 12.0
FRAME_DIAGONAL_RADIUS_MM = float(np.hypot(FRAME_HALF_WIDTH_MM, FRAME_HALF_HEIGHT_MM))


def _points(points: list[list[float]]) -> np.ndarray:
    array = np.asarray(points, dtype=float)
    if array.ndim != 2 or array.shape[1] != 2 or len(array) < 3:
        raise ValueError("a curve needs at least three [x, y] points")
    if not np.all(np.isfinite(array)):
        raise ValueError("curve points must be finite")
    if np.any(np.diff(array[:, 0]) <= 0):
        raise ValueError("curve x values must increase strictly")
    return array


def _raised_cosine(value: np.ndarray) -> np.ndarray:
    value = np.clip(value, 0.0, 1.0)
    return 0.5 - np.cos(np.pi * value) * 0.5


def distortion_shader_source_radius(
    real_radius_mm: np.ndarray | float,
    coefficients: dict[str, float],
    *,
    normalisation_mm: float = FRAME_HALF_WIDTH_MM,
) -> np.ndarray:
    """Evaluate the shader's inverse radial map along a radial coordinate.

    ``real_radius_mm`` is the output/real image radius.  The returned radius is
    the source radius sampled by the shader.  This helper is also useful for
    checking a fit without a GPU.
    """
    radius = np.asarray(real_radius_mm, dtype=float)
    normalised = radius / normalisation_mm
    r2 = normalised**2
    denominator = (
        1.0
        + coefficients["k1"] * r2
        + coefficients["k2"] * r2**2
        + coefficients["k3"] * r2**3
    )
    if np.any(denominator <= 1e-8):
        raise ValueError("distortion denominator is outside the shader domain")
    return radius / denominator


def fit_distortion(
    points: list[list[float]],
    *,
    normalisation_mm: float = FRAME_HALF_WIDTH_MM,
    convention: str = "real_image_height",
    coefficient_decimals: int | None = None,
    native_image: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Fit k1/k2/k3 to a relative-distortion chart.

    ``real_image_height`` interprets the plotted x coordinate as the real
    image radius ``r_d`` and relative distortion as
    ``D = (r_d - r_i) / r_i``.  The shader output is ``r_d`` and its desired
    source radius is ``r_i = r_d / (1 + D)``.  Thus the fit target for the
    shader denominator is directly ``1 + D`` at the plotted coordinate.

    ``ideal_image_height`` is also available for sheets whose x coordinate is
    explicitly the ideal radius.  In that case the forward radius is
    ``r_d = r_i * (1 + D)`` and the inverse fit is solved at ``r_d``.

    Errors and per-point residuals are reported in millimetres: source-radius
    error for the real-image convention, and output-radius error for the
    ideal-image convention.  ``coefficient_decimals`` can round the coefficients
    before evaluating the report, ensuring that a serialized fit and its errors
    describe exactly the same parameter values. ``native_image`` selects an
    explicit native frame or image-circle normalisation instead of the default
    35 mm half-width. It does not alter the stored chart or aperture choices.
    Points outside the explicit native radial domain are excluded from the fit
    and reported in the fit metadata; no new points are interpolated.
    """
    if native_image is not None:
        if normalisation_mm != FRAME_HALF_WIDTH_MM:
            raise ValueError("native_image and an explicit normalisation_mm are mutually exclusive")
        normalisation_mm = float(
            native_geometry(native_image)["distortion_normalisation_mm"]
        )
    array = _points(points)
    if not np.isfinite(normalisation_mm) or normalisation_mm <= 0:
        raise ValueError("normalisation_mm must be finite and positive")
    if convention not in {"real_image_height", "ideal_image_height"}:
        raise ValueError("unknown distortion convention")
    source_sample_count = len(array)
    native_domain = None
    if native_image is not None:
        native_domain = float(native_geometry(native_image)["radial_domain_mm"])
        if convention == "real_image_height":
            array = array[array[:, 0] <= native_domain]
        else:
            relative = array[:, 1] / 100.0
            if np.any(1.0 + relative <= 0):
                raise ValueError("relative distortion gives a non-positive radius")
            measured = array[:, 0] * (1.0 + relative)
            array = array[measured <= native_domain]
        if len(array) < 3:
            raise ValueError("native image domain leaves fewer than three distortion points")
    x = array[:, 0]
    relative = array[:, 1] / 100.0
    if coefficient_decimals is not None and (
        isinstance(coefficient_decimals, bool)
        or not isinstance(coefficient_decimals, int)
        or coefficient_decimals < 0
    ):
        raise ValueError("coefficient_decimals must be a non-negative integer or None")

    if convention == "real_image_height":
        if np.any(1.0 + relative <= 0):
            raise ValueError("relative distortion gives a non-positive radius")
        measured = x / (1.0 + relative)
        normalised = x / normalisation_mm
        u = normalised**2
        design = np.column_stack((u, u**2, u**3))
        target = relative
        error_kind = "source_radius_mm"
    else:
        if np.any(1.0 + relative <= 0):
            raise ValueError("relative distortion gives a non-positive radius")
        measured = x * (1.0 + relative)
        normalised = measured / normalisation_mm
        u = normalised**2
        design = np.column_stack((u, u**2, u**3))
        target = relative
        error_kind = "output_radius_mm"

    coefficients, _, rank, _ = np.linalg.lstsq(design, target, rcond=None)
    if rank < 3:
        raise ValueError(
            f"distortion fit is underdetermined: design rank {rank} is less than 3"
        )
    if coefficient_decimals is not None:
        coefficients = np.round(coefficients, coefficient_decimals)

    if convention == "real_image_height":
        denominator = 1.0 + design @ coefficients
        if np.any(denominator <= 1e-8):
            raise ValueError("fitted distortion denominator is not positive")
        predicted = x / denominator
    else:
        # P(real) = D, so the forward radius is r_i * (1 + P(real)).
        predicted = x * (1.0 + design @ coefficients)
    error = predicted - measured

    result = {
        "k1": float(coefficients[0]),
        "k2": float(coefficients[1]),
        "k3": float(coefficients[2]),
    }
    report = {
        "method": "linear least squares for the shader inverse radial map",
        "convention": convention,
        "normalisation_mm": float(normalisation_mm),
        "domain_mm": [float(x[0]), float(x[-1])],
        "coefficients": result,
        "design_rank": int(rank),
        "error_kind": error_kind,
        "rmse_mm": float(np.sqrt(np.mean(error**2))),
        "max_error_mm": float(np.max(np.abs(error))),
        "edge_error_mm": float(error[-1]),
        "residuals_mm": error.tolist(),
        "measured_mm": measured.tolist(),
        "predicted_mm": predicted.tolist(),
        "sample_count": len(x),
    }
    if native_image is not None:
        report["native_image"] = native_image
        report["native_domain_mm"] = native_domain
        report["source_sample_count"] = source_sample_count
        report["excluded_sample_count"] = source_sample_count - len(array)
    return report


def vignette_transmission(
    radius_mm: np.ndarray | float,
    parameters: dict[str, float],
    *,
    focal_length_mm: float = 35.0,
    aperture: float | None = None,
    natural_falloff: bool = True,
    native_image: dict[str, Any] | None = None,
) -> np.ndarray:
    """Evaluate relative transmission for the plugin's radial E1 model.

    The datasheet's radial graph is compared along the full-frame diagonal.
    With roundness=1, the shader's superellipse coordinate is therefore
    ``sqrt(2) * radius / hypot(18, 12)``.  Natural falloff uses physical mm;
    mechanical falloff uses the shader's aperture taper.  Cat's-eye is kept at
    zero because a one-dimensional radial chart cannot determine angular
    structure. ``native_image`` replaces the 35 mm diagonal and aperture
    reference with the explicit native frame diagonal or image-circle radius.
    """
    radius = np.asarray(radius_mm, dtype=float)
    diagonal = FRAME_DIAGONAL_RADIUS_MM
    aperture_diagonal = 21.65
    if native_image is not None:
        diagonal = float(native_geometry(native_image)["vignette_diagonal_mm"])
        aperture_diagonal = diagonal
    amount = float(parameters["vignette_amount"])
    midpoint = float(parameters["vignette_midpoint"])
    softness = max(float(parameters["vignette_softness"]), 1e-3)
    mechanical = float(parameters["vignette_mechanical"])
    edge = float(parameters["vignette_edge_darkening"])
    cplen = np.sqrt(2.0) * radius / diagonal
    base = _raised_cosine((cplen - midpoint) / softness)
    mechanical_weight = mechanical * _raised_cosine((cplen - 0.3) / 0.6)
    edge_weight = edge * np.clip(cplen / np.sqrt(2.0), 0.0, 1.0) ** 2

    natural_weight = np.zeros_like(radius, dtype=float)
    aperture_scale = 1.0
    if natural_falloff and focal_length_mm > 0:
        theta = np.arctan(radius / focal_length_mm)
        natural_weight = np.clip(1.0 - np.cos(theta) ** 4, 0.0, 1.0)
        if aperture is not None and aperture > 0:
            aperture_scale = float(
                np.clip(focal_length_mm / aperture / aperture_diagonal, 0.0, 1.0)
            )
    mechanical_weight = mechanical_weight * aperture_scale
    weight = np.maximum.reduce((base, mechanical_weight, edge_weight, natural_weight))
    return 1.0 - amount * np.clip(weight, 0.0, 1.0)


def _raw_vignette_parameters(
    values: np.ndarray, aperture: float, focal_length: float
) -> dict[str, float]:
    amount, midpoint, softness, mechanical, edge = (float(value) for value in values)
    return {
        "vignette_on": 1,
        "vignette_amount": amount,
        "vignette_roundness": 1.0,
        "vignette_midpoint": midpoint,
        "vignette_softness": softness,
        "vignette_fstop": aperture if focal_length > 0 else 0.0,
        "vignette_focal_length": focal_length if focal_length > 0 else 0.0,
        "vignette_mechanical": mechanical,
        "vignette_cat_eye": 0.0,
        "vignette_edge_darkening": edge,
    }


def _vignette_parameters(values: np.ndarray, aperture: float, focal_length: float) -> dict[str, float]:
    parameters = _raw_vignette_parameters(values, aperture, focal_length)
    for key in (
        "vignette_amount",
        "vignette_midpoint",
        "vignette_softness",
        "vignette_fstop",
        "vignette_focal_length",
        "vignette_mechanical",
        "vignette_edge_darkening",
    ):
        parameters[key] = round(parameters[key], 9)
    return parameters


def fit_vignetting(
    points: list[list[float]],
    aperture: float,
    *,
    focal_length_mm: float = 35.0,
    natural_falloff: bool = True,
    global_search: bool = False,
    native_image: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Fit E1 controls to relative illuminance (100 percent = no vignetting).

    The fit uses the actual plugin ranges, including softness <= 1.  With
    ``global_search=True``, a seeded differential-evolution pass is used before
    a final least-squares polish; this is useful for the non-smooth ``max()``
    vignette model.  The default multi-start local fit is faster for tests and
    interactive use. Native metadata also limits the fit to measured points
    inside the native radial domain, without changing the stored chart.
    """
    array = _points(points)
    source_sample_count = len(array)
    native_domain = None
    if native_image is not None:
        native_domain = float(native_geometry(native_image)["radial_domain_mm"])
        array = array[array[:, 0] <= native_domain]
        if len(array) < 3:
            raise ValueError("native image domain leaves fewer than three vignetting points")
    radius = array[:, 0]
    target = array[:, 1] / 100.0
    if not math.isfinite(aperture) or aperture <= 0:
        raise ValueError("aperture must be finite and positive")
    if not math.isfinite(focal_length_mm) or focal_length_mm < 0:
        raise ValueError("focal_length_mm must be finite and non-negative")
    active_focal_length = focal_length_mm if natural_falloff else 0.0

    def residual(values: np.ndarray) -> np.ndarray:
        parameters = _raw_vignette_parameters(values, aperture, active_focal_length)
        prediction = vignette_transmission(
            radius,
            parameters,
            focal_length_mm=active_focal_length,
            aperture=aperture if natural_falloff else None,
            natural_falloff=natural_falloff,
            native_image=native_image,
        )
        return prediction - target

    bounds = [(0.0, 1.0), (0.0, 1.0), (0.001, 1.0), (0.0, 1.0), (0.0, 1.0)]
    starts = [
        [0.7, 0.0, 1.0, 0.5, 1.0],
        [0.7, 0.4, 1.0, 0.5, 1.0],
        [1.0, 0.0, 1.0, 1.0, 1.0],
        [0.5, 0.5, 0.8, 1.0, 1.0],
        [0.8, 0.2, 0.5, 0.0, 0.5],
        [0.9, 0.8, 0.9, 0.4, 0.6],
        [0.95, 0.8, 1.0, 0.4, 0.6],
        [0.99, 0.95, 0.97, 0.65, 0.53],
        [0.75, 0.35, 1.0, 0.8, 1.0],
        [0.6, 0.6, 1.0, 0.3, 0.85],
    ]
    if global_search:
        result = differential_evolution(
            lambda values: float(np.mean(residual(values) ** 2)),
            bounds,
            seed=42,
            popsize=12,
            maxiter=400,
            tol=1e-9,
            polish=True,
            workers=1,
        )
        starts.insert(0, result.x.tolist())

    lower = [bound[0] for bound in bounds]
    upper = [bound[1] for bound in bounds]
    best = None
    for start in starts:
        candidate = least_squares(
            residual,
            start,
            bounds=(lower, upper),
            max_nfev=3000,
        )
        if best is None or np.sum(candidate.fun**2) < np.sum(best.fun**2):
            best = candidate
    values = best.x
    parameters = _vignette_parameters(values, aperture, active_focal_length)
    prediction = vignette_transmission(
        radius,
        parameters,
        focal_length_mm=active_focal_length,
        aperture=aperture if natural_falloff else None,
        natural_falloff=natural_falloff,
        native_image=native_image,
    )
    error_percent = (prediction - target) * 100.0
    report = {
        "method": "bounded fit to the plugin E1 radial falloff equations",
        "coordinate_model": "full-frame diagonal; roundness=1; cat's-eye=0",
        "natural_falloff": bool(natural_falloff),
        "focal_length_mm": float(active_focal_length),
        "aperture": float(aperture),
        "domain_mm": [float(radius[0]), float(radius[-1])],
        "parameters": parameters,
        "rmse_percent": float(np.sqrt(np.mean(error_percent**2))),
        "max_error_percent": float(np.max(np.abs(error_percent))),
        "edge_measured_percent": float(array[-1, 1]),
        "edge_fitted_percent": float(prediction[-1] * 100.0),
        "residuals_percent": error_percent.tolist(),
        "measured_percent": array[:, 1].tolist(),
        "predicted_percent": (prediction * 100.0).tolist(),
        "sample_count": len(radius),
    }
    if native_image is not None:
        report["coordinate_model"] = "native image diagonal; roundness=1; cat's-eye=0"
        report["native_image"] = native_image
        report["native_domain_mm"] = native_domain
        report["source_sample_count"] = source_sample_count
        report["excluded_sample_count"] = source_sample_count - len(array)
    return report
