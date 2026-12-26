# ADR-105: The origin of the loaded data

**Date:** 2026-12-24
**Status:** accepted

## Context

The database holds the stream network, the land cover, the soil groups, the depressions and the sewers,
made from hundreds of files. `instance.json` names the products and their years, but no file: nobody
could say which version of a sheet is behind a result. Nogat's data model asks for it (DAT-7.1), and for
moments with their zone (DAT-3.1); three columns had none.

## Options considered

- **A table with a row per file, written by the loader in the transaction of the rows (chosen).** The
  origin cannot differ from the data, and a county or a sheet loaded again replaces its own row.
- **A longer `instance.json`.** Rejected: a file beside the database can describe another load than the
  one it holds, and it is read at every start of the map.
- **A column in each table.** Rejected: a stream of the network comes from many sheets.
- **The block in every result.** Rejected: a catchment of 700 sheets would add some 200 kB to each answer.

## Decision

1. `data_origins` (migration 011) has for each file its set (`streams`, `bdot_streams`, `land_cover`,
   `soil_hsg`, `depressions`, `sewers`), `provider`, `dataset`, `version`, `area_code`, `sha256`,
   `loaded_at` and `run_id`. They come from the file's Kartograf metadata; a file without it, such as
   the operator's sewer network, has its SHA-256 alone, never its path. The network names every
   file it was made from: the heights, the burned lines, the PGW units, the analysis area and the
   catchments of a run by units, the buildings, the water bodies and the sewers.
2. A set loaded before the migration gets one row that names nothing: its origin is unknown and is
   shown so. Nothing is loaded again.
3. The command `provenance list` gives the rows as `provenance` with `producer` and `inputs`.
4. The three `updated_at` columns become `TIMESTAMPTZ`, read as UTC.

## Consequences

- A load reads the metadata of each of its files, and the whole file where there is none.
- The unknown row of the land cover stays until the whole set is loaded anew (`--force`), since the
  counties loaded before cannot be told from the new ones.
- The downgrade drops the origins; every other row stays.
