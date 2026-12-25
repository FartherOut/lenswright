"""Reproducible proof-of-concept build for the Leica Summicron-M 35 mm f/2.

The chart indices and calibrations below were read from the local vector PDF.
They are intentionally explicit: a different Leica revision can have different
path indices, and the builder should fail rather than trace a grid line.
"""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any

import pymupdf

from .digitize import validate_profile, write_json
from .fit import fit_distortion, fit_vignetting
from .plugin import PARAMETER_BLOCK_VERSION, PLUGIN_BRANCH, PLUGIN_REVISION, neutral_lens_parameters
from .profile import generate_presets
from .vectorize import trace_drawing

# The caller supplies the input PDF location for tracing. Only its basename is
# serialized into portable profile metadata; never write pdf_path into JSON.
LEICA_SOURCE_FILENAME = "Summicron-M 35 mm ASPH II Technical Data_en.pdf"
LEICA_ID = "leica_summicron_m_35mm_f2_asph"
LEICA_NAME = "Leica Summicron-M 35 mm f/2 ASPH."
CHART_PAGE_INDEX = 3  # PDF page 4; PyMuPDF indices are zero-based
CHART_SAMPLES = 48
CHART_X_RANGE = (0.0, 21.0)

# page = origin + scale * data.  These are tick-mark/grid calibrations, not
# text-label-centre estimates.  The y scales are negative in PDF coordinates.
DISTORTION_X = {
    "origin": 135.11000061035156,
    "scale": (283.531005859375 - 135.11000061035156) / 20.0,
}
DISTORTION_Y = {
    "origin": 244.9263916015625,
    "scale": (175.388427734375 - 314.46429443359375) / 10.0,
}
VIGNETTING_X = {
    "origin": 134.98629760742188,
    "scale": (283.40728759765625 - 134.98629760742188) / 20.0,
}
VIGNETTING_Y = {
    "origin": 589.0352783203125,
    "scale": (449.9593200683594 - 589.0352783203125) / 100.0,
}


def _axis(label: str, units: str, calibration: dict[str, float]) -> dict[str, Any]:
    return {"label": label, "units": units, "calibration": deepcopy(calibration)}


def _trace(pdf_path: str | Path, drawing_index: int, x_axis: dict, y_axis: dict) -> list[list[float]]:
    return trace_drawing(
        str(pdf_path),
        CHART_PAGE_INDEX,
        drawing_index,
        x_axis["calibration"],
        y_axis["calibration"],
        samples=CHART_SAMPLES,
        x_range=CHART_X_RANGE,
    )


def _check_source(pdf_path: str | Path) -> None:
    document = pymupdf.open(str(pdf_path))
    try:
        if len(document) != 7:
            raise ValueError(f"expected the 7-page Leica source, found {len(document)} pages")
        first_page = document[0].get_text()
        if "SUMMICRON-M 35" not in first_page or "Number of aperture blades: 11" not in first_page:
            raise ValueError("the selected PDF is not the expected Leica Summicron-M 35 mm f/2 sheet")
        drawings = document[CHART_PAGE_INDEX].get_drawings()
        for index in (31, 88, 90, 92):
            if index >= len(drawings):
                raise ValueError(f"chart drawing {index} is missing from page 4")
    finally:
        document.close()


def build_leica_profile(pdf_path: str | Path, *, global_search: bool = True) -> dict[str, Any]:
    """Digitise and fit the selected Leica datasheet in memory."""
    _check_source(pdf_path)
    distortion_x = _axis("Y' [mm]", "mm", DISTORTION_X)
    distortion_y = _axis("Relative distortion [%]", "percent", DISTORTION_Y)
    vignetting_x = _axis("Y' [mm]", "mm", VIGNETTING_X)
    vignetting_y = _axis("Relative illuminance [%]", "percent", VIGNETTING_Y)

    distortion_points = _trace(pdf_path, 31, distortion_x, distortion_y)
    distortion_fit = fit_distortion(
        distortion_points,
        convention="real_image_height",
        coefficient_decimals=9,
    )
    distortion_fit["interpretation"] = (
        "Y' is interpreted as real image height; D=(real-ideal)/ideal. "
        "The shader inverse denominator is therefore 1+D at the plotted radius."
    )

    vignetting_curves = {}
    vignetting_fits = {}
    for aperture, drawing_index, style in (("2.0", 88, "dashed"), ("2.8", 90, "dashed"), ("5.6", 92, "solid")):
        points = _trace(pdf_path, drawing_index, vignetting_x, vignetting_y)
        vignetting_curves[aperture] = {
            "source": "leica-technical-data-2016-01",
            "page": 4,
            "page_index": CHART_PAGE_INDEX,
            "drawing_index": drawing_index,
            "style": style,
            "origin": "sheet",
            "points": points,
        }
        vignetting_fits[aperture] = fit_vignetting(
            points,
            float(aperture),
            focal_length_mm=35.0,
            natural_falloff=True,
            global_search=global_search,
        )

    apertures = {}
    for aperture in vignetting_fits:
        parameters = neutral_lens_parameters()
        parameters.update(
            {
                "distortion_on": 1,
                "distortion_k1": distortion_fit["coefficients"]["k1"],
                "distortion_k2": distortion_fit["coefficients"]["k2"],
                "distortion_k3": distortion_fit["coefficients"]["k3"],
                "distortion_scale_x": 1.0,
                "distortion_scale_y": 1.0,
            }
        )
        parameters.update(deepcopy(vignetting_fits[aperture]["parameters"]))
        apertures[aperture] = {
            "parameters": parameters,
            "source_curves": {
                "distortion": "charts.distortion.points",
                "vignetting": f"charts.vignetting.curves.{aperture}.points",
            },
        }

    profile = {
        "schema": "lenswright-profile",
        "version": 1,
        "id": LEICA_ID,
        "name": LEICA_NAME,
        "manufacturer": "Leica Camera AG",
        "lens": {
            "focal_length_mm": 35.0,
            "maximum_aperture": 2.0,
            "minimum_aperture": 16.0,
            "aperture_blades": 11,
            "optical_elements": 7,
            "optical_groups": 5,
            "format": "35 mm (24 x 36 mm)",
            "image_height_mm": 21.6,
            "chart_max_image_height_mm": 21.0,
            "focus_range_m": {"minimum": 0.7, "maximum": None},
            "order_numbers": ["11673", "11674"],
        },
        "sources": [
            {
                "id": "leica-technical-data-2016-01",
                "document": "LEICA SUMMICRON-M 35 mm f/2 ASPH. Technical Data.",
                "publisher": "Leica Camera AG",
                "filename": LEICA_SOURCE_FILENAME,
                "pages": [1, 3, 4],
                "version_date": "2016-01",
                "notes": (
                    "Manufacturer datasheet. The printed title is ASPH.; "
                    "the filename contains ASPH II. Chart page numbers in this record "
                    "are 1-based; page_index values are PyMuPDF 0-based indices."
                ),
            }
        ],
        "charts": {
            "distortion": {
                "title": "Relative Distortion",
                "source": "leica-technical-data-2016-01",
                "page": 4,
                "page_index": CHART_PAGE_INDEX,
                "drawing_index": 31,
                "style": "solid",
                "origin": "sheet",
                "x_axis": distortion_x,
                "y_axis": distortion_y,
                "points": distortion_points,
                "notes": "Solid curve selected; dashed paths on this chart are grid lines.",
            },
            "vignetting": {
                "title": "Vignetting / relative illuminance",
                "source": "leica-technical-data-2016-01",
                "page": 4,
                "page_index": CHART_PAGE_INDEX,
                "origin": "sheet",
                "x_axis": vignetting_x,
                "y_axis": vignetting_y,
                "curves": vignetting_curves,
                "notes": "100 percent means no vignetting; curves are relative illuminance, not loss percent.",
            },
        },
        "unmapped": [
            {
                "data": "MTF graphs",
                "page": 3,
                "reason": "The plugin has scanner MTF/USM controls, not a lens-MTF preset field; no lens MTF mapping is claimed.",
            },
            {
                "data": "Effective Distortion grid",
                "page": 4,
                "reason": "The radial k1/k2/k3 preset model cannot represent the full two-dimensional effective-distortion grid; only Relative Distortion is fitted.",
            },
            {
                "data": "11 aperture blades and MTF/focus tables",
                "page": 1,
                "reason": "Retained as lens metadata or unmapped source information; they do not justify inventing bokeh, coma, CA, or swirl settings.",
            },
        ],
        "fits": {
            "distortion": distortion_fit,
            "vignetting": vignetting_fits,
        },
        "apertures": apertures,
        "provenance": {
            "generated_by": "lenswright 0.1.0",
            "plugin_revision": PLUGIN_REVISION,
            "plugin_branch": PLUGIN_BRANCH,
            "parameter_block_version": PARAMETER_BLOCK_VERSION,
            "trace_method": "PyMuPDF vector paths with explicit grid/tick calibration",
            "fit_policy": "Raw sheet traces are authoritative; preset values are bounded approximations.",
        },
    }
    errors = validate_profile(profile, require_presets=True)
    if errors:
        raise ValueError("generated Leica profile is invalid: " + "; ".join(errors))
    return profile


def write_leica_build(
    pdf_path: str | Path,
    *,
    profile_path: str | Path,
    presets_directory: str | Path | None = None,
    global_search: bool = True,
) -> tuple[Path, list[Path]]:
    """Build and write the Leica profile and optionally its presets."""
    profile = build_leica_profile(pdf_path, global_search=global_search)
    destination = Path(profile_path)
    write_json(destination, profile)
    paths = []
    if presets_directory is not None:
        paths = generate_presets(profile, presets_directory)
    return destination, paths
