"""Load lenswright profiles and emit complete plugin presets."""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any

from .digitize import load_json, validate_profile, write_json
from .plugin import make_preset, validate_preset


def aperture_label(aperture: str | float) -> str:
    """Format an aperture for a filename without trailing zeroes."""
    value = float(aperture)
    if value.is_integer():
        return str(int(value))
    return f"{value:g}"


def generate_presets(
    profile: dict[str, Any],
    output_directory: str | Path,
    *,
    base: dict[str, Any] | None = None,
) -> list[Path]:
    """Write one complete preset per aperture and return their paths.

    The profile is validated before any file is written.  Each preset is made
    from a deep copy of the factory base (or an explicitly supplied base), then
    the aperture's complete lens package is overlaid.
    """
    errors = validate_profile(profile, require_presets=True)
    if errors:
        raise ValueError("invalid lens profile: " + "; ".join(errors))
    apertures = profile["apertures"]
    destination = Path(output_directory)
    destination.mkdir(parents=True, exist_ok=True)
    paths = []
    for aperture in sorted(apertures, key=float):
        label = aperture_label(aperture)
        name = f"{profile['name']} f/{label}"
        preset = make_preset(profile, aperture, base=base, name=name)
        preset_errors = validate_preset(preset, require_all_lens=True)
        if preset_errors:
            raise ValueError("invalid generated preset: " + "; ".join(preset_errors))
        path = destination / f"{profile['id']}_f{label}.json"
        write_json(path, preset)
        paths.append(path)
    return paths


def load_profile(path: str | Path) -> dict[str, Any]:
    profile = load_json(path)
    errors = validate_profile(profile, require_presets=True)
    if errors:
        raise ValueError(f"{path}: " + "; ".join(errors))
    return profile


def preset_from_profile(
    profile: dict[str, Any], aperture: str | float, *, base: dict[str, Any] | None = None
) -> dict[str, Any]:
    """Return one preset without writing it, useful for API callers and tests."""
    errors = validate_profile(profile, require_presets=True)
    if errors:
        raise ValueError("invalid lens profile: " + "; ".join(errors))
    label = aperture_label(aperture)
    preset = make_preset(
        profile,
        aperture,
        base=deepcopy(base) if base is not None else None,
        name=f"{profile['name']} f/{label}",
    )
    preset_errors = validate_preset(preset, require_all_lens=True)
    if preset_errors:
        raise ValueError("invalid generated preset: " + "; ".join(preset_errors))
    return preset
