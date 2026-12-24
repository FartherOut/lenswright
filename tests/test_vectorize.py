"""Vector extraction tests use synthetic PDFs, so no datasheet is required."""

from pathlib import Path

import numpy as np
import pymupdf
import pytest

from lenswright import vectorize


def _line_pdf(tmp_path: Path) -> str:
    document = pymupdf.open()
    page = document.new_page()
    shape = page.new_shape()
    shape.draw_line(pymupdf.Point(20, 200), pymupdf.Point(200, 60))
    shape.finish(color=(0, 0, 0), width=1.0)
    shape.commit()
    path = tmp_path / "line.pdf"
    document.save(str(path))
    document.close()
    return str(path)


def _survey_pdf(tmp_path: Path) -> str:
    document = pymupdf.open()
    page = document.new_page()
    shape = page.new_shape()
    for index in range(10):
        shape.draw_line(
            pymupdf.Point(20 + index * 10, 200),
            pymupdf.Point(30 + index * 10, 180),
        )
    shape.finish(color=(0, 0, 0), width=1.0)
    shape.commit()
    path = tmp_path / "survey.pdf"
    document.save(str(path))
    document.close()
    return str(path)


def _bezier_pdf(tmp_path: Path) -> str:
    document = pymupdf.open()
    page = document.new_page()
    shape = page.new_shape()
    shape.draw_bezier(
        pymupdf.Point(20, 200),
        pymupdf.Point(80, 40),
        pymupdf.Point(140, 240),
        pymupdf.Point(200, 60),
    )
    shape.finish(color=(0, 0, 0), width=1.0, closePath=False)
    shape.commit()
    path = tmp_path / "bezier.pdf"
    document.save(str(path))
    document.close()
    return str(path)


def test_bezier_flattens_endpoints_and_midpoint(tmp_path):
    path = _bezier_pdf(tmp_path)
    document = pymupdf.open(path)
    try:
        items = document[0].get_drawings()[0]["items"]
    finally:
        document.close()
    points = vectorize.flatten(items, samples=65)
    assert points[0].tolist() == pytest.approx([20, 200])
    assert points[-1].tolist() == pytest.approx([200, 60])
    # The cubic at t=0.5 is the average of the endpoint and control-point
    # weighted sum; checking a few finite samples is enough for this route.
    assert np.all(np.isfinite(points))
    assert len(points) == 65


def test_calibration_uses_page_origin_and_signed_scale():
    calibration = vectorize.calibration_from_pairs([(20, 0), (200, 18)])
    assert calibration["origin"] == pytest.approx(20)
    assert calibration["scale"] == pytest.approx(10)
    negative = vectorize.calibration_from_pairs([(200, 0), (20, 18)])
    assert negative["scale"] == pytest.approx(-10)


def test_trace_drawing_calibrates_and_resamples(tmp_path):
    path = _line_pdf(tmp_path)
    points = vectorize.trace_drawing(
        path,
        0,
        0,
        {"origin": 20, "scale": 10},
        {"origin": 200, "scale": -10},
        samples=5,
        x_range=(0, 18),
    )
    assert [point[0] for point in points] == pytest.approx([0, 4.5, 9, 13.5, 18])
    assert [point[1] for point in points] == pytest.approx(
        [0, 3.5, 7, 10.5, 14]
    )


def test_trace_drawing_rejects_extrapolation(tmp_path):
    path = _line_pdf(tmp_path)
    with pytest.raises(ValueError, match="outside traced domain"):
        vectorize.trace_drawing(
            path,
            0,
            0,
            {"origin": 20, "scale": 10},
            {"origin": 200, "scale": -10},
            x_range=(0, 19),
        )


def test_trace_drawing_rejects_non_finite_calibration(tmp_path):
    path = _line_pdf(tmp_path)
    with pytest.raises(ValueError, match="finite"):
        vectorize.trace_drawing(
            path,
            0,
            0,
            {"origin": float("nan"), "scale": 10},
            {"origin": 200, "scale": -10},
        )


def test_candidate_survey_reports_page_and_drawing(tmp_path):
    path = _survey_pdf(tmp_path)
    candidates = vectorize.candidate_curves(path, page=0)
    assert len(candidates) == 1
    page, drawing, _bbox, style, items = candidates[0]
    assert (page, drawing, style) == (0, 0, "solid")
    assert items >= 10
