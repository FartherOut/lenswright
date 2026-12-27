"""The read-only spektrafilm-8bf preset contract used by lenswright.

The plugin sources were inspected at commit a3c4890 (branch dev).  This module
contains only the public JSON field names/ranges needed to author a preset; it
does not import, compile, or modify the plugin.  The packaged factory preset was
produced by the plugin's own sf_params_init/sf_preset_write codec in a temporary
harness, so generated presets retain a complete, valid base look.
"""

from __future__ import annotations

import json
import math
from copy import deepcopy
from functools import lru_cache
from importlib.resources import files
from typing import Any

from .native_image import (
    default_native_preset_parameters,
    native_preset_parameters,
    validate_native_preset_parameters,
)

PRESET_FORMAT = "spektrafilm-preset"
PRESET_VERSION = 1
PARAMETER_BLOCK_VERSION = 36
PLUGIN_REVISION = "a3c4890"
PLUGIN_BRANCH = "dev"

# Neutral values from sf_params_init() in the inspected plugin.  Keeping the
# complete lens package here prevents values leaking in from a previous look.
LENS_DEFAULTS: dict[str, int | float] = {
    "film_gate_on": 0,
    "film_gate_ratio": 0,
    "film_gate_orientation": 0,
    "film_gate_corner_radius": 0.0,
    "film_gate_softness": 0.0,
    "film_gate_padding": 0.0,
    "film_gate_black_outside": 1,
    "film_gate_affect_distortion": 1,
    "film_gate_affect_vignette": 1,
    "film_gate_affect_bokeh": 1,
    "film_gate_affect_coma": 1,
    "vignette_on": 0,
    "vignette_amount": 0.5,
    "vignette_roundness": 1.0,
    "vignette_midpoint": 0.5,
    "vignette_softness": 0.5,
    "vignette_fstop": 0.0,
    "vignette_focal_length": 0.0,
    "vignette_mechanical": 0.0,
    "vignette_cat_eye": 0.0,
    "vignette_edge_darkening": 0.0,
    "distortion_on": 0,
    "distortion_k1": 0.0,
    "distortion_k2": 0.0,
    "distortion_k3": 0.0,
    "distortion_cx": 0.0,
    "distortion_cy": 0.0,
    "distortion_squeeze": 1.0,
    "distortion_twist": 0.0,
    "distortion_scale_x": 1.0,
    "distortion_scale_y": 1.0,
    "distortion_ax": 0.0,
    "distortion_ay": 0.0,
    "bokeh_on": 0,
    "bokeh_radius": 435.6,
    "bokeh_field_power": 2.0,
    "bokeh_blades": 0,
    "bokeh_curvature": 0.0,
    "bokeh_rotation": 0.0,
    "bokeh_cat_eye": 0.0,
    "bokeh_rim_bias": 0.0,
    "bokeh_highlight_response": 0.0,
    "bokeh_obstruction": 0.0,
    "bokeh_softness": 0.1,
    "chromatic_aberration_on": 0,
    "chromatic_aberration_lateral_amount_r": 0.0,
    "chromatic_aberration_lateral_amount_b": 0.0,
    "chromatic_aberration_edge_bias": 2.0,
    "chromatic_aberration_tangential": 0.0,
    "chromatic_aberration_axial_amount": 0.0,
    "chromatic_aberration_axial_radius": 0.0,
    "chromatic_aberration_axial_field_power": 2.0,
    "chromatic_aberration_purple_fringe": 0.0,
    "chromatic_aberration_colour_blur": 0.0,
    "chromatic_aberration_mix": 1.0,
    "coma_on": 0,
    "coma_amount": 0.0,
    "coma_field_power": 1.0,
    "coma_onset": 0.0,
    "coma_orientation": 0.0,
    "coma_tangential_spread": 1.0,
    "coma_rgb_scale": 0.0,
    "coma_shared_pupil": 1,
    "coma_radius": 0.0,
    "coma_mix": 1.0,
    "swirl_on": 0,
    "swirl_strength": 0.0,
    "astig_strength": 0.0,
}

# (minimum, maximum); None means no upper/lower bound in the plugin validator.
FIELD_RANGES: dict[str, tuple[float | None, float | None]] = {
    "film_gate_on": (0, 1),
    "film_gate_ratio": (0, 9),
    "film_gate_orientation": (0, 1),
    "film_gate_corner_radius": (0, 1),
    "film_gate_softness": (0, 1),
    "film_gate_padding": (0, 0.95),
    "film_gate_black_outside": (0, 1),
    "film_gate_affect_distortion": (0, 1),
    "film_gate_affect_vignette": (0, 1),
    "film_gate_affect_bokeh": (0, 1),
    "film_gate_affect_coma": (0, 1),
    "vignette_on": (0, 1),
    "vignette_amount": (0, 1),
    "vignette_roundness": (0, 1),
    "vignette_midpoint": (0, 1),
    "vignette_softness": (0, 1),
    "vignette_fstop": (0, None),
    "vignette_focal_length": (0, None),
    "vignette_mechanical": (0, 1),
    "vignette_cat_eye": (0, 1),
    "vignette_edge_darkening": (0, 1),
    "distortion_on": (0, 1),
    "distortion_k1": (-10, 10),
    "distortion_k2": (-10, 10),
    "distortion_k3": (-10, 10),
    "distortion_cx": (-1, 1),
    "distortion_cy": (-1, 1),
    "distortion_squeeze": (0.001, 100),
    "distortion_twist": (-360, 360),
    "distortion_scale_x": (0.01, 100),
    "distortion_scale_y": (0.01, 100),
    "distortion_ax": (-10, 10),
    "distortion_ay": (-10, 10),
    "bokeh_on": (0, 1),
    "bokeh_radius": (0, 2400),
    "bokeh_field_power": (0, 4),
    "bokeh_blades": (0, 20),
    "bokeh_curvature": (0, 1),
    "bokeh_rotation": (-360, 360),
    "bokeh_cat_eye": (0, 1),
    "bokeh_rim_bias": (0, 1),
    "bokeh_highlight_response": (0, 1),
    "bokeh_obstruction": (0, 1),
    "bokeh_softness": (0, 1),
    "chromatic_aberration_on": (0, 1),
    "chromatic_aberration_lateral_amount_r": (-0.1, 0.1),
    "chromatic_aberration_lateral_amount_b": (-0.1, 0.1),
    "chromatic_aberration_edge_bias": (0.5, 4),
    "chromatic_aberration_tangential": (-0.01, 0.01),
    "chromatic_aberration_axial_amount": (0, 1),
    "chromatic_aberration_axial_radius": (0, 1200),
    "chromatic_aberration_axial_field_power": (0, 4),
    "chromatic_aberration_purple_fringe": (0, 1),
    "chromatic_aberration_colour_blur": (0, 1),
    "chromatic_aberration_mix": (0, 1),
    "coma_on": (0, 1),
    "coma_amount": (0, 1),
    "coma_field_power": (0, 4),
    "coma_onset": (0, 1),
    "coma_orientation": (-180, 180),
    "coma_tangential_spread": (0, 2),
    "coma_rgb_scale": (-1, 1),
    "coma_shared_pupil": (0, 1),
    "coma_radius": (0, 1200),
    "coma_mix": (0, 1),
    "swirl_on": (0, 1),
    "swirl_strength": (-180, 180),
    "astig_strength": (0, 1),
}

INTEGER_FIELDS = {
    "film_gate_on",
    "film_gate_ratio",
    "film_gate_orientation",
    "film_gate_black_outside",
    "film_gate_affect_distortion",
    "film_gate_affect_vignette",
    "film_gate_affect_bokeh",
    "film_gate_affect_coma",
    "vignette_on",
    "distortion_on",
    "bokeh_on",
    "bokeh_blades",
    "chromatic_aberration_on",
    "coma_on",
    "coma_shared_pupil",
    "swirl_on",
}


def neutral_lens_parameters() -> dict[str, int | float]:
    """Return an independent complete lens-effects parameter package."""
    return deepcopy(LENS_DEFAULTS)


@lru_cache(maxsize=1)
def factory_preset() -> dict[str, Any]:
    """Load the complete preset emitted by the plugin's own codec."""
    resource = files("lenswright.data").joinpath("factory_preset.json")
    return json.loads(resource.read_text(encoding="utf-8"))


def validate_parameters(
    parameters: dict[str, Any], *, require_all: bool = False
) -> list[str]:
    """Validate lens fields using the plugin's current validator ranges."""
    if not isinstance(parameters, dict):
        return ["parameters must be a JSON object"]
    errors: list[str] = []
    if require_all:
        for key in LENS_DEFAULTS:
            if key not in parameters:
                errors.append(f"parameters.{key}: required lens field is missing")
    for key, value in parameters.items():
        if key not in FIELD_RANGES:
            errors.append(f"parameters.{key}: unknown lens field")
            continue
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            errors.append(f"parameters.{key}: must be a finite number")
            continue
        if not math.isfinite(value):
            errors.append(f"parameters.{key}: must be finite")
            continue
        if key in INTEGER_FIELDS and not isinstance(value, int):
            errors.append(f"parameters.{key}: must be an integer")
        low, high = FIELD_RANGES[key]
        if low is not None and value < low:
            errors.append(f"parameters.{key}: below minimum {low}")
        if high is not None and value > high:
            errors.append(f"parameters.{key}: above maximum {high}")
    return errors


def validate_preset(preset: dict[str, Any], *, require_all_lens: bool = False) -> list[str]:
    """Validate the portable preset envelope and every recognised lens field."""
    if not isinstance(preset, dict):
        return ["preset must be a JSON object"]
    errors: list[str] = []
    if preset.get("format") != PRESET_FORMAT:
        errors.append(f"format must be {PRESET_FORMAT!r}")
    if preset.get("version") != PRESET_VERSION:
        errors.append(f"version must be {PRESET_VERSION}")
    params = preset.get("params")
    if not isinstance(params, dict):
        errors.append("params must be a JSON object")
        return errors
    lens_values = {key: value for key, value in params.items() if key in FIELD_RANGES}
    errors.extend(validate_parameters(lens_values, require_all=require_all_lens))
    errors.extend(validate_native_preset_parameters(params))
    for key in ("film", "paper"):
        if key in params and not isinstance(params[key], str):
            errors.append(f"params.{key}: stock stem must be a string")
    return errors


def resolve_aperture(apertures: dict[str, Any], aperture: str | float | None) -> str:
    """Resolve an aperture key numerically, accepting 2, '2', or '2.0'."""
    if not apertures:
        raise ValueError("profile contains no aperture presets")
    if aperture is None:
        return next(iter(apertures))
    wanted = float(aperture)
    for key in apertures:
        if math.isclose(float(key), wanted, rel_tol=0.0, abs_tol=1e-9):
            return key
    raise ValueError(f"aperture {aperture} is not present; choose from {sorted(apertures)}")


def make_preset(
    profile: dict[str, Any],
    aperture: str | float | None = None,
    base: dict[str, Any] | None = None,
    name: str | None = None,
    native_image: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Overlay one aperture's lens package on a complete base preset.

    The plugin starts from factory defaults when reading a preset and does not
    treat it as a patch.  Therefore the default base is the complete packaged
    factory preset, not an empty params object.
    """
    apertures = profile.get("apertures")
    if not isinstance(apertures, dict):
        raise TypeError("profile.apertures must be an object")
    key = resolve_aperture(apertures, aperture)
    entry = apertures[key]
    parameters = entry.get("parameters")
    errors = validate_parameters(parameters, require_all=True)
    if errors:
        raise ValueError("invalid aperture parameters: " + "; ".join(errors))
    result = deepcopy(base if base is not None else factory_preset())
    if not isinstance(result.get("params"), dict):
        raise TypeError("base preset has no params object")
    result["format"] = PRESET_FORMAT
    result["version"] = PRESET_VERSION
    result["name"] = name or f"{profile.get('name', profile.get('id', 'Lens'))} f/{key}"
    result["params"].update(deepcopy(parameters))
    selected_native = native_image if native_image is not None else profile.get("native_image")
    if selected_native is not None:
        result["params"].update(native_preset_parameters(selected_native))
    else:
        # Native geometry belongs to the lens profile, not to the preceding
        # look.  Always restore the legacy coordinates for an older record.
        result["params"].update(default_native_preset_parameters())
    return result
