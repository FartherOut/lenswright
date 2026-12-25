# lenswright roadmap

Status: 2026-12-25. The proof of concept is implemented; the broader lens
library and visual host testing remain planned.

## Phase 0 — Read-only compatibility survey (complete)

- Inspect `spektrafilm-8bf` at commit `a3c4890` (`dev`), especially
  `hosts/ps8bf/src/preset.c`, `params.h`, `params.c`, the GUI lens-profile
  table, and the distortion/effects shaders.
- Record the preset envelope (`spektrafilm-preset`, version 1), parameter-block
  version 36, factory defaults, recognized lens keys, and validator ranges.
- Confirm that presets start from factory defaults when read; they are complete
  looks, not patches. Unknown keys are ignored by the plugin codec.
- Keep `spektrafilm-8bf` and `stockwright` read-only. Use `stockwright` only as
  a reference for vector tracing and provenance patterns.

## Phase 1 — Python project and vector route (complete)

- Create a project-local virtual environment and Python package with NumPy,
  SciPy, PyMuPDF, pytest, and Ruff.
- Adapt the stockwright-style vector-path extraction approach: survey curve-like
  strokes, flatten lines/cubics, select a chart explicitly, calibrate axes, and
  retain provenance.
- Do not depend on `stockwright` at runtime and do not use its film-stock
  conversion logic.
- PdfCraft raster rendering was unavailable because the current model cannot
  read images. The PoC therefore uses vector PDF content, not screenshot tracing.

## Phase 2 — Source survey and lens curation (PoC complete; library planned)

- Survey a local collection of manufacturer datasheets. Keep only PDF filenames
  in portable project metadata; supply input locations at runtime.
- Compare candidate sheets for usable distortion, vignetting, MTF, aperture,
  format, and optical metadata.
- Select **Leica Summicron-M 35 mm f/2 ASPH.** for the first profile because its
  vector sheet contains relative distortion and f/2, f/2.8, and f/5.6
  relative-illuminance curves.
- Record lens metadata separately from fitted effects. Do not infer unsupported
  bokeh, CA, coma, or swirl values from a blade count or marketing text.
- Expand to other manufacturers only after a sheet-specific chart specification
  and format mapping have been reviewed.

## Phase 3 — Trace and validate datasheet charts (PoC complete)

- Trace the Leica Relative Distortion curve and three vignetting curves on PDF
  page 4 (PyMuPDF page index 3).
- Store 48 calibrated samples per curve, per-curve drawing indices, dash/solid
  style, axis calibration, source document, and 1-based/0-based page conventions.
- Preserve the raw traces and per-point fit residuals even where a plugin fit is
  approximate.
- Add reusable provenance/schema validation and synthetic-PDF tests.
- Future: add reviewed chart-specification files and batch tracing for additional
  datasheets; automatic curve identification is intentionally not trusted.

## Phase 4 — Map and fit the plugin models (PoC complete; gaps documented)

- Fit distortion to the shader's inverse `k1/k2/k3` radial denominator, with the
  datasheet convention and normalisation recorded.
- Fit vignetting to the E1 raised-cosine/natural/mechanical/edge equations using
  only valid plugin ranges. Use nominal 35 mm focal length and each preset's
  f-number for the natural/mechanical terms.
- Report RMSE, maximum error, and edge error in source units.
- Keep unsupported data unmapped: lens MTF is not scanner MTF; the effective
  distortion grid is not a radial polynomial; blade count alone does not specify
  a defocus look.
- Future plugin-side work, if exact representation is required: a general
  polynomial/lookup vignette model, full 2D distortion data, lens MTF, and
  measured aberration/defocus models. These are not silently emulated by
  lenswright.

## Phase 5 — Generate compatible presets (complete)

- Package the factory preset emitted by the plugin's own C codec.
- Generate one complete preset for each Leica aperture: f/2, f/2.8, and f/5.6.
- Overlay the complete lens package on a deep copy of the factory base so no
  previous film, grain, or lens settings leak into a loaded look.
- Write outputs under `presets/`; no plugin source edit is needed to load these
  external presets.

## Phase 6 — Validate (Python and C codec complete; visual tests planned)

- Run pytest (21 tests) and Ruff.
- Validate profile structure, provenance, parameter types, ranges, and complete
  aperture packages.
- Compile a temporary external harness against the plugin's own C codec and
  require read → validate → write → read → validate → bit-exact round trip for
  the factory preset and every generated preset.
- Planned: render test charts and inspect distortion direction, vignette shape,
  and aperture-specific appearance in the actual host; test Photoshop/Affinity
  preset import where available. Codec acceptance is not a visual fidelity claim.

## Phase 7 — Library expansion and host integration (planned)

- Add more lenses only with traceable measurements and explicit format/focus
  assumptions.
- Consider a built-in lens-combo entry only if separately requested; external
  presets already work without changing the GUI table.
- Add GPU signature tests and host-level import/render tests.
- Review data/code licences and attribution before redistributing a library.

## Phase 8 — Documentation and release (in progress)

- Maintain `README.md`, this roadmap, `REPORT.md`, credits, and data-licence
  notices.
- Record the inspected plugin revision and regenerate compatibility data when
  that revision changes.
- Publish only after visual tests and licence review; the current PoC is a
  development artifact, not a claim of measurement-grade optical simulation.
