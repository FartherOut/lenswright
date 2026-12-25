# lenswright implementation report

Date: 2026-12-25
Project: `lenswright` 0.1.0
Proof of concept: Leica Summicron-M 35 mm f/2 ASPH.

## 1. Summary

`lenswright` now provides a Python workflow for reading vector datasheet charts,
keeping their provenance, fitting the current `spektrafilm-8bf` lens controls,
and writing complete preset JSON files. The included Leica build produces:

- `profiles/leica_summicron_m_35mm_f2_asph.json` — metadata, four raw vector
  traces, calibration, fit reports, and three complete aperture packages;
- `presets/leica_summicron_m_35mm_f2_asph_f2.json`;
- `presets/leica_summicron_m_35mm_f2_asph_f2.8.json`;
- `presets/leica_summicron_m_35mm_f2_asph_f5.6.json`.

The plugin's own C preset codec accepted and bit-exactly round-tripped the factory
base and all three generated presets. Python tests and Ruff pass. This is a
codec-compatible development PoC, not a claim of measurement-grade optical
simulation or a completed visual host test.

## 2. Compatibility authority and decisions

The read-only compatibility reference was
`/home/master/Projects/spektrafilm-8bf` at commit `a3c4890` on `dev`:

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
the C reader. Consequently, lenswright emits a complete factory-based preset,
not a patch. The packaged `src/lenswright/data/factory_preset.json` was emitted
by `sf_params_init` and `sf_preset_write` in a temporary external harness.

`stockwright` was used only as a reference for PyMuPDF vector extraction,
axis calibration, and provenance patterns. It is not a runtime dependency, and
its film-stock conversion logic was not copied. Both reference repositories
were left unchanged.

## 3. Source survey

Sources were read from the local tree
`/home/master/Projects/temp/spektrafilm_sources/lenses/`. Paths below are
relative to that root.

| Candidate | Source and observed content | Decision |
|---|---|---|
| Zeiss Planar T* 1.4/50 ZF | `35mm/slr/zeiss_z/planar_14_50_en.pdf`; two pages with specifications, MTF, relative illuminance, and distortion performance data. | Useful future candidate; requires chart-specific calibration and a 35 mm format mapping. |
| Leica Summicron-M 35 mm f/2 ASPH. | `35mm/rangefinder/leica/Summicron-M 35 mm ASPH II Technical Data_en.pdf`; seven pages, vector Relative Distortion and three vignetting curves, MTF, format and 11-blade metadata. | **Selected PoC.** Best combination of traceable distortion/vignetting data and complete lens metadata. The printed title says ASPH.; the filename says ASPH II. |
| Schneider G-Claron | `large_format/schneider/g_claron.pdf`; three-page German reproduction-optics brochure with optical/table information. | Not selected; extracted text did not provide a ready-made distortion/vignetting chart set. |
| Sony Planar T* FE 50mm F1.4 ZA | `35mm/mirrorless/sony_fe/sony/SEL50F14Z_mksp.pdf`; two-page brochure/specification sheet, including 11-blade circular aperture and marketing references to distortion/CA. | Metadata candidate only at this stage; no measured distortion/vignetting curves were identified in the extracted text. |
| Contax Planar T* 2/80 | `medium_format/contax_645/Planar2_80mm_e.pdf`; two pages with MTF, relative illuminance `E`, and distortion `V` charts. The text explicitly defines positive `V` as pincushion and negative `V` as barrel. | Good future candidate, but medium-format geometry must be mapped before fitting the full-frame-oriented shader controls. |

## 4. Leica vector traces

The selected PDF has seven pages. PDF page 4 is PyMuPDF page index `3`; the
profile records both conventions to avoid off-by-one errors.

| Chart | Drawing | Style | Data meaning | Samples |
|---|---:|---|---|---:|
| Relative Distortion | 31 | solid | image height `Y'` in mm versus relative distortion in percent | 48, x = 0…21 mm |
| Vignetting f/2 | 88 | dashed | image height versus relative illuminance; 100% means no vignetting | 48, x = 0…21 mm |
| Vignetting f/2.8 | 90 | dashed | same | 48, x = 0…21 mm |
| Vignetting f/5.6 | 92 | solid | same | 48, x = 0…21 mm |

The dashed distortion paths on page 4 are grid lines; drawing 31 is the solid
Relative Distortion curve. The calibration uses grid/tick-mark positions, not
text-label centres. The profile stores the page-coordinate mapping
`page = origin + scale * data` for each axis. Each aperture curve also carries
its own source page/index, drawing index, style, and origin; shared axis
calibrations remain on the parent chart.

The datasheet text mentions a 21.6 mm full-frame diagonal image height, while
the plotted curves end at 21.0 mm. The profile records both values. Fits and
reported errors cover only the traced 0–21 mm domain; behavior at the extreme
corner is an extrapolation of the selected plugin model, not an additional
measurement.

## 5. Fits and approximation errors

### Distortion

The fit uses the shader's inverse map
`source = real / (1 + k1*r^2 + k2*r^4 + k3*r^6)`, with radius normalised by the
full-frame half-width of 18 mm. The record explicitly interprets `Y'` as real
image height and `D = (real - ideal) / ideal`; therefore the inverse denominator
is `1 + D` at the plotted coordinate. This convention is stored in the profile
so another sheet with a different abscissa definition can be refit honestly.

| Coefficient | Value |
|---|---:|
| `distortion_k1` | -0.004942270 |
| `distortion_k2` | 0.007591471 |
| `distortion_k3` | 0.000378272 |

Distortion fit RMSE is **0.000516 mm**, maximum absolute error **0.001085 mm**,
and edge error **-0.000860 mm** over the traced domain. The profile includes
the design rank, measured/predicted radii, and all 48 per-point residuals in
`fits.distortion.residuals_mm`. These are fit errors, not a guarantee of optical
accuracy outside that domain.

### Vignetting

The vignette fit compares relative illuminance along the full-frame diagonal.
It uses roundness 1, cat's-eye 0, natural cos⁴ falloff with nominal focal length
35 mm, and the aperture-specific f-number. Amount, midpoint, softness,
mechanical falloff, and edge darkening are fitted inside the actual plugin
ranges. Errors below are percentage points of relative illuminance.

| Aperture | Amount | Midpoint | Softness | Mechanical | Edge | RMSE | Max error | Edge measured → fitted |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| f/2 | 0.725664224 | 0.381610891 | 1.0 | 0.798693859 | 1.0 | 4.3898 | 10.3004 | 25.1804% → 27.4474% |
| f/2.8 | 0.944404230 | 0.798793955 | ≈1.0 | 0.377039477 | 0.620659258 | 0.4305 | 1.4451 | 42.7852% → 41.8980% |
| f/5.6 | 0.992943808 | 0.978101822 | 0.968683010 | 0.649932603 | 0.529809119 | 0.5637 | 1.2891 | 51.7170% → 50.4280% |

The wide-open f/2 approximation is visibly less accurate than the stopped-down
fits. This is retained as an explicit limitation: E1 combines a small set of
falloff shapes with `max()`, and the one-dimensional datasheet graph does not
provide enough information to reproduce every radial and angular detail exactly.
Each vignette fit includes all 48 per-point residuals in `residuals_percent`,
along with measured and predicted percentages. The raw traces in the profile
remain the authoritative source data.

## 6. Generated preset contents

Each aperture package contains the complete lens-effects parameter set. Distortion
and vignetting are enabled; bokeh, chromatic aberration, coma, and swirl remain
at their neutral/off defaults. The 11-blade diaphragm is retained in `lens` metadata
but is not used to invent a bokeh preset. Non-lens fields come from the packaged
factory look, so loading a preset does not inherit a previous look.

## 7. Validation performed

- `.venv/bin/pytest -q` — **21 passed**.
- `.venv/bin/ruff check src tests` — **all checks passed**.
- `.venv/bin/lenswright validate profiles/leica_summicron_m_35mm_f2_asph.json` —
  **OK**.
- A temporary C harness outside both reference repositories compiled against
  the plugin's `params.c`, `preset.c`, and colour shim. It performed
  `sf_preset_read` → `sf_params_validate` → `sf_preset_write` →
  `sf_preset_read` → `sf_params_validate`, followed by a bit-exact block
  comparison. The factory preset and all three generated presets passed.
- `spektrafilm-8bf` remained clean on `dev...origin/dev`; `stockwright` remained
  clean on its pre-existing `main...origin/main [ahead 8]` state.

Not performed: GPU image renders, visual comparison against the datasheet, or
import testing in Photoshop/Affinity. Codec compatibility does not establish
visual fidelity.

## 8. Datasheet-representable framework gaps

1. **Lens MTF:** page 3 contains MTF graphs, but the plugin has scanner MTF/USM
   controls, not a lens-MTF preset field. They are listed as unmapped, not
   incorrectly copied into `scan_mtf50_lpmm`.
2. **Effective distortion:** the page 4 effective-distortion grid is two
   dimensional. The current radial k1/k2/k3 model can fit only the Relative
   Distortion curve, not the full grid.
3. **Vignette expressiveness:** E1's raised-cosine/natural/mechanical/edge model
   cannot exactly represent every measured radial curve, especially f/2. Exact
   lookup or polynomial vignetting would require a plugin model change.
4. **Aberrations and defocus:** the Leica sheet does not supply calibrated bokeh,
   lateral/axial CA, coma, or Petzval swirl measurements. Those effects stay off.
   A blade count is not a complete defocus model.
5. **Focus and depth:** datasheet focus/depth tables do not provide a per-object
   depth map for the plugin's field-curvature/defocus controls.
6. **Format dependence:** the shader's natural-falloff world is 36 × 24 mm. Other
   formats, including the medium-format candidates, need an explicit mapping
   before their charts can be transferred safely.
7. **Coordinate conventions:** datasheet forward distortion and the shader's
   inverse sampling map are not interchangeable. The fit record must retain the
   convention, normalisation, and sign.
8. **Built-in library integration:** external presets need no plugin edit. Adding
   a new built-in lens-combo entry would require a separate plugin change and
   attribution/licence review.
9. **Raster fallback:** PdfCraft rendering was unavailable because the current
   model cannot read images. The current route is vector PDF extraction with
   manual chart selection, not automatic screenshot OCR.

## 9. Reproduction

From this directory, with the local virtual environment installed:

```sh
.venv/bin/lenswright build-leica \
  '/home/master/Projects/temp/spektrafilm_sources/lenses/35mm/rangefinder/leica/Summicron-M 35 mm ASPH II Technical Data_en.pdf' \
  --profile profiles/leica_summicron_m_35mm_f2_asph.json \
  --presets presets

.venv/bin/lenswright validate profiles/leica_summicron_m_35mm_f2_asph.json
.venv/bin/lenswright generate profiles/leica_summicron_m_35mm_f2_asph.json \
  --output presets
.venv/bin/pytest -q
.venv/bin/ruff check src tests
```

The default builder uses seeded global plus multi-start fitting. `--local-fit`
is a faster development option but can select a different local approximation;
the checked-in artifacts were generated with the default search.

## 10. Credits

See `CREDITS.md`, `LICENSE-DATA.md`, and `CHANGELOG.txt`. Manufacturer facts are
cited for provenance; the datasheet remains copyright its maker. The compatibility
preset contract was inspected from spektrafilm-8bf's C/C++ sources (FartherOut),
with OFX parameter/GPU lineage where applicable; it is not attributed to Andrea
Volpato's Python reference. The vector approach is adapted from stockwright's
GPL-licensed reference code. Stockwright's film/paper profile schema and
Andrea-derived data notices are separate from lenswright's lens profile schema.
