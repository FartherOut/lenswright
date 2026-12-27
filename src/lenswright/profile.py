"""Load lenswright profiles and emit complete plugin presets."""

from __future__ import annotations

import math
from copy import deepcopy
from pathlib import Path
from typing import Any

from .digitize import FAMILY_SCHEMA, load_json, validate_record, write_json
from .plugin import make_preset, validate_preset


def _number_label(value: str | float) -> str:
    """Format a number for a preset name or filename without trailing zeroes."""
    number = float(value)
    if number.is_integer():
        return str(int(number))
    return f"{number:g}"


def aperture_label(aperture: str | float) -> str:
    """Format an aperture for a filename without trailing zeroes."""
    return _number_label(aperture)


def focal_length_label(focal_length: str | float) -> str:
    """Format a focal length for a preset name or filename."""
    return _number_label(focal_length)


def _family_variants(profile: dict[str, Any]) -> list[tuple[float, dict[str, Any]]]:
    variants = [
        (float(variant["focal_length_mm"]), variant["profile"])
        for variant in profile["variants"]
    ]
    variants.sort(key=lambda item: item[0])
    return variants


def _resolve_focal_variant(
    profile: dict[str, Any], focal_length: str | float | None
) -> tuple[float, dict[str, Any]]:
    variants = _family_variants(profile)
    if focal_length is None:
        raise ValueError("family profile requires a focal length")
    try:
        wanted = float(focal_length)
    except (TypeError, ValueError) as error:
        raise ValueError(f"invalid focal length {focal_length!r}") from error
    for variant in variants:
        if math.isclose(variant[0], wanted, rel_tol=0.0, abs_tol=1e-9):
            return variant
    choices = [variant[0] for variant in variants]
    raise ValueError(f"focal length {focal_length} is not present; choose from {choices}")


def _validate(profile: dict[str, Any]) -> None:
    errors = validate_record(profile, require_presets=True)
    if errors:
        raise ValueError("invalid lens profile: " + "; ".join(errors))


def _preset_for_variant(
    profile: dict[str, Any],
    variant_profile: dict[str, Any],
    aperture: str | float,
    *,
    base: dict[str, Any] | None,
    focal_length: float | None = None,
) -> dict[str, Any]:
    label = aperture_label(aperture)
    if focal_length is None:
        name = f"{profile['name']} f/{label}"
    else:
        name = (
            f"{profile['name']} {focal_length_label(focal_length)} mm f/{label}"
        )
    native_image = variant_profile.get("native_image", profile.get("native_image"))
    preset = make_preset(
        variant_profile,
        aperture,
        base=deepcopy(base) if base is not None else None,
        name=name,
        native_image=native_image,
    )
    preset_errors = validate_preset(preset, require_all_lens=True)
    if preset_errors:
        raise ValueError("invalid generated preset: " + "; ".join(preset_errors))
    return preset


def generate_presets(
    profile: dict[str, Any],
    output_directory: str | Path,
    *,
    base: dict[str, Any] | None = None,
    focal_length: str | float | None = None,
) -> list[Path]:
    """Write complete presets and return their paths.

    A single lens produces one preset per aperture. A family produces one preset
    per focal length and aperture, or only the requested focal length when
    ``focal_length`` is supplied. Every preset uses a complete lens package.
    """
    _validate(profile)
    is_family = profile.get("schema") == FAMILY_SCHEMA
    if is_family:
        if focal_length is None:
            selected = _family_variants(profile)
        else:
            selected = [_resolve_focal_variant(profile, focal_length)]
    else:
        if focal_length is not None:
            raise ValueError("focal length is only valid for a family profile")
        selected = [(None, profile)]

    destination = Path(output_directory)
    destination.mkdir(parents=True, exist_ok=True)
    paths = []
    for variant_focal, variant_profile in selected:
        apertures = variant_profile["apertures"]
        for aperture in sorted(apertures, key=float):
            label = aperture_label(aperture)
            preset = _preset_for_variant(
                profile,
                variant_profile,
                aperture,
                base=base,
                focal_length=variant_focal,
            )
            if variant_focal is None:
                filename = f"{profile['id']}_f{label}.json"
            else:
                focal_label = focal_length_label(variant_focal)
                filename = f"{profile['id']}_f{focal_label}mm_f{label}.json"
            path = destination / filename
            write_json(path, preset)
            paths.append(path)
    return paths


def load_profile(path: str | Path) -> dict[str, Any]:
    profile = load_json(path)
    errors = validate_record(profile, require_presets=True)
    if errors:
        raise ValueError(f"{path}: " + "; ".join(errors))
    return profile


def preset_from_profile(
    profile: dict[str, Any],
    aperture: str | float,
    *,
    base: dict[str, Any] | None = None,
    focal_length: str | float | None = None,
) -> dict[str, Any]:
    """Return one preset without writing it, useful for API callers and tests."""
    _validate(profile)
    if profile.get("schema") == FAMILY_SCHEMA:
        variant_focal, variant_profile = _resolve_focal_variant(profile, focal_length)
    else:
        if focal_length is not None:
            raise ValueError("focal length is only valid for a family profile")
        variant_focal, variant_profile = None, profile
    return _preset_for_variant(
        profile,
        variant_profile,
        aperture,
        base=base,
        focal_length=variant_focal,
    )
