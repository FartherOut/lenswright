# Data and profile notices

Copyright (c) 2026 FartherOut. lenswright profile builds, traced chart
expressions, fitting reports, and generated preset data.

The manufacturer measurements are facts published by their respective makers
and are cited for provenance; the datasheets themselves remain copyright their
makers. In particular, the Leica Summicron-M 35 mm f/2 ASPH. Technical Data is
Copyright Leica Camera AG. No ownership of the manufacturer's underlying
measurements is claimed here. Profile source metadata stores only the PDF
filename; local input paths are not serialized.

The lens profile schema, aperture records, vector traces, fits, and generated
lens profile/preset data are FartherOut/lenswright work. The compatibility
preset envelope, parameter names/ranges, and factory defaults were inspected
from **spektrafilm-8bf** (FartherOut), at commit `a3c4890`; its parameter/GPU
lineage includes **spektrafilm OFX** (Aedan Diez), where applicable. The vector
extraction and provenance approach is adapted from **stockwright** (FartherOut),
GPL-3.0-or-later; see `LICENSE` for the code licence. Stockwright's separate
film/paper profile schema and Andrea Volpato's film/paper data notices do not
define lenswright's lens profile schema or preset contract.

The digitised chart expressions and the generated lens profiles/presets in
`profiles/` and `presets/` are offered under **Creative Commons
Attribution-ShareAlike 4.0 International (CC BY-SA 4.0)**. Required attribution
for the Leica lens profile includes:

- Leica Camera AG, *LEICA SUMMICRON-M 35 mm f/2 ASPH. Technical Data*, January
  2016, PDF filename `Summicron-M 35 mm ASPH II Technical Data_en.pdf`;
- FartherOut / lenswright, modifications, vector traces, fits, and generated
  presets, 2026, CC BY-SA 4.0.

Compatibility references, not a claim of authorship of the lens data, are
**spektrafilm-8bf** (FartherOut) for the inspected preset contract and
**spektrafilm OFX** (Aedan Diez) for the parameter/GPU lineage where applicable.
Andrea Volpato's **spektrafilm** project remains the upstream source for the
original film/paper profiles and film modeling; it is not the source of
lenswright's lens profile schema, lens-effect framework, or preset envelope.

The packaged `factory_preset.json` is a data export of the inspected
spektrafilm-8bf factory defaults, not an independent optical measurement. Retain
the applicable spektrafilm-8bf/OFX notices when redistributing it. Any upstream
film/paper profile data actually reused remains subject to Andrea Volpato's
notices. This file is a project notice, not legal advice; review the upstream
licences before public redistribution.
