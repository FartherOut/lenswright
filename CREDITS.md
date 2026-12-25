# Credits and attributions

## spektrafilm-8bf and OFX compatibility

FartherOut / spektrafilm-8bf, <https://github.com/FartherOut/spektrafilm-8bf>.
lenswright treats the current `spektrafilm-8bf` C/C++ sources as the compatibility
authority. The preset envelope, parameter names/ranges, factory defaults, and
preset compatibility structure come from that C/C++ contract. The plug-in's
parameter/GPU lineage includes Aedan Diez's spektrafilm OFX,
<https://github.com/chaert-s/spektrafilm-ofx>. lenswright does not use OFX's
`spektrafilm-preset-v1` format or its Effects source; the available OFX source
does not contain the later Effects schema. The inspected revision is `a3c4890`
on `dev` (parameter block version 36). No plugin source was modified.

## spektrafilm (film/paper data only)

Andrea Volpato, <https://github.com/andreavolpato/spektrafilm>.

Andrea's project is the upstream source for original film/paper profile data and
film modeling. It is not the source of lenswright's `lenswright-profile` schema,
lens-effect framework, or preset envelope. Stockwright's film/paper profiles use
Andrea's schema and CC BY-SA 4.0 notices; lenswright does not reuse that
film/paper profile schema or any stockwright profile payload.

## stockwright

FartherOut (local reference checkout `/home/master/Projects/stockwright`).

The PyMuPDF vector-path survey, cubic flattening, explicit axis calibration,
and provenance-validation patterns were adapted from stockwright's GPL-3.0-or-later
code. lenswright is an independent package and does not import stockwright at
runtime. No film-stock conversion logic or film/paper profile payload is used;
the stockwright credit covers the adapted vector and provenance approach.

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
