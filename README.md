# lenswright

`lenswright` is a local Python toolkit for turning manufacturer lens datasheets
into provenance-preserving lens records and compatible `spektrafilm-8bf` presets.
It is deliberately independent of the plugin checkout at runtime: the plugin's
current C sources are the compatibility reference, while the JSON contract and
factory base are packaged with this project.

## Proof of concept

The included record is the **Leica Summicron-M 35 mm f/2 ASPH.** (the PDF's
printed title; the filename includes `ASPH II`). Its vector charts provide
relative distortion and relative illuminance at f/2, f/2.8, and f/5.6. The
record retains the traced points, calibration, and per-point fit residuals, and
the generated presets contain explicitly fitted approximations for the plugin's
radial distortion and vignette controls. Source metadata stores only the PDF
basename; local input paths are used for tracing but are never serialized.

The datasheet does not provide enough measurements to justify bokeh, chromatic
aberration, coma, or Petzval swirl settings. Those effects remain at factory
neutral values; the 11-blade diaphragm is metadata, not a reason to invent a
bokeh effect. MTF is not mapped to the plugin's scanner MTF control.

## Commands

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[dev]'
.venv/bin/lenswright --help
.venv/bin/lenswright validate profiles/leica_summicron_m_35mm_f2_asph.json
.venv/bin/lenswright generate profiles/leica_summicron_m_35mm_f2_asph.json \
  --output presets
.venv/bin/pytest
```

`trace` exposes the vector-PDF route for a manually selected chart. Page
indices are zero-based, matching PyMuPDF and stockwright. A chart must be selected
with an explicit drawing/path and axis calibration; lenswright does not guess
which printed curve is which.

See [roadmap.md](roadmap.md) for the planned phases and
[REPORT.md](REPORT.md) for the source survey, fit results, validation, and
framework gaps.
