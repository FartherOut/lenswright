# lenswright roadmap

Status: generic toolkit for user-created profiles and presets.

## Completed

- Added optional datasheet metadata for applications, mount, spectral range,
  coatings, MTF information and extensible notes, with validation and family
  inheritance. Descriptive metadata remains separate from rendering presets.

## Phase 0 — Compatibility survey

- Inspect the `spektrafilm-8bf` preset codec, parameter defaults, validator ranges,
  and lens-effect equations.
- Record the portable preset envelope and the distinction between a complete
  preset and a patch.

## Phase 1 — Python package and vector route

- Provide a project-local Python package with NumPy, SciPy, and PyMuPDF.
- Survey curve-like vector paths, flatten lines and cubics, select a chart
  explicitly, calibrate axes, and retain provenance.
- Use lenswright's own Python modules and direct dependencies.

## Phase 2 — Generic profile schema and validation

- Validate lens metadata, source citations, chart calibration, curve locators,
  aperture keys, and complete parameter packages.
- Source metadata uses PDF basenames and runtime-only input paths.
- Distinguish measured (`sheet`) data from inferred (`modelled`) data and require
  an explanation for inferred values.

## Phase 3 — Fitting and preset generation

- Fit distortion and vignetting to the current plug-in equations while retaining
  raw traces, fit reports, and per-point residuals.
- Generate one complete preset per aperture from the packaged factory base or an
  explicitly supplied base preset. Family records generate per focal length and
  aperture, with exact choices only.
- Effects without a justified mapping use neutral defaults.

## Phase 4 — Synthetic validation

- Test vector extraction with generated PDFs.
- Test profile and preset validation with synthetic profiles.
- Test numerical fitting with synthetic curves; generate test inputs at runtime.

## Planned

- Add reviewed, user-supplied chart specifications for additional datasheets.
- Add host-level import, GPU signature, and visual render tests.
- Review compatibility data and attribution whenever the plug-in revision changes.
- Consider a built-in lens library only as a separate, explicitly requested feature.

## Documentation and release

- Maintain `../README.md`, this roadmap, `REPORT.md`, `CREDITS.md`, and the
  project licence notices.
- Profiles and presets are user-created outputs.
- Visual fidelity requires separate host testing.
