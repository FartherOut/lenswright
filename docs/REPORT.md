# lenswright implementation report

Status: generic toolkit for user-supplied source documents and user-created
profiles and presets.

## 1. Summary

lenswright provides a Python workflow for reading vector datasheet charts, keeping
their provenance, fitting the current `spektrafilm-8bf` lens controls, and writing
complete preset JSON files. The package and its tests use generic lens records and
synthetic data.

## 2. Compatibility authority and decisions

The compatibility reference is `spektrafilm-8bf` at commit `a3c4890` on `dev`:

- `hosts/ps8bf/src/preset.c`: preset envelope and field-by-field JSON codec;
- `hosts/ps8bf/src/params.h` and `params.c`: parameter block version 36,
  defaults, and validator ranges;
- `hosts/ps8bf/src/sf_gui_imgui.cpp`: built-in lens-profile behavior and the
  distinction between a combo profile and an external saved preset;
- `spektra-core/gpu/shaders/SpektraDistortion.comp`: inverse radial distortion
  coordinates and sign convention;
- `spektra-core/gpu/shaders/SpektraEffects.comp`: film gate and vignette
  equations.

The preset envelope is `{"format":"spektrafilm-preset","version":1,"params":{...}}`.
Missing fields are initialized to factory defaults; unknown keys are ignored by
the C reader. lenswright emits a complete factory-based preset. The packaged
`src/lenswright/data/factory_preset.json` supplies the generic base for preset
generation.

## 3. Vector tracing and provenance

The route uses PyMuPDF vector content:

- `survey` lists curve-like paths with page and drawing indices;
- `trace` reads one explicitly selected drawing;
- axis calibration is supplied explicitly from the source sheet;
- page and drawing indices are zero-based, while stored page numbers are 1-based;
- source metadata stores a PDF basename; input paths remain runtime-only.

A chart marked `origin: sheet` identifies its page, drawing where applicable,
style, and axis calibration. A chart marked `origin: modelled` includes a method
explaining the inference. Chart selection and axis calibration are explicit user
inputs.

## 4. Fitting and preset generation

Distortion and vignetting fits use the current plug-in equations and retain the
raw points, fit reports, and per-point residuals. The fits are bounded
approximations inside the plug-in's parameter ranges. Optional native-image
metadata selects a uniform radial map from the native frame diagonal or
image-circle radius to the output diagonal. Native fits exclude measured points
outside that domain and report the exclusion count; they do not interpolate new
points or infer a format from focal length. Records without metadata keep the
legacy 35 mm equations.

`generate` starts from the packaged factory preset, or from an explicitly supplied
`--base` preset, and overlays each aperture's complete lens package on that base
look. Family records use the same complete packages for each discrete focal-length
variant and aperture. Effects without a justified mapping use neutral defaults.
There is no interpolation or extrapolation between focal lengths.

## 5. Validation

The test suite generates its inputs at runtime:

- vector extraction tests use generated PDFs;
- profile tests cover provenance, calibration, aperture keys, family focal
  variants, and parameter validation with synthetic profiles and families;
- preset tests cover complete factory-based overlays for single lenses and
  focal-length families;
- metadata tests cover descriptive datasheet fields, validation, family
  inheritance and the boundary between source metadata and generated presets;
- numerical tests cover the fitting equations with synthetic curves.

Run the checks from the repository root:

```sh
.venv/bin/pytest
.venv/bin/ruff check src tests
```

Visual fidelity requires separate host import and render testing.

## 6. Known limitations

- Lens MTF, effective two-dimensional distortion, and measured aberration or
  defocus data require separate plug-in controls or mappings.
- The radial vignette model covers a bounded set of falloff shapes; exact
  reproduction may require a different model.
- Native frame and image-circle mappings are explicit metadata; a mismatched
  output aspect ratio still requires an intentional crop or gate choice.
- Automatic chart identification is left to explicit user selection.
- Descriptive metadata such as intended application, mount and spectral range is
  retained for research and cataloguing, but does not enable spectral rendering,
  application filtering or NIR simulation in the plug-in.

## 7. Reproduction with user data

Supply a profile created from the user's own source material:

```sh
.venv/bin/lenswright validate /path/to/profile.json
.venv/bin/lenswright generate /path/to/profile.json --output /path/to/presets
```

The generic workflow uses the user's profile path and output directory.

## 8. Credits

See `CREDITS.md`, `../LICENSE-DATA.md`, and `../CHANGELOG.txt`. External source
documents remain the property of their respective makers; their attribution and
licence notices should be retained when user data is redistributed.
