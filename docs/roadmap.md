# lenswright roadmap

Status: generic toolkit for user-created lens profiles.

## Completed

- Added optional datasheet metadata for applications, mount, spectral range,
  coatings, MTF information and extensible notes, with validation and family
  inheritance. Descriptive metadata remains separate from plug-in parameters.
- Added `lenswright-family` version 1 records with explicit discrete
  focal-length variants and manufacturer metadata.
- Removed lens-preset production from lenswright. The plug-in's normal preset
  system is unchanged.

## Phase 0: Compatibility survey

- Inspect the `spektrafilm-8bf` parameter defaults, validator ranges and
  lens-effect equations.
- Record the lens profile and aperture package contract.

## Phase 1: Python package and vector route

- Provide a project-local Python package with NumPy, SciPy, and PyMuPDF.
- Survey curve-like vector paths, flatten lines and cubics, select a chart
  explicitly, calibrate axes, and retain provenance.
- Use lenswright's own Python modules and direct dependencies.

## Phase 2: Generic profile schema and validation

- Validate lens metadata, source citations, chart calibration, curve locators,
  aperture keys, and complete parameter packages.
- Source metadata uses PDF basenames and runtime-only input paths.
- Distinguish measured (`sheet`) data from inferred (`modelled`) data and require
  an explanation for inferred values.

## Phase 3: Fitting and profile data

- Fit distortion and vignetting to the current plug-in equations while retaining
  raw traces, fit reports, and per-point residuals.
- Preserve exact focal-length and aperture choices in single-lens and family
  profiles.
- Effects without a justified mapping use neutral defaults in the profile data.

## Phase 4: Synthetic validation

- Test vector extraction with generated PDFs.
- Test profile, family and parameter validation with synthetic data.
- Test numerical fitting with synthetic curves; generate test inputs at runtime.

## Planned

- Add reviewed, user-supplied chart specifications for additional datasheets.
- Add host-level import, GPU signature, and visual render tests.
- Review compatibility data and attribution whenever the plug-in revision changes.
- Consider a built-in lens library only as a separate, explicitly requested feature.

## Documentation and release

- Maintain `../README.md`, this roadmap, `REPORT.md`, `CREDITS.md`, and the
  project licence notices.
- Profiles are user-created outputs. The plug-in's normal preset system is
  separate and outside lenswright's scope.
- Visual fidelity requires separate host testing.
