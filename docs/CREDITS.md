# Credits and attributions

## spektrafilm-8bf

FartherOut / spektrafilm-8bf, <https://github.com/FartherOut/spektrafilm-8bf>.
Compatibility reference for the preset envelope, parameter names and ranges,
factory defaults, and lens controls. The inspected revision is `a3c4890` on `dev`
(parameter block version 36). The parameter/GPU lineage includes Aedan Diez's
spektrafilm OFX, <https://github.com/chaert-s/spektrafilm-ofx>.

## spektrafilm

Andrea Volpato, <https://github.com/andreavolpato/spektrafilm>.
Upstream source for film/paper profile data and modeling. The packaged factory
preset uses the spektrafilm-8bf factory defaults, including stock identifiers;
retain the applicable upstream notices for any reused film/paper data.

## stockwright

FartherOut / stockwright, <https://github.com/FartherOut/stockwright>.
Vector-path survey, cubic flattening, explicit axis calibration, and
provenance-validation patterns adapted from stockwright's GPL-3.0-or-later code.

## PyMuPDF

Artifex Software, <https://github.com/pymupdf/PyMuPDF>.
Direct runtime dependency for reading vector PDF content. Licensed AGPL-3.0 or
under a commercial licence; used as a library. See the upstream project for the
applicable licence terms.

## User-supplied source documents

Users provide manufacturer datasheets and create their own profiles. Each profile
cites its source document and page; datasheets and their graphics remain the
property of their respective makers.

## lenswright

FartherOut, 2026. Project code is GPL-3.0-or-later; see `../LICENSE`. Project-created
digitised chart expressions, fit reports, and generated lens profile/preset data
carry the CC BY-SA 4.0 notice in `../LICENSE-DATA.md`. Changes are recorded in
`../CHANGELOG.txt`.
