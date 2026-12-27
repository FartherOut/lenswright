"""Optional datasheet metadata for lens profiles.

Metadata is descriptive research information. It is validated and retained with
the source profile, but it is never converted into plug-in parameters or presets.
Unknown keys are retained as extension data so new datasheet fields can be added
without changing the rendering contract.
"""

from __future__ import annotations

import math
from copy import deepcopy
from typing import Any


def _number(value: Any) -> bool:
    return not isinstance(value, bool) and isinstance(value, (int, float)) and math.isfinite(value)


def _text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _string_list(value: Any, where: str) -> list[str]:
    if not isinstance(value, list) or not value:
        return [f"{where}: must be a non-empty list of strings"]
    errors = []
    seen = set()
    for index, item in enumerate(value):
        item_where = f"{where}[{index}]"
        if not _text(item):
            errors.append(f"{item_where}: must be a non-empty string")
            continue
        normalized = item.casefold()
        if normalized in seen:
            errors.append(f"{item_where}: duplicates {item!r}")
        seen.add(normalized)
    return errors


def _range(
    value: Any,
    where: str,
    *,
    allow_zero_minimum: bool = False,
    strict: bool = False,
) -> list[str]:
    if not isinstance(value, dict):
        return [f"{where}: must be an object with min and max"]
    errors = []
    minimum = value.get("min")
    maximum = value.get("max")
    for label, item in (("min", minimum), ("max", maximum)):
        if not _number(item):
            errors.append(f"{where}.{label}: must be a finite number")
    if not _number(minimum) or not _number(maximum):
        return errors
    if minimum < 0 or (minimum == 0 and not allow_zero_minimum):
        requirement = "non-negative" if allow_zero_minimum else "positive"
        errors.append(f"{where}.min: must be {requirement}")
    if maximum <= 0:
        errors.append(f"{where}.max: must be positive")
    if maximum < minimum or (strict and maximum == minimum):
        requirement = "greater than min" if strict else "greater than or equal to min"
        errors.append(f"{where}.max: must be {requirement}")
    return errors


def _validate_mtf(value: Any, where: str) -> list[str]:
    if not isinstance(value, dict):
        return [f"{where}: must be an object"]
    errors = []
    if "available" in value and not isinstance(value["available"], bool):
        errors.append(f"{where}.available: must be a boolean")
    for key in ("spatial_frequency_unit", "notes"):
        if key in value and not _text(value[key]):
            errors.append(f"{where}.{key}: must be a non-empty string")
    if "orientations" in value:
        errors.extend(_string_list(value["orientations"], f"{where}.orientations"))
    return errors


def _validate_spectral_transmission(value: Any, where: str) -> list[str]:
    if not isinstance(value, dict):
        return [f"{where}: must be an object"]
    errors = []
    origin = value.get("origin")
    if origin is not None and origin not in {"sheet", "modelled"}:
        errors.append(f"{where}.origin: must be 'sheet' or 'modelled'")
    if origin == "modelled" and not _text(value.get("method")):
        errors.append(f"{where}.method: modelled data must explain the inference")
    for key in ("method", "notes"):
        if key in value and not _text(value[key]):
            errors.append(f"{where}.{key}: must be a non-empty string")
    for key, minimum in (("source_index", 0), ("page_index", 0), ("page", 1)):
        if key in value:
            item = value[key]
            if isinstance(item, bool) or not isinstance(item, int) or item < minimum:
                errors.append(f"{where}.{key}: must be an integer of at least {minimum}")
    if "points" not in value:
        return errors
    points = value["points"]
    if not isinstance(points, list) or len(points) < 2:
        errors.append(f"{where}.points: need at least two [wavelength, transmission] pairs")
        return errors
    previous_wavelength = None
    for index, point in enumerate(points):
        point_where = f"{where}.points[{index}]"
        if not isinstance(point, (list, tuple)) or len(point) != 2:
            errors.append(f"{point_where}: must be a [wavelength, transmission] pair")
            continue
        wavelength, transmission = point
        if not _number(wavelength) or wavelength <= 0:
            errors.append(f"{point_where}.wavelength: must be a positive finite number")
        if not _number(transmission) or not 0 <= transmission <= 1:
            errors.append(f"{point_where}.transmission: must be between 0 and 1")
        if _number(wavelength):
            if previous_wavelength is not None and wavelength <= previous_wavelength:
                errors.append(f"{point_where}.wavelength: must increase strictly")
            previous_wavelength = wavelength
    return errors


def validate_metadata(value: Any, *, where: str = "metadata") -> list[str]:
    """Validate optional descriptive metadata without interpreting it as optics."""
    if not isinstance(value, dict):
        return [f"{where}: must be an object"]
    errors = []
    if "applications" in value:
        errors.extend(_string_list(value["applications"], f"{where}.applications"))
    if "coatings" in value:
        errors.extend(_string_list(value["coatings"], f"{where}.coatings"))
    for key in ("mount", "sensor_format", "optical_notes", "mechanical_notes", "notes"):
        if key in value and not _text(value[key]):
            errors.append(f"{where}.{key}: must be a non-empty string")
    for key in ("image_circle_diameter_mm", "numerical_aperture"):
        if key in value and (not _number(value[key]) or value[key] <= 0):
            errors.append(f"{where}.{key}: must be a positive finite number")
    if "spectral_range_nm" in value:
        errors.extend(_range(value["spectral_range_nm"], f"{where}.spectral_range_nm", strict=True))
    if "working_distance_mm" in value:
        errors.extend(_range(value["working_distance_mm"], f"{where}.working_distance_mm"))
    if "magnification" in value:
        errors.extend(
            _range(
                value["magnification"],
                f"{where}.magnification",
                allow_zero_minimum=True,
            )
        )
    if "mtf" in value:
        errors.extend(_validate_mtf(value["mtf"], f"{where}.mtf"))
    if "spectral_transmission" in value:
        errors.extend(
            _validate_spectral_transmission(
                value["spectral_transmission"], f"{where}.spectral_transmission"
            )
        )
    if "extensions" in value and not isinstance(value["extensions"], dict):
        errors.append(f"{where}.extensions: must be an object")
    # Other keys are intentional extension metadata. They remain in the JSON
    # record but have no rendering meaning until a consumer defines one.
    return errors


def resolve_metadata(
    profile: dict[str, Any], variant_profile: dict[str, Any] | None = None
) -> dict[str, Any]:
    """Return family metadata overlaid with optional variant metadata.

    The merge is deliberately shallow: a variant field replaces the corresponding
    family field, while unrelated family fields are retained. The input records
    are never modified.
    """
    if not isinstance(profile, dict):
        raise TypeError("profile must be a JSON object")
    result: dict[str, Any] = {}
    for record in (profile, variant_profile):
        if record is None:
            continue
        if not isinstance(record, dict):
            raise TypeError("variant profile must be a JSON object")
        metadata = record.get("metadata")
        if isinstance(metadata, dict):
            result.update(deepcopy(metadata))
    return result
