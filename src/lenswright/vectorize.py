"""Vector-PDF curve extraction for manufacturer datasheets.

The useful route for many technical sheets is exact vector content, not a
raster screenshot.  A caller still has to identify the intended chart: grid
lines, legends, and several aperture curves can share a page.  The functions
therefore accept an explicit drawing index and axis calibration.

Page and drawing indices are zero-based PyMuPDF indices.  Calibration maps
``page_coordinate = origin + scale * data_coordinate``; a negative scale is
normal for PDF y axes.
"""

from __future__ import annotations

import re
from typing import Any

import numpy as np
import pymupdf

NUMBER = re.compile(r"^-?\d+(?:\.\d+)?$")


def is_dashed(drawing: dict[str, Any]) -> bool:
    """Return whether a PyMuPDF drawing has a non-empty dash pattern."""
    dashes = drawing.get("dashes")
    if not dashes:
        return False
    if isinstance(dashes, str):
        inner = dashes.split("]")[0].lstrip("[")
        return bool(re.search(r"\d", inner))
    # Older PyMuPDF versions expose a list rather than a string.
    return bool(dashes)


def flatten(items: list[Any], samples: int = 64) -> np.ndarray:
    """Flatten line and cubic items to an ``(n, 2)`` page-coordinate array."""
    points: list[tuple[float, float]] = []
    for item in items:
        kind = item[0]
        if kind == "l":
            points.append((item[1].x, item[1].y))
            points.append((item[2].x, item[2].y))
        elif kind == "c":
            p0 = np.array([item[1].x, item[1].y], dtype=float)
            p1 = np.array([item[2].x, item[2].y], dtype=float)
            p2 = np.array([item[3].x, item[3].y], dtype=float)
            p3 = np.array([item[4].x, item[4].y], dtype=float)
            t = np.linspace(0.0, 1.0, samples)[:, None]
            curve = (
                (1 - t) ** 3 * p0
                + 3 * (1 - t) ** 2 * t * p1
                + 3 * (1 - t) * t**2 * p2
                + t**3 * p3
            )
            points.extend(map(tuple, curve))
        # Rectangles and quads are boxes, not chart curves.
    if not points:
        return np.empty((0, 2), dtype=float)
    return np.asarray(points, dtype=float)


def candidate_curves(pdf_path: str, page: int | None = None) -> list[tuple]:
    """List curve-like stroked paths as ``(page, index, bbox, style, items)``.

    This is a survey aid, not an automatic chart classifier.  In particular,
    dashed grid lines can look like dashed data curves.
    """
    document = pymupdf.open(str(pdf_path))
    try:
        pages = [page] if page is not None else range(len(document))
        result = []
        for page_number in pages:
            for index, drawing in enumerate(document[page_number].get_drawings()):
                if drawing["type"] != "s":
                    continue
                kinds = {item[0] for item in drawing["items"]}
                if not kinds <= {"l", "c"} or len(drawing["items"]) < 10:
                    continue
                rect = drawing["rect"]
                bbox = tuple(
                    round(value, 1)
                    for value in (rect.x0, rect.y0, rect.x1, rect.y1)
                )
                result.append(
                    (
                        page_number,
                        index,
                        bbox,
                        "dashed" if is_dashed(drawing) else "solid",
                        len(drawing["items"]),
                    )
                )
        return result
    finally:
        document.close()


def calibration_from_pairs(pairs: list[tuple[float, float]]) -> dict[str, float]:
    """Fit ``page = origin + scale * data`` from explicit tick pairs.

    ``pairs`` contains ``(page_position, data_value)`` entries.  Supplying the
    actual tick-mark positions, rather than label centres, gives the most
    accurate calibration.
    """
    if len(pairs) < 2:
        raise ValueError("at least two axis tick pairs are required")
    page_positions = np.asarray([pair[0] for pair in pairs], dtype=float)
    values = np.asarray([pair[1] for pair in pairs], dtype=float)
    if not np.all(np.isfinite(page_positions)) or not np.all(np.isfinite(values)):
        raise ValueError("axis ticks must be finite")
    if np.ptp(values) == 0:
        raise ValueError("axis tick values must span a non-zero range")
    scale, origin = np.polyfit(values, page_positions, 1)
    if scale == 0:
        raise ValueError("axis calibration has zero scale")
    return {"origin": float(origin), "scale": float(scale)}


def _ticks(words: list[tuple], region: tuple[float, ...], axis: str) -> list[tuple[float, float]]:
    """Read numeric tick labels just outside a chart region."""
    x0, y0, x1, y1 = region
    pairs = []
    for wx0, wy0, wx1, wy1, word, *_ in words:
        if not NUMBER.match(word):
            continue
        value = float(word)
        if axis == "x" and y1 - 2 < wy0 < y1 + 20 and x0 <= (wx0 + wx1) / 2 <= x1:
            pairs.append(((wx0 + wx1) / 2, value))
        if axis == "y" and x0 - 80 < wx1 <= x0 + 2 and y0 - 5 <= (wy0 + wy1) / 2 <= y1 + 5:
            pairs.append(((wy0 + wy1) / 2, value))
    return pairs


def tick_calibration(page: Any, region: tuple[float, ...]) -> dict[str, dict[str, float]] | None:
    """Approximate calibration from numeric text tick labels around a region.

    Text-label centres are not necessarily tick-mark centres.  Use explicit
    tick pairs for production profiles; this helper is useful for exploration.
    """
    words = page.get_text("words")
    result = {}
    for axis in ("x", "y"):
        pairs = _ticks(words, region, axis)
        if len(pairs) < 2:
            return None
        result[axis] = calibration_from_pairs(pairs)
    return result


def _calibration(values: dict[str, float] | tuple[float, float]) -> tuple[float, float]:
    if isinstance(values, dict):
        return float(values["origin"]), float(values["scale"])
    return float(values[0]), float(values[1])


def trace_drawing(
    pdf_path: str,
    page: int,
    drawing_index: int,
    x_calibration: dict[str, float] | tuple[float, float],
    y_calibration: dict[str, float] | tuple[float, float],
    *,
    samples: int = 48,
    x_range: tuple[float, float] | None = None,
) -> list[list[float]]:
    """Trace one explicitly selected vector path into calibrated data points.

    The selected path must be a single x-monotonic chart curve.  Duplicate
    vertices are averaged at equal x coordinates, and the result is resampled
    uniformly in data x.  No extrapolation is performed: requesting a range
    outside the path raises ``ValueError``.
    """
    if samples < 2:
        raise ValueError("samples must be at least two")
    document = pymupdf.open(str(pdf_path))
    try:
        drawings = document[page].get_drawings()
        if not 0 <= drawing_index < len(drawings):
            raise IndexError(f"drawing index {drawing_index} is out of range")
        drawing = drawings[drawing_index]
    finally:
        document.close()

    points = flatten(drawing["items"])
    if len(points) < 2:
        raise ValueError("selected drawing has no line or cubic curve")
    keep = np.ones(len(points), dtype=bool)
    keep[1:] = np.any(np.abs(np.diff(points, axis=0)) > 1e-9, axis=1)
    points = points[keep]

    x_origin, x_scale = _calibration(x_calibration)
    y_origin, y_scale = _calibration(y_calibration)
    if not np.all(np.isfinite([x_origin, x_scale, y_origin, y_scale])):
        raise ValueError("axis calibration values must be finite")
    if x_scale == 0 or y_scale == 0:
        raise ValueError("axis calibration scales must be non-zero")
    data = np.column_stack(
        ((points[:, 0] - x_origin) / x_scale, (points[:, 1] - y_origin) / y_scale)
    )
    order = np.argsort(data[:, 0], kind="stable")
    data = data[order]
    xs, inverse = np.unique(data[:, 0], return_inverse=True)
    if len(xs) < 2:
        raise ValueError("selected drawing does not span an x range")
    ys = np.asarray([data[inverse == index, 1].mean() for index in range(len(xs))])

    if x_range is None:
        x_range = (float(xs[0]), float(xs[-1]))
    low, high = map(float, x_range)
    if not np.all(np.isfinite([low, high])):
        raise ValueError("requested x range must be finite")
    tolerance = 1e-7
    if low < xs[0] - tolerance or high > xs[-1] + tolerance or low >= high:
        raise ValueError(
            f"requested x range {x_range} is outside traced domain "
            f"[{xs[0]}, {xs[-1]}]"
        )
    low = max(low, float(xs[0]))
    high = min(high, float(xs[-1]))
    grid = np.linspace(low, high, samples)
    values = np.interp(grid, xs, ys)
    return [[round(float(x), 6), round(float(y), 6)] for x, y in zip(grid, values)]


def trace_points(
    pdf_path: str,
    page: int,
    region: tuple[float, ...],
    *,
    style: str = "solid",
    samples: int = 48,
) -> tuple[list[list[float]], dict[str, Any] | None]:
    """Explore a region using automatic tick-label calibration.

    If several paths of the requested style occur, the longest is selected only
    when it is unambiguous.  Production digitisation should use
    :func:`trace_drawing` with an explicit index and tick-mark calibration.
    """
    if style not in {"solid", "dashed"}:
        raise ValueError("style must be 'solid' or 'dashed'")
    document = pymupdf.open(str(pdf_path))
    try:
        drawings = document[page].get_drawings()
        calibration = tick_calibration(document[page], region)
    finally:
        document.close()
    if calibration is None:
        return [], None
    x0, y0, x1, y1 = region
    matches = []
    for index, drawing in enumerate(drawings):
        if drawing["type"] != "s" or is_dashed(drawing) != (style == "dashed"):
            continue
        kinds = {item[0] for item in drawing["items"]}
        if not kinds <= {"l", "c"} or len(drawing["items"]) < 2:
            continue
        rect = drawing["rect"]
        if x0 <= (rect.x0 + rect.x1) / 2 <= x1 and y0 <= (rect.y0 + rect.y1) / 2 <= y1:
            matches.append((len(drawing["items"]), index))
    if not matches:
        raise ValueError(f"no {style} curve candidates in region")
    longest = max(length for length, _ in matches)
    winners = [index for length, index in matches if length == longest]
    if len(winners) != 1:
        raise ValueError("curve selection is ambiguous; use an explicit drawing index")
    points = trace_drawing(
        pdf_path,
        page,
        winners[0],
        calibration["x"],
        calibration["y"],
        samples=samples,
    )
    return points, {"drawing_index": winners[0], **calibration, "method": "text tick centres"}
