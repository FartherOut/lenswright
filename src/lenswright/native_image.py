"""Explicit native-image geometry for lens effect coordinate mapping.

A lens profile can describe the image format for which its charts were measured.
The plug-in normally uses a 36 x 24 mm world; native metadata maps a different
frame, or a circular image circle, onto that world instead of silently taking a
35 mm centre crop.  This module is deliberately pure standard library so profile
validation and preset generation do not need the numerical fitting stack.
"""

from __future__ import annotations

import math
from typing import Any

DEFAULT_FRAME_WIDTH_MM = 36.0
DEFAULT_FRAME_HEIGHT_MM = 24.0
DEFAULT_ASPECT_RATIO = DEFAULT_FRAME_WIDTH_MM / DEFAULT_FRAME_HEIGHT_MM
FRAME_MAPPING = "frame"
IMAGE_CIRCLE_MAPPING = "image_circle"
MAPPINGS = {FRAME_MAPPING, IMAGE_CIRCLE_MAPPING}

NATIVE_IMAGE_ON = "lens_native_image_on"
NATIVE_FRAME_WIDTH = "lens_native_frame_width_mm"
NATIVE_FRAME_HEIGHT = "lens_native_frame_height_mm"
NATIVE_IMAGE_CIRCLE = "lens_native_image_circle_radius_mm"
NATIVE_IMAGE_MAPPING = "lens_native_image_mapping"
NATIVE_PRESET_FIELDS = (
    NATIVE_IMAGE_ON,
    NATIVE_FRAME_WIDTH,
    NATIVE_FRAME_HEIGHT,
    NATIVE_IMAGE_CIRCLE,
    NATIVE_IMAGE_MAPPING,
)


def _positive_number(value: Any) -> bool:
    return (
        not isinstance(value, bool)
        and isinstance(value, (int, float))
        and math.isfinite(value)
        and value > 0
    )


def validate_native_image(value: Any, *, where: str = "native_image") -> list[str]:
    """Validate explicit frame, aspect-ratio and optional image-circle metadata."""
    if not isinstance(value, dict):
        return [f"{where}: must be a JSON object"]
    errors: list[str] = []
    mapping = value.get("mapping")
    if not isinstance(mapping, str) or mapping not in MAPPINGS:
        errors.append(f"{where}.mapping: must be 'frame' or 'image_circle'")
    width = value.get("frame_width_mm")
    height = value.get("frame_height_mm")
    aspect = value.get("aspect_ratio")
    for key, item in (
        ("frame_width_mm", width),
        ("frame_height_mm", height),
        ("aspect_ratio", aspect),
    ):
        if not _positive_number(item):
            errors.append(f"{where}.{key}: must be a finite positive number")
    if (
        _positive_number(width)
        and _positive_number(height)
        and _positive_number(aspect)
        and not math.isclose(aspect, width / height, rel_tol=1e-6, abs_tol=1e-6)
    ):
        errors.append(f"{where}.aspect_ratio: must equal frame width / height")
    circle = value.get("image_circle_radius_mm")
    if circle is not None and not _positive_number(circle):
        errors.append(f"{where}.image_circle_radius_mm: must be null or a finite positive number")
    if mapping == IMAGE_CIRCLE_MAPPING and not _positive_number(circle):
        errors.append(f"{where}.image_circle_radius_mm: required for image_circle mapping")
    for key in value:
        if key not in {
            "mapping",
            "frame_width_mm",
            "frame_height_mm",
            "aspect_ratio",
            "image_circle_radius_mm",
            "note",
        }:
            errors.append(f"{where}.{key}: unknown native-image field")
    if "note" in value and (not isinstance(value["note"], str) or not value["note"].strip()):
        errors.append(f"{where}.note: must be a non-empty string when present")
    return errors


def native_geometry(value: dict[str, Any]) -> dict[str, float | str | None]:
    """Return the two normalisations used by the distortion and vignette fits.

    Native distortion and vignetting use a uniform radial map from the native
    frame diagonal (or image-circle radius) to the output diagonal.  The
    legacy path without metadata retains its long-half-width distortion
    normalisation and 35 mm vignette coordinates.
    """
    errors = validate_native_image(value)
    if errors:
        raise ValueError("invalid native image: " + "; ".join(errors))
    width = float(value["frame_width_mm"])
    height = float(value["frame_height_mm"])
    mapping = str(value["mapping"])
    circle = value.get("image_circle_radius_mm")
    if mapping == IMAGE_CIRCLE_MAPPING:
        radius = float(circle)
        distortion = radius
        diagonal = radius
    else:
        # Native coordinates use a uniform radial map: the native frame
        # diagonal maps to the output diagonal.  The legacy path instead keeps
        # its historical long-half-width distortion normalisation.
        diagonal = math.hypot(width * 0.5, height * 0.5)
        distortion = diagonal
    return {
        "mapping": mapping,
        "frame_width_mm": width,
        "frame_height_mm": height,
        "aspect_ratio": width / height,
        "image_circle_radius_mm": None if circle is None else float(circle),
        "frame_long_half_mm": max(width, height) * 0.5,
        "frame_diagonal_mm": math.hypot(width * 0.5, height * 0.5),
        "distortion_normalisation_mm": distortion,
        "vignette_diagonal_mm": diagonal,
        # A radial chart can only constrain the part of the native image that
        # exists.  This is a domain hint for fit drivers, not a reason to infer
        # a format from a focal length or to discard the stored chart points.
        "radial_domain_mm": diagonal if mapping == IMAGE_CIRCLE_MAPPING else math.hypot(width * 0.5, height * 0.5),
    }


def native_preset_parameters(value: dict[str, Any]) -> dict[str, int | float]:
    """Return optional version-1 preset fields for one native profile."""
    geometry = native_geometry(value)
    circle = geometry["image_circle_radius_mm"]
    return {
        NATIVE_IMAGE_ON: 1,
        NATIVE_FRAME_WIDTH: geometry["frame_width_mm"],
        NATIVE_FRAME_HEIGHT: geometry["frame_height_mm"],
        NATIVE_IMAGE_CIRCLE: 0.0 if circle is None else circle,
        NATIVE_IMAGE_MAPPING: 1 if geometry["mapping"] == IMAGE_CIRCLE_MAPPING else 0,
    }


def default_native_preset_parameters() -> dict[str, int | float]:
    """Return the legacy 35 mm defaults used by old presets and records."""
    return {
        NATIVE_IMAGE_ON: 0,
        NATIVE_FRAME_WIDTH: DEFAULT_FRAME_WIDTH_MM,
        NATIVE_FRAME_HEIGHT: DEFAULT_FRAME_HEIGHT_MM,
        NATIVE_IMAGE_CIRCLE: 0.0,
        NATIVE_IMAGE_MAPPING: 0,
    }


def validate_native_preset_parameters(
    parameters: dict[str, Any], *, where: str = "params"
) -> list[str]:
    """Validate native fields when a preset contains any of them.

    A preset with none of the fields is an old, valid 35 mm preset.  Once one
    native field is present, the complete optional group is required so a
    hand-edited preset cannot silently select a partial coordinate mapping.
    """
    present = [key for key in NATIVE_PRESET_FIELDS if key in parameters]
    if not present:
        return []
    errors: list[str] = []
    for key in NATIVE_PRESET_FIELDS:
        if key not in parameters:
            errors.append(f"{where}.{key}: required with native-image metadata")
    if errors:
        return errors
    on = parameters[NATIVE_IMAGE_ON]
    mapping = parameters[NATIVE_IMAGE_MAPPING]
    if isinstance(on, bool) or not isinstance(on, int) or on not in (0, 1):
        errors.append(f"{where}.{NATIVE_IMAGE_ON}: must be integer 0 or 1")
    if isinstance(mapping, bool) or not isinstance(mapping, int) or mapping not in (0, 1):
        errors.append(f"{where}.{NATIVE_IMAGE_MAPPING}: must be integer 0 or 1")
    for key in (NATIVE_FRAME_WIDTH, NATIVE_FRAME_HEIGHT):
        item = parameters[key]
        if not _positive_number(item):
            errors.append(f"{where}.{key}: must be a finite positive number")
    circle = parameters[NATIVE_IMAGE_CIRCLE]
    if (
        isinstance(circle, bool)
        or not isinstance(circle, (int, float))
        or not math.isfinite(circle)
        or circle < 0
    ):
        errors.append(f"{where}.{NATIVE_IMAGE_CIRCLE}: must be a finite non-negative number")
    if on == 1 and mapping == 1 and not _positive_number(circle):
        errors.append(f"{where}.{NATIVE_IMAGE_CIRCLE}: required for image_circle mapping")
    return errors
