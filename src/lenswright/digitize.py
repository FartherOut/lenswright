"""Lens-record structure and provenance validation.

Lens profiles store measured charts and complete lens-effect parameter packages.
A chart marked ``origin: sheet`` must identify its page, drawing, and axis calibration.
A modelled chart must say what was inferred; lenswright never silently labels an
inferred curve as a manufacturer measurement.
"""

from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any

from .metadata import validate_metadata
from .native_image import validate_native_image
from .parameters import validate_parameters

PROFILE_SCHEMA = "lenswright-profile"
PROFILE_VERSION = 1
FAMILY_SCHEMA = "lenswright-family"
FAMILY_VERSION = 1
ID_PATTERN = re.compile(r"^[a-z0-9_]+$")
ORIGINS = {"sheet", "modelled"}


def validate_points(points: Any, where: str) -> list[str]:
    """Validate a strictly x-increasing list of finite [x, y] pairs."""
    if not isinstance(points, list) or len(points) < 2:
        return [f"{where}: need at least two [x, y] points"]
    errors = []
    previous_x = None
    for index, point in enumerate(points):
        if not isinstance(point, (list, tuple)) or len(point) != 2:
            errors.append(f"{where}[{index}]: must be an [x, y] pair")
            continue
        x, y = point
        if (
            isinstance(x, bool)
            or isinstance(y, bool)
            or not isinstance(x, (int, float))
            or not isinstance(y, (int, float))
            or not math.isfinite(x)
            or not math.isfinite(y)
        ):
            errors.append(f"{where}[{index}]: x and y must be finite numbers")
            continue
        if previous_x is not None and x <= previous_x:
            errors.append(f"{where}[{index}]: x must increase strictly")
        previous_x = x
    return errors


def _validate_calibration(calibration: Any, where: str) -> list[str]:
    if not isinstance(calibration, dict):
        return [f"{where}: must be an object with origin and scale"]
    errors = []
    for key in ("origin", "scale"):
        value = calibration.get(key)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            errors.append(f"{where}.{key}: must be a finite number")
    if calibration.get("scale") == 0:
        errors.append(f"{where}.scale: must be non-zero")
    return errors


def _validate_axis(axis: Any, where: str) -> list[str]:
    if not isinstance(axis, dict):
        return [f"{where}: must be an object"]
    errors = []
    if not isinstance(axis.get("label"), str) or not axis["label"].strip():
        errors.append(f"{where}.label: must be a non-empty string")
    errors.extend(_validate_calibration(axis.get("calibration"), f"{where}.calibration"))
    return errors


def _validate_aperture_key(
    aperture: Any, where: str, seen: dict[float, Any]
) -> list[str]:
    """Validate an aperture key and reject numerically duplicate entries."""
    errors = []
    if isinstance(aperture, bool):
        return [f"{where}: aperture key must be numeric, not boolean"]
    try:
        value = float(aperture)
    except (TypeError, ValueError):
        return [f"{where}: aperture key must be numeric"]
    if not math.isfinite(value) or value <= 0:
        errors.append(f"{where}: aperture must be finite and positive")
        return errors
    if value in seen:
        errors.append(f"{where}: duplicates aperture key {seen[value]!r}")
    else:
        seen[value] = aperture
    return errors


def _validate_source(source: Any, where: str) -> list[str]:
    if not isinstance(source, dict):
        return [f"{where}: must be an object"]
    errors = []
    for key in ("document", "publisher", "filename"):
        if not isinstance(source.get(key), str) or not source[key].strip():
            errors.append(f"{where}.{key}: must be a non-empty string")
    for key in source:
        normalized = key.lower()
        if (
            "path" in normalized
            or "directory" in normalized
            or normalized in {"dir", "source_dir"}
        ):
            errors.append(f"{where}.{key}: local paths are not allowed; use filename")
    filename = source.get("filename")
    if isinstance(filename, str) and (
        filename in {".", ".."} or "/" in filename or "\\" in filename
    ):
        errors.append(f"{where}.filename: must be a PDF basename, not a path")
    pages = source.get("pages")
    if not isinstance(pages, list) or not pages:
        errors.append(f"{where}.pages: must be a non-empty list of 1-based pages")
    else:
        for index, page in enumerate(pages):
            if isinstance(page, bool) or not isinstance(page, int) or page < 1:
                errors.append(f"{where}.pages[{index}]: must be a positive integer")
    return errors


def _validate_chart(chart: Any, where: str, *, require_drawing: bool = True) -> list[str]:
    if not isinstance(chart, dict):
        return [f"{where}: must be an object"]
    errors = []
    origin = chart.get("origin")
    if origin not in ORIGINS:
        errors.append(f"{where}.origin: must be one of {sorted(ORIGINS)}")
    elif origin == "modelled" and not str(chart.get("method", "")).strip():
        errors.append(f"{where}.method: modelled data must explain the inference")
    if origin == "sheet":
        keys = ("page_index", "drawing_index") if require_drawing else ("page_index",)
        for key in keys:
            value = chart.get(key)
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                errors.append(f"{where}.{key}: must be a non-negative integer")
        page = chart.get("page")
        if isinstance(page, bool) or not isinstance(page, int) or page < 1:
            errors.append(f"{where}.page: must be a positive 1-based page number")
        if require_drawing and chart.get("style") not in {"solid", "dashed"}:
            errors.append(f"{where}.style: must be 'solid' or 'dashed'")
    errors.extend(_validate_axis(chart.get("x_axis"), f"{where}.x_axis"))
    errors.extend(_validate_axis(chart.get("y_axis"), f"{where}.y_axis"))
    return errors


def _validate_curve(chart: dict[str, Any], curve: Any, where: str) -> list[str]:
    """Validate provenance for one aperture curve, including its own locator."""
    if not isinstance(curve, dict):
        return [f"{where}: must be an object"]
    errors = []
    origin = curve.get("origin")
    if origin not in ORIGINS:
        errors.append(f"{where}.origin: must be one of {sorted(ORIGINS)}")
    elif origin == "modelled" and not str(curve.get("method", "")).strip():
        errors.append(f"{where}.method: modelled data must explain the inference")
    if origin == "sheet":
        for key in ("page", "page_index", "drawing_index"):
            value = curve.get(key)
            minimum = 1 if key == "page" else 0
            if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
                requirement = "positive 1-based" if key == "page" else "non-negative"
                errors.append(f"{where}.{key}: must be a {requirement} integer")
        if chart.get("origin") == "sheet":
            for key in ("page", "page_index"):
                if curve.get(key) != chart.get(key):
                    errors.append(f"{where}.{key}: must match the parent chart locator")
            if (
                isinstance(curve.get("page"), int)
                and isinstance(curve.get("page_index"), int)
                and curve["page"] != curve["page_index"] + 1
            ):
                errors.append(f"{where}: page and page_index must differ by one")
    style = curve.get("style")
    if (origin == "sheet" or style is not None) and style not in {"solid", "dashed"}:
        errors.append(f"{where}.style: must be 'solid' or 'dashed'")
    for axis_name in ("x_axis", "y_axis"):
        if axis_name in curve:
            errors.extend(_validate_axis(curve[axis_name], f"{where}.{axis_name}"))
    return errors


def validate_profile(record: dict[str, Any], *, require_apertures: bool = True) -> list[str]:
    """Validate a lenswright profile and, optionally, its complete apertures."""
    if not isinstance(record, dict):
        return ["profile must be a JSON object"]
    errors = []
    if record.get("schema") != PROFILE_SCHEMA:
        errors.append(f"schema must be {PROFILE_SCHEMA!r}")
    if record.get("version") != PROFILE_VERSION:
        errors.append(f"version must be {PROFILE_VERSION}")
    lens_id = record.get("id")
    if not isinstance(lens_id, str) or not ID_PATTERN.fullmatch(lens_id):
        errors.append("id: must be a non-empty lowercase slug ([a-z0-9_]+)")
    if not isinstance(record.get("name"), str) or not record["name"].strip():
        errors.append("name: must be a non-empty string")
    if "manufacturer" in record and (
        not isinstance(record["manufacturer"], str) or not record["manufacturer"].strip()
    ):
        errors.append("manufacturer: must be a non-empty string")
    if "metadata" in record:
        errors.extend(validate_metadata(record["metadata"]))
    sources = record.get("sources")
    if not isinstance(sources, list) or not sources:
        errors.append("sources: must be a non-empty list")
    else:
        for index, source in enumerate(sources):
            errors.extend(_validate_source(source, f"sources[{index}]"))
    if "native_image" in record:
        errors.extend(validate_native_image(record["native_image"]))

    charts = record.get("charts")
    if not isinstance(charts, dict):
        errors.append("charts: must be an object")
        charts = {}
    for name in ("distortion", "vignetting"):
        if name not in charts:
            errors.append(f"charts.{name}: required chart missing")
    if "distortion" in charts:
        chart = charts["distortion"]
        errors.extend(_validate_chart(chart, "charts.distortion"))
        if isinstance(chart, dict):
            errors.extend(validate_points(chart.get("points"), "charts.distortion.points"))
    if "vignetting" in charts:
        chart = charts["vignetting"]
        errors.extend(_validate_chart(chart, "charts.vignetting", require_drawing=False))
        curves = chart.get("curves") if isinstance(chart, dict) else None
        if not isinstance(curves, dict) or not curves:
            errors.append("charts.vignetting.curves: must be a non-empty object")
        else:
            seen_apertures: dict[float, Any] = {}
            for aperture, curve in curves.items():
                where = f"charts.vignetting.curves.{aperture}"
                errors.extend(_validate_aperture_key(aperture, where, seen_apertures))
                errors.extend(_validate_curve(chart, curve, where))
                if isinstance(curve, dict):
                    errors.extend(validate_points(curve.get("points"), f"{where}.points"))

    if require_apertures:
        apertures = record.get("apertures")
        if not isinstance(apertures, dict) or not apertures:
            errors.append("apertures: must be a non-empty object")
        else:
            seen_apertures: dict[float, Any] = {}
            for aperture, entry in apertures.items():
                where = f"apertures.{aperture}"
                errors.extend(_validate_aperture_key(aperture, where, seen_apertures))
                if not isinstance(entry, dict):
                    errors.append(f"{where}: must be an object")
                    continue
                parameters = entry.get("parameters")
                if not isinstance(parameters, dict):
                    errors.append(f"{where}.parameters: must be an object")
                else:
                    errors.extend(
                        f"{where}.parameters.{error}"
                        for error in validate_parameters(parameters, require_all=True)
                    )
    return errors


def validate_family_profile(
    record: dict[str, Any], *, require_apertures: bool = True
) -> list[str]:
    """Validate a family record and each complete version 1 variant profile."""
    if not isinstance(record, dict):
        return ["family profile must be a JSON object"]
    errors = []
    if record.get("schema") != FAMILY_SCHEMA:
        errors.append(f"schema must be {FAMILY_SCHEMA!r}")
    if record.get("version") != FAMILY_VERSION:
        errors.append(f"version must be {FAMILY_VERSION}")
    lens_id = record.get("id")
    if not isinstance(lens_id, str) or not ID_PATTERN.fullmatch(lens_id):
        errors.append("id: must be a non-empty lowercase slug ([a-z0-9_]+)")
    if not isinstance(record.get("name"), str) or not record["name"].strip():
        errors.append("name: must be a non-empty string")
    manufacturer = record.get("manufacturer")
    if not isinstance(manufacturer, str) or not manufacturer.strip():
        errors.append("manufacturer: must be a non-empty string")
    if "native_image" in record:
        errors.extend(validate_native_image(record["native_image"], where="native_image"))
    if "metadata" in record:
        errors.extend(validate_metadata(record["metadata"], where="metadata"))

    variants = record.get("variants")
    if not isinstance(variants, list) or not variants:
        errors.append("variants: must be a non-empty list")
        return errors

    seen_focal_lengths: dict[float, int] = {}
    for index, variant in enumerate(variants):
        where = f"variants[{index}]"
        if not isinstance(variant, dict):
            errors.append(f"{where}: must be a JSON object")
            continue
        focal_length = variant.get("focal_length_mm")
        if (
            isinstance(focal_length, bool)
            or not isinstance(focal_length, (int, float))
            or not math.isfinite(focal_length)
            or focal_length <= 0
        ):
            errors.append(f"{where}.focal_length_mm: must be a finite positive number")
        else:
            value = float(focal_length)
            if value in seen_focal_lengths:
                errors.append(
                    f"{where}.focal_length_mm: duplicates focal length "
                    f"of variant {seen_focal_lengths[value]}"
                )
            else:
                seen_focal_lengths[value] = index

        nested = variant.get("profile")
        if not isinstance(nested, dict):
            errors.append(f"{where}.profile: must be a JSON object")
            continue
        nested_errors = validate_profile(nested, require_apertures=require_apertures)
        errors.extend(f"{where}.profile: {error}" for error in nested_errors)
    return errors


def validate_record(record: dict[str, Any], *, require_apertures: bool = True) -> list[str]:
    """Validate either a single lens profile or a discrete focal-length family."""
    if isinstance(record, dict) and record.get("schema") == FAMILY_SCHEMA:
        return validate_family_profile(record, require_apertures=require_apertures)
    return validate_profile(record, require_apertures=require_apertures)


def load_json(path: str | Path) -> dict[str, Any]:
    with Path(path).open(encoding="utf-8") as handle:
        value = json.load(handle)
    if not isinstance(value, dict):
        raise TypeError(f"{path}: expected a JSON object")
    return value


def write_json(path: str | Path, value: dict[str, Any]) -> None:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
