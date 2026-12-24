# Credits and attributions

## spektrafilm

Andrea Volpato, <https://github.com/andreavolpato/spektrafilm>.

lenswright treats the current `spektrafilm-8bf` C/C++ sources as the compatibility
authority. The preset envelope, parameter names/ranges, factory defaults, and
profile/preset structure are attributed to Andrea Volpato. The plugin source is
GPL-3.0-or-later; the profile data carries the upstream CC BY-SA 4.0 notices.
The inspected revision is `a3c4890` on `dev` (parameter block version 36).
No plugin source was modified.

## stockwright

FartherOut (local reference checkout `/home/master/Projects/stockwright`).

The PyMuPDF vector-path survey, cubic flattening, explicit axis calibration,
and provenance-validation patterns were adapted from stockwright's GPL-3.0-or-later
code. lenswright is an independent package and does not import stockwright at
runtime. No film-stock conversion logic is used.

## Leica Camera AG

Leica Camera AG, *LEICA SUMMICRON-M 35 mm f/2 ASPH. Technical Data*, January
2016. Local read-only source:
`/home/master/Projects/temp/spektrafilm_sources/lenses/35mm/rangefinder/leica/Summicron-M 35 mm ASPH II Technical Data_en.pdf`.

The manufacturer's published measurements are cited for provenance. The printed
title uses `ASPH.`; the local filename contains `ASPH II`. The datasheet and its
graphics remain the manufacturer's property.

## lenswright

FartherOut, 2026. Project code is GPL-3.0-or-later; see `LICENSE`. Digitised
chart expressions, fit reports, and generated Leica profile/preset data carry
the CC BY-SA 4.0 notice in `LICENSE-DATA.md`. Changes are recorded in
`CHANGELOG.txt`.
