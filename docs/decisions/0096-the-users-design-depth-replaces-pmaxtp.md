# ADR-096: The user's design depth replaces PMAXTP

**Date:** 2026-12-12
**Status:** accepted (step HG1, path D, of Nogat's plan
`docs/plans/2026-11-14-independence-from-imgw.md`, approved by the author on 2026-12-12 with
the decisions „Najpierw wycinamy PMAXTP, ale umozliwiamy wpisanie wielkosci opadu recznie.”
and „Do tego sugestia, ze uzytkownik moze skorzystac z Obserwatora, zeby wiedzial skad brac
dane w razie czego.”); points 5 to 7 of the decision (Euler II, the bound of the depth, the
areal reduction factor), this step's choices, accepted by the author on 2026-12-12
(„Akceptuję.”). Supersedes
ADR-069 and point 3 of ADR-088; amends ADR-083, ADR-084 and ADR-091. Ships in Hydrograf
0.9.0.

## Context

Hydrograf is to be a commercial product, free and without accounts for now (Nogat's plan
`2026-12-12-hydrograf-environments.md`, P7). Its only data of IMGW-PIB were the PMAXTP
quantiles, whose terms allow non-commercial use (the lines PS, PP, M and RK of Nogat's
DEV-20.2 and DEV-20.7). They ran through the whole product:

- the pipeline: bootstrap step 6 „Opady IMGW” ran `scripts/preprocess_precipitation.py`,
  which fetched the quantiles through Obserwator into the table `precipitation_data`
  (source `IMGW_PMAXTP`), and `scripts/analyze_watershed.py` fetched them live;
- the design depth: the watershed mean of the grid by Thiessen polygons, IDW at a point
  without a boundary (ADR-069), the Euler II storm from the PMAXTP depth–duration curve
  (ADR-088, point 3), the command `precipitation depth` (ADR-091, point 4), the field
  `pmaxtp_grid` of every delineation and of every element of a network;
- the products: the lines PS, PP, M and RK of every depth, hyetograph, hydrograph, export
  and hand-off (ADR-083), the regulamin's block `pmaxtp` (ADR-084), the hand-off's rainfall
  provenance `source: "pmaxtp"`;
- the dependency `obserwator` of `backend/pyproject.toml`, used for nothing else.

The plan orders the way out: D, the user's own rainfall, first; R, a reanalysis corrected by
published coefficients (Hydrograf's HG2), later; C, an agreement with IMGW-PIB, only on
demand.

## Options considered

The design rainfall (the plan's table of options):

- **D. The depth the user enters** (chosen first, the author's decision): no provider's
  data in the service; the user answers for the depth and its source.
- **Keep PMAXTP behind a switch for non-commercial deployments.** Rejected: the pipeline,
  the code and the regulamin would still carry IMGW-PIB's data, and one product would
  have two behaviours; the author decided to cut PMAXTP out.
- **R and A** (reanalysis, transfers from KOSTRA-DWD and PERUN): the plan's later steps,
  once Hydrolog's study has published its coefficients.

Euler II, whose storm is built from the depths of every duration up to D at one
probability (Hydrolog ADR-0042):

- **A. Drop it from the design storm** (chosen): a single depth gives no depth–duration
  curve. A user who has a curve enters the Euler II storm as an own series.
- **B. Let the user enter the curve** (a depth for each of several durations): a second
  form for one shape; deferred until a default curve comes back with HG2, when Euler II can
  return with it.
- **C. Assume the shape of the curve from a formula** (Montana, Bogdanowicz–Stachý).
  Rejected: it invents the data the storm is made of.

The bound of the depth:

- **A. Above 0 and at most the envelope of the world's greatest observed point rainfalls,
  P = 422 · D^0.475 mm with D in hours (Jennings 1950)** (chosen): it refuses a slip of
  units at every duration (a depth in centimetres, an intensity in mm/h, hours for
  minutes), about 130 mm for 5 min, 422 mm for 1 h, 1909 mm for 24 h, while design depths
  in Poland lie far below it (the greatest observed daily total there is about 300 mm). It
  guards units; it is no physical limit: records set since 1950 exceed it at the longest
  durations, none of them in Poland.
- **B. One ceiling for every duration** (say 1000 mm): it lets 500 mm in 10 min through.
- **C. Bounds from a regional statistic** (PMAXTP's upper quantiles): they would carry
  PMAXTP's terms again. Rejected.

The areal reduction factor of ADR-069:

- **A. Keep the user's factor for the user's depth** (chosen): the depths a user has at
  hand are point values (a design standard's table, a station statistic, the PMAXTP of a
  point in Obserwator), and the methodology reduces point rainfall over watersheds above
  about 10 km² (KZGW 2017, p. 105). The factor stays the user's, none by default; the
  response gives the entered depth and the factor apart, and the hand-off records the
  factor, so the reduction stays visible.
- **B. Drop it**: the user would multiply by hand, and the result would no longer show the
  point depth and the factor apart.

The change of `/api/v1` (ADR-091):

- **A documented break in the next minor, 0.9.0** (chosen): Hydrograf is `0.x`, a minor may
  break (REL-1.1), as ADR-091 broke `/api`. The removed fields cannot be kept answering:
  `duration` with `probability` and `precipitation depth` have no meaning without PMAXTP.
- **A deprecation period.** Rejected for the same reason: deprecated fields would need the
  data that leave.

## Decision

1. **The pipeline** has no rainfall step: bootstrap step 6, its option
   `--skip-precipitation` (and the admin panel's `skip_precipitation`) and
   `scripts/preprocess_precipitation.py` are gone; migration 008 drops the table
   `precipitation_data` (its downgrade recreates it empty); `scripts/analyze_watershed.py`
   takes the depth from its options and fetches nothing; `obserwator` leaves the
   dependencies and `backend/uv.lock`.
2. **`hydrograph generate`** takes the user's design storm: `precipitation_mm` (P [mm])
   with `duration_min` (up to 4320 min, a whole number of `timestep_min` steps), the
   hyetograph `beta` (with α and β) or `block`, and the optional `areal_reduction_factor`;
   or an own series (`custom_precipitation`, its `derived_from` `imgw` or `chmu`). Without
   either, 400 `validation_error` with a Polish message; the depth is checked against the
   envelope of point 6. The response's `precipitation` has `source` `depth` or `custom`,
   `design_depth_mm` (the entered depth), `areal_reduction_factor` and `total_mm` (the depth
   used); `pmaxtp_depth_mm`, `probability_percent`, `interpolation` and `pmaxtp_points` are
   gone. `hydrograph scenarios` gives `max_duration_min` instead of the PMAXTP durations
   and probabilities. The command `precipitation depth` is removed (13 commands), and so is
   `pmaxtp_grid` from every delineation and every element of a network.
3. **The products** carry no PMAXTP line: PS, PP, M and RK leave `core/attribution.py`, the
   responses, the exports, the hand-off, `GET /api/v1/terms` and `nogat-server/1`; the
   regulamin keeps no block `pmaxtp`. A depth the user entered is data of no provider. An
   own series of IMGW-PIB's archives keeps S, P and RD, one of ČHMÚ's data C and CP. The
   hand-off's rainfall is `{"kind": "design", "hyetograph_type", "total_mm",
   "duration_min"}` (with α and β for Beta), its provenance `{"source": "user"}` with the
   `areal_reduction_factor` the user gave.
4. **The form** asks for „Opad projektowy P [mm]” for a chosen duration and names two
   places to look a depth up (the author's decision of 2026-12-12, „Do obu.”, after the
   licence audit of that day): the source, IMGW-PIB's PMAXTP atlas
   (https://klimat.imgw.pl/opady-maksymalne, checked on 2026-12-12; its update, IMGW-PIB's
   and the Wrocław University of Science and Technology's project FEnIKS-PMAXTP begun on
   1 November 2025, has no address of its own yet), on IMGW-PIB's terms, with the line that
   the user answers for the right to use the value entered; and Obserwator's view
   „PMAXTP” as a preview for non-commercial use. Where the deployment's `[nogat] gui` names
   Obserwator, its name links that view at the clicked point (`?view=pmaxtp&lat=…&lon=…`).
   The hint is one entry of the front end's text table (`DEPTH_SOURCE` of
   `frontend/js/info-texts.js`, Polish and English), so its targets change in one place.
   Hydrograf neither calls the atlas or Obserwator nor stores what the user takes from them.
5. **Euler II** is no longer a design hyetograph (option A); `hyetograph_type` is `beta` or
   `block`.
6. **The depth** is above 0 and at most 422 · D^0.475 mm (option A).
7. **The areal reduction factor** stays the user's, for the user's depth (option A).

## Consequences

- Breaking for the clients of `hydrograph generate`, `hydrograph scenarios`,
  `precipitation depth` and of `pmaxtp_grid` in `watershed delineate` and `network
  delineate`; the release is the minor 0.9.0, with the changes in `docs/CHANGELOG.md`.
- Hydrolog's GUI receives a design storm whose rainfall provenance is the user's
  (`source: "user"`), never `pmaxtp`, and no Euler II curve.
- The group `precipitation` leaves the capabilities of `nogat-server/1`; Latarnik's flow
  F1 (ADR-091, point 4: one point gives one design depth in the ecosystem) has no design
  depth of Hydrograf until HG2. Nogat changes Hydrograf's routes, its edge to Obserwator
  and its data sources in `ecosystem.yaml` (DEV-17.5).
- A deployment runs `alembic upgrade head`, which drops `precipitation_data` with its
  PMAXTP depths; its operator removes the analysis result `sfincs-kamiennik-24h-p1`, whose
  rain came from PMAXTP, from its results manifest (P7's runs replace it).
- The kit's regulamin template still opens its § 3 with „Dane IMGW-PIB są w nim
  wykorzystywane do celów niezarobkowych”; Nogat's step N2 gives the variant for a
  commercial instance, which Hydrograf copies byte for byte (DEV-15.6).
- HG2 brings a default depth back as a new source with its own lines, and with its curve
  Euler II can return.
