"""Optional integration check against a caller-supplied Leica source."""

import os
from pathlib import Path

import pytest

from lenswright.poc import (
    CHART_PAGE_INDEX,
    CHART_X_RANGE,
    DISTORTION_X,
    DISTORTION_Y,
    VIGNETTING_X,
    VIGNETTING_Y,
)
from lenswright.vectorize import trace_drawing

SOURCE = os.environ.get("LENSWRIGHT_LEICA_PDF")


@pytest.mark.skipif(
    not SOURCE or not Path(SOURCE).exists(),
    reason="local Leica datasheet is not available",
)
def test_leica_vector_charts_are_traceable():
    assert SOURCE is not None
    source = Path(SOURCE)
    distortion = trace_drawing(
        str(source),
        CHART_PAGE_INDEX,
        31,
        DISTORTION_X,
        DISTORTION_Y,
        x_range=CHART_X_RANGE,
    )
    assert distortion[0] == [0.0, 0.0]
    assert distortion[-1][0] == pytest.approx(21.0)
    assert distortion[-1][1] == pytest.approx(0.82494, abs=1e-5)
    for drawing, expected_edge in ((88, 25.180369), (90, 42.785208), (92, 51.717024)):
        curve = trace_drawing(
            str(source),
            CHART_PAGE_INDEX,
            drawing,
            VIGNETTING_X,
            VIGNETTING_Y,
            x_range=CHART_X_RANGE,
        )
        assert curve[-1][1] == pytest.approx(expected_edge, abs=1e-5)
