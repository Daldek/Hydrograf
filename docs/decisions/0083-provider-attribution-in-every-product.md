# ADR-083: The providers' lines in every product: one module, the responses, the hand-off and the exports

> **Amended by [ADR-099](0099-the-users-design-depth-replaces-pmaxtp.md) (2026-12-24):** Hydrograf holds no PMAXTP data; the lines PS, PP, M
> and RK, the export „Punkty PMAXTP (GeoJSON)” and the series origin `pmaxtp` are gone. A
> depth the user enters carries no line; G, SG and the lines of an own series of IMGW-PIB
> or ČHMÚ stay.

> **Amended by [ADR-085](0085-gugik-and-soilgrids-lines-own-files-and-logs.md) (2026-11-13):** `core/attribution.py` also holds GUGiK's line G (with
> the products and dates of `sources` in `instance.json`) and ISRIC's SG; the responses of the
> watershed, the network, the hydrograph, the point card, the terrain profile and
> `GET /api/terms` carry the lines of the data they are made of, and the strip of the map
> view shows them (GK, SK). The PMAXTP lines are unchanged.

> **Superseded in part by [ADR-096](0096-external-analysis-results-withdrawn.md) (2026-12-15):** the results of external
> analyses are withdrawn. Decision 4 and option C2 no longer apply: there is no manifest
> `hydrograf-results/1`, no `core/analysis_results.py`, and `terrain profile` and `point identify`
> return no water of results nor their lines. The other decisions are unchanged.

**Date:** 2026-11-13
**Status:** accepted; amended 2026-11-13 (one strip of the lines on screen, the welcome
window and `GET /api/terms`: Nogat ECO-064; below), 2026-11-13 (the terms linked, not
restated: Nogat ECO-065; below) and 2026-11-25 (an own series of IMGW-PIB's or ČHMÚ's data
from Obserwator's series export, by option B3; below); superseded in part by
[ADR-096](0096-external-analysis-results-withdrawn.md) (decision 4 and option C2, 2026-12-15)

## Context

Every product of the ecosystem with data of IMGW-PIB carries the lines the provider's terms
prescribe, verbatim (decided 2026-11-13). Nogat set them in DEV §20 of its standard
(ECO-060, commit `bbb58a8` on its branch `fix/provider-attribution`), with the optional fields
`attribution` and `terms_notice` of `nogat-handoff/1`. Hydrograf's only provider data are
the PMAXTP quantiles of IMGW-PIB that the preprocessing fetches through Obserwator into
`precipitation_data`. The PMAXTP terms ask for the source with the address of the PMAXTP
page (PS), the note that the data were processed (PP) and the monograph of the project (M);
the IMGW-PIB terms allow free use for private purposes only, so the notice N and the
address of the PMAXTP terms (RK) go with them (DEV-20.2, DEV-20.7). Hydrograf processes
every PMAXTP value it uses: a depth becomes a watershed mean, a hyetograph and a
hydrograph.

Before this decision no product named the provider beyond „IMGW-PIB 2022 (PMAXTP)” in the
literature line of two (i) texts. The products with PMAXTP data:

- `POST /api/generate-hydrograph`: the precipitation, the hyetograph, the hydrograph, the
  water balance and the hand-off `nogat-handoff/1` to Hydrolog ([ADR-068](0068-handoff-to-hydrolog-built-by-the-api.md));
- the sections „Hietogram” and „Hydrogram” of the panel (charts, balance, tables) and the
  hand-off panel;
- the exports „Hietogram CSV”, „Hietogram JSON” and „Punkty PMAXTP (GeoJSON)”
  (`js/rain-export.js`);
- an own series filled by „Wczytaj z bieżącego hietogramu”: a PMAXTP hyetogram the person
  may edit, sent as `custom_precipitation`;
- the results of external analyses of the manifest `hydrograf-results/1` (the SFINCS water
  depth of the Kamiennik is driven by the PMAXTP rainfall of 24 h, p = 1 %): the layer and
  its legend, the water depth of the point card (`GET /api/identify-point`) and the water
  surface of the terrain profile (`POST /api/terrain-profile`);
- `scripts/analyze_watershed.py`, which fetches PMAXTP itself: its log, `hydrograph.png`,
  `qmax_scenarios.png` and `analysis_results.json`;
- the user guide and the slides with screenshots of these results.

The public instance is open to anyone, without Cloudflare Access.

## Options considered

Where the lines live:

- **A1. One Python module; the responses carry the lines; the front end shows and exports
  what a response carries.** The browser never holds a copy.
- **A2. A copy in the front end** besides the backend's. Two places that can drift
  (DEV-20.4 wants one).
- **A3. A route `GET /api/attribution`** with the catalogue of the lines. One more route; every
  product with data already comes from a response that can carry its own lines.

An own series copied from a PMAXTP hyetogram:

- **B1. No lines**, since the request is an own series. The products lose the lines while
  they hold PMAXTP data: a breach of the terms.
- **B2. The client sends the lines** it received (`custom_precipitation.attribution`). Generic,
  but the API would write text of the client into its responses and hand-offs.
- **B3. The client says where the series came from** (`custom_precipitation.derived_from =
  "pmaxtp"`) and the API adds its own lines.

The results of external analyses:

- **C1. Hydrograf infers PMAXTP** from the free text `source` of the manifest. Fragile.
- **C2. The manifest entry carries the lines** its producer wrote (`attribution`,
  `terms_notice`); the API and the front end pass them on.

The guide and the slides:

- **D1. They quote the lines** under their screenshots: they are documents, the slides are
  also printed to PDF and opened outside the application.
- **D2. A script fills the guide from the API.** Only the guide could do so; the slides and
  the PDF would still quote them.

## Decision

A1, B3, C2 and D1:

1. `backend/core/attribution.py` holds PS, PP, M, N and RK byte for byte, `ProviderLines`,
   `PMAXTP` (PS, PP, M; N, RK), `NO_PROVIDER` and `merge` (each line once, in the order it
   first comes).
2. `POST /api/generate-hydrograph` answers with `attribution` and `terms_notice`, always
   present: the PMAXTP lines for a design storm and for an own series with `derived_from:
   "pmaxtp"`, none for the user's own data. The hand-off of the response has the same two
   fields, left out without lines (the schema wants at least one); the copy of Nogat's
   `schemas/exchange/handoff-1.schema.json` is taken again from `bbb58a8`.
3. The request's `custom_precipitation.derived_from` (`"pmaxtp"` or null) is set by the
   interface from „Wczytaj z bieżącego hietogramu” until „Wyczyść”, an import of a CSV file or
   a new watershed; edits keep it, as an edited copy still holds PMAXTP data.
4. `hydrograf-results/1` takes the optional arrays `attribution` and `terms_notice` per
   result. `GET /api/identify-point` and `POST /api/terrain-profile` answer with the union of
   the lines of the results whose water they return (`provider_lines` of
   `core/analysis_results.py`); the front end shows a result's lines in its legend and in its
   (i), and those of a response in the point card and the profile drawer.
5. The panel shows the lines of a response visibly with its data: in „Hietogram” and in
   „Hydrogram”, and under the table of an own series copied from PMAXTP. The exports carry
   them in the forms of DEV-20.5: CSV trailing columns `attribution` and `terms_notice`, JSON
   fields, GeoJSON foreign members.
6. `scripts/analyze_watershed.py` takes the lines from the module for its log, the footer
   of its PNGs with PMAXTP values and its JSON.
7. The guide and the slides quote the lines next to their screenshots of PMAXTP results;
   the module's docstring names them as the places that quote it.

## Consequences

- The lines are fixed by the providers; a change of them is a change of
  `core/attribution.py`, of the guide and of the slides (and a print of the PDF), nothing
  else.
- Clients of the API see two new response fields and one new optional request field
  (AGI-4.1, additive). The hand-off stays `nogat-handoff/1`; Hydrolog shows and carries the
  lines; the pinned Hydrolog reads them as unknown fields.
- A result of the manifest shows lines only when its producer wrote them: the entry of the
  SFINCS result in production's `frontend/data/results/index.json` (data, outside Git) must
  get the PMAXTP lines when it is deployed, and the GeoTIFFs it links carry none (their
  producer is Hydraulik).
- An own series imported from a file carries no lines: Hydrograf does not read lines from
  CSV files; a person who imports provider data answers for its terms.

## Amendment 2026-11-13: one strip on screen (Nogat ECO-064)

Nogat amended DEV-20.5 and DEV-20.7 (ECO-064): a GUI view shows the lines once, in the kit's strip
`<nogat-sources>` (S, P, PS and PP on screen, „Źródła i warunki” opening every line and the
terms), never beside a panel, card, chart, legend or popup. Points 4 and 5 of the decision
change for the screen only:

- The map view has one strip, `#view-sources`, under the map and both panels. `attribution.js`
  keeps the lines each surface shows (the hydrograph, an own series copied from PMAXTP, the
  results on the map, the point card, the profile) and gives the strip their union; the lines
  of a part of the results panel count while it is laid out. The legend, the (i), the card,
  the drawer and the panel show no lines of their own.
- The welcome window shows the full lines and the terms with the kit's `fillSources()`. They
  come from `GET /api/terms`, which adds `attribution` and `terms_notice` (PMAXTP's, from the
  module, on every deployment; AGI-4.1, additive): a copy in the front end would be a second
  place of the lines (DEV-20.4).
- The exports, the hand-off, the API fields, `analyze_watershed`, the guide and the slides
  keep the full lines as decided.

## Amendment 2026-11-13: the terms linked, not restated (Nogat ECO-065)

Nogat's ECO-065 (develop `b29eada`, kit 0.6.0) takes the principle that a product
carries only what the provider requires and links the rest: DEV §20 drops N, the summary of
the IMGW-PIB terms, and every terms line names the terms it links, „Regulamin <whose
terms>: <address>”. For Hydrograf:

- `core/attribution.py`: PMAXTP is PS, PP, M with `terms_notice` [RK] alone, RK reading
  „Regulamin danych PMAXTP: https://klimat.imgw.pl/opady-maksymalne”; `IMGW_TERMS_NOTICE`
  is gone. `is_terms` tells a terms line by that form.
- `analyze_watershed`'s `ATTRIBUTION.txt` tells its terms lines by `is_terms`, and a merge
  into a file written before drops the retired H, N and „Regulamin: <address>” lines, so a
  rerun leaves the current lines only.
- The guide and the slides quote RK alone after PS, PP and M; the copy of the hand-off
  schema (`b29eada`) has [RK] in its examples.
- Stored data keep their old lines until rewritten: the results manifest's entries
  (`frontend/data/results/index.json`, outside Git), whose producer or operator rewrites
  `terms_notice` to [RK], and the `ATTRIBUTION.txt` and `analysis_results.json` of earlier
  `analyze_watershed` runs, which a rerun rewrites. The API responses and the hand-offs
  take the lines from the module, so they carry the new ones at once.

## Amendment 2026-11-25: an own series from Obserwator's series export (E3-03, E3-04)

The scenario test of 2026-11-15/16 found that „Importuj CSV” refused the CSV of
`obserwator series export` (`obserwator-series-csv`, „wiersz 2: 8 kolumn”; E3-03), and
that a series converted for the importer lost IMGW-PIB's lines and the link to its terms on
every product (`rainfall.source: user`, `attribution` without them; E3-04), while Nogat
DEV-20.6 asks a consumer to carry the lines it receives with data. The last consequence
above, „An own series imported from a file carries no lines”, made that loss the rule. On
2026-11-25 it was decided to extend option B3 rather than take B2:

1. „Importuj CSV” also opens an `obserwator-series-csv`: a header that begins with `date`
   and ends with `attribution`, `terms_notice`, the column `P [mm]` day by day (a step of
   1440 min). A day without a measurement (`missing`), a sum over such days
   (`accumulated`) or a gap in the dates is refused; a file of more days than
   `custom_precipitation_max_steps` (2000) is refused with the limit and the advice to
   export a shorter range (`--start`, `--end`), never cut.
2. `custom_precipitation.derived_from` takes `imgw`, IMGW-PIB's archives of
   danepubliczne.imgw.pl (S, P and RD; DEV-20.1, DEV-20.7), and `chmu`, ČHMÚ's open data
   (C and CP; DEV-20.3), besides `pmaxtp`. The interface sets it from the provider the
   file's lines name and keeps it through edits, as for a copy of a PMAXTP hyetogram.
3. The request carries the file's lines unchanged, `custom_precipitation.attribution` and
   `terms_notice`. The API checks each against the lines of the data `derived_from` names,
   Nogat DEV §20's as `core/attribution.py` holds them (`SERIES_ORIGINS`; an old CP is CP),
   and refuses an unknown line, or a line without `derived_from`, with 400
   `validation_error`, `details.reason` `unknown_attribution_line`, before it delineates
   anything. B2's objection stays answered: no text of the client reaches a product.
4. The response, its hand-off and so the panel and the exports carry the lines of the data
   `derived_from` names, from the module (B3); they hold every line the API accepted
   (DEV-20.6), and P or CP even when the file lacked it, since a hydrograph processes the
   series.

Consequences:

- An own series from any other CSV file, typed in or pasted, still carries no lines: the
  person who brings provider data that way answers for its terms.
- The lines are those of the pinned Obserwator (3.2.1) and of Nogat's standard 1.1; a file
  of an older Obserwator with lines the standard has since retired, or of an operator's
  provider fed by files (Obserwator ADR-033), whose lines Hydrograf does not know, is
  refused until it is exported again or its provider is added here.
- A series of hydro.imgw.pl data (RH) would be an origin of its own; Obserwator's
  precipitation series are of the archives.
- Nogat's `ecosystem.yaml` does not list `obserwator-series-csv` among Hydrograf's exchanges
  with Obserwator: the edge is Nogat's to add.
