> [!NOTE]
>
> This is a 100% AI agent coded project (except parts of this readme), developed on local hardware running open weight models in OpenCode.

# lenswright

lenswright is a companion application that creates and adapts lens profiles for the
[spektrafilm-8bf](https://github.com/FartherOut/spektrafilm-8bf) plug-in, a
film-simulation plug-in for Affinity and other hosts that load Photoshop 8BF
plug-ins. It authors lens records from user-supplied manufacturer datasheets,
traces vector charts, fits the plug-in's distortion and vignette controls, and
writes complete preset JSON files. A finished preset can be loaded as an external
spektrafilm preset without touching any C++ or shader code.

lenswright is a generic toolkit: users supply source documents and create their
own profiles and presets.
The preset contract and compatibility target come from spektrafilm-8bf (FartherOut);
the vector tracing and provenance approach is adapted from stockwright (FartherOut).
Full attributions are in `docs/CREDITS.md`.

## Setting up

Python 3.12 or newer and git are required.

**Windows (PowerShell):**

```powershell
# Python from python.org (tick "Add to PATH"), Git from git-scm.com
git clone https://github.com/FartherOut/lenswright.git
cd lenswright
py -m venv .venv
.venv\Scripts\pip install -e .
.venv\Scripts\Activate.ps1
# if PowerShell refuses the script: Set-ExecutionPolicy -Scope Process RemoteSigned
```

**Arch Linux (fish):**

```fish
sudo pacman -S --needed python git
git clone https://github.com/FartherOut/lenswright.git
cd lenswright
python -m venv .venv
.venv/bin/pip install -e .
source .venv/bin/activate.fish
```

**Debian-based Linux (bash):**

```bash
sudo apt install python3-venv git
git clone https://github.com/FartherOut/lenswright.git
cd lenswright
python3 -m venv .venv
.venv/bin/pip install -e .
source .venv/bin/activate
```

Activation lasts for that terminal only; run it again after opening a new
one. Without it, prefix commands with `.venv\Scripts\` / `.venv/bin/`.

## Usage

Every record ends the same way: `lenswright validate` checks a single-lens or
family record, and `lenswright generate` writes complete spektrafilm presets.
A single-lens record produces one preset per aperture. A family record produces
one preset per focal length and aperture; `--focal-length` limits generation to
one variant. The routes differ only in where the record comes from.

**From a user-supplied manufacturer datasheet**, the main route:

```
lenswright survey sheet.pdf
lenswright trace sheet.pdf --page <n> --drawing <n> \
  --x-origin <v> --x-scale <v> --y-origin <v> --y-scale <v> > points.json
```

`survey` lists the vector curve-like paths of the PDF, each with its page and
drawing index; `trace` reads the exact vector path you select and calibrates the
axes from the sheet's own tick labels. Page and drawing indices are zero-based,
matching PyMuPDF. Paste the traced points into a profile record, cite the document
and page, and mark anything the sheet does not print as `modelled` with a method
string. Then:

```
lenswright validate profiles/my_lens.json
lenswright generate profiles/my_lens.json --output presets
```

`generate` starts from the packaged factory preset, or from an explicitly supplied
`--base` preset, and overlays each aperture's complete lens package on that base
look. Source metadata stores the PDF basename; input paths remain runtime-only.

Family records use `lenswright-family` version 1. They have an explicit
manufacturer and discrete `focal_length_mm` variants. Each variant wraps a
complete `lenswright-profile` version 1 record, preserving its charts, fits and
provenance. Existing version 1 records remain valid. Focal lengths and apertures
are exact choices; lenswright does not interpolate or extrapolate between them,
and continuous zoom ranges are not covered.

### Native image geometry

A profile can include an optional `native_image` object at profile or family
level. It records `mapping` (`frame` or `image_circle`), `frame_width_mm`,
`frame_height_mm`, `aspect_ratio`, and `image_circle_radius_mm`. An image-circle
mapping requires a positive radius. The aspect ratio must agree with the frame
dimensions. Variant metadata overrides the family default.

Native distortion and vignette fits use a uniform radial map from the native
frame diagonal, or the image-circle radius, to the output diagonal. Fits retain
only measured points inside that native radial domain and report the excluded
source sample count. The original chart points remain unchanged. No format is
inferred from focal length. Records without metadata retain the legacy 35 mm
coordinates, and generated presets restore those defaults rather than inherit
native geometry from a previous look.

For a family, `preset` also accepts `--focal-length <mm>` to select one variant:

```
lenswright preset profiles/my_family.json 2.8 --focal-length 210
```

### Datasheet metadata

Profiles and families can include an optional `metadata` object for descriptive
information collected from datasheets. It is validated and retained in the JSON
record, but is not copied into generated presets or used to change lens
parameters. Existing version 1 records do not need this object.

Common fields include:

- `applications`: a list of intended uses, such as `photography` or
  `machine_vision`; multiple applications are allowed.
- `mount` and `sensor_format`: the lens mount and intended image format.
- `image_circle_diameter_mm`: the declared image-circle diameter.
- `spectral_range_nm`: an object with `min` and `max` wavelengths in nanometres.
- `coatings`: a list of coating descriptions. These are descriptions, not proof
  of NIR or SWIR performance.
- `magnification` and `working_distance_mm`: objects with `min` and `max` values.
- `numerical_aperture`: a positive numerical aperture value.
- `mtf`: optional availability, spatial-frequency units, orientations and notes.
- `spectral_transmission`: optional provenance and wavelength/transmission points.
  Transmission values must be between 0 and 1 and wavelengths must increase.
- `optical_notes`, `mechanical_notes` and `notes`: additional source notes.
- `extensions`: an object for manufacturer-specific or future metadata.

Unknown metadata keys are retained as extension data. They have no rendering
meaning until a consumer explicitly defines one. Family metadata can be
overlaid with variant metadata using `lenswright.metadata.resolve_metadata`;
variant fields replace the corresponding family fields without modifying either
record.

A single-lens record may also have a top-level `manufacturer` string. The
plug-in already uses this field for lens-list grouping, so adding it to a record
can place that lens in the appropriate manufacturer section without any plug-in
code change.

See [REPORT.md](docs/REPORT.md) for the implementation notes and limitations, and
[roadmap.md](docs/roadmap.md) for the planned work.

## Data sources and provenance

- **spektrafilm-8bf** (FartherOut): the compatibility authority for the preset
  envelope, parameter names and ranges, factory defaults, and lens controls. Its
  parameter/GPU lineage includes spektrafilm OFX (Aedan Diez), where applicable.
- **stockwright** (FartherOut): vector-path extraction, explicit axis calibration,
  and provenance-validation patterns; GPL-3.0-or-later.
- **User-supplied datasheets**: each profile cites its source document and page.
  Datasheets and their graphics remain copyright their respective makers; users
  retain the relevant attribution and licence notices.

Digitised chart expressions, fit reports, and generated lens profiles/presets are
CC BY-SA 4.0 when created by lenswright. Full attributions: `docs/CREDITS.md`;
data terms: `LICENSE-DATA.md`.

## Licence

Code is GPL-3.0-or-later (`LICENSE`). Digitised chart expressions, fit reports, and
generated lens profiles/presets are CC BY-SA 4.0 (`LICENSE-DATA.md`) when created
by lenswright; user-supplied datasheets remain their makers' property. Derived
profiles should credit the relevant datasheet and note any changes.

## Layout

```
profiles/            user-created lens profile JSON
presets/             user-generated complete spektrafilm presets
src/lenswright/      the package: schema, digitize, vectorize, fit, plugin, cli
tests/               synthetic structural, fitting, and preset tests
docs/                generic roadmap, implementation report, and credits
```

## Development

```
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest
.venv/bin/ruff check src tests
```

The `dev` extra adds pytest and ruff, the tools the test suite and linting need.
The tests generate synthetic PDFs and profiles at runtime.
