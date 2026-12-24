# ADR-099: The user's design depth replaces PMAXTP

**Date:** 2026-12-24
**Status:** accepted. Supersedes [ADR-069](0069-pmaxtp-watershed-mean-by-thiessen-polygons.md) and
point 3 of [ADR-088](0088-lutz-jg-at-request-time-and-the-euler-ii-curve-scaled-by-the-areal-reduction-factor.md); amends
[ADR-083](0083-provider-attribution-in-every-product.md), [ADR-084](0084-public-service-terms-limit-and-statistics.md)
and [ADR-091](0091-api-v1-command-catalog-envelopes-and-jobs.md).

## Context

The design depth of a hydrograph came from PMAXTP, IMGW-PIB's atlas of maximum precipitation.
The preprocessing sampled it every 2 km into the table `precipitation_data`; the API weighed the
grid over the watershed. Two things speak against it:

- The terms of the atlas name the source and the note of processing and do not grant commercial
  use of the data. Products derived from it, the hydrographs among them, carry that doubt.
- The stored grid is of the 1986-2015 edition. IMGW-PIB's atlas now shows 1996-2025, whose
  depths at two points checked differ by up to a fifth. A copy inside Hydrograf ages silently.

PMAXTP ran through the whole product: bootstrap step 6, the design depth and its command, the
field `pmaxtp_grid` of every delineation, the lines of every export and hand-off, the regulamin,
and the dependency `obserwator`, used for nothing else.

## Options considered

The design rainfall:

- **The depth the user enters (chosen).** No provider's data in the service; the user answers
  for the depth and its source, and takes the current edition.
- **PMAXTP behind a switch for non-commercial deployments.** Rejected: the pipeline, the code
  and the regulamin would still carry the data, and one product would have two behaviours.
- **A default depth from open reanalysis data.** Later, once its coefficients are validated.

Euler II, whose storm is built from the depths of every duration up to D:

- **Drop it from the design storm (chosen).** A single depth gives no depth-duration curve. A
  user who has a curve enters the storm as an own series.
- **A form for a whole curve.** Deferred until a default curve exists.
- **A curve from a formula** (Montana, Bogdanowicz-Stachý). Rejected: it invents the data the
  storm is made of.

The bound of the depth:

- **The envelope of the world's greatest point rainfalls, 422 · D^0.475 mm with D in hours
  (Jennings 1950) (chosen).** It refuses a slip of units at every duration (a depth in
  centimetres, an intensity in mm/h, hours for minutes): 130 mm in 5 min, 422 mm in 1 h,
  1,909 mm in 24 h. It guards units and is no physical limit.
- **One ceiling for every duration.** Rejected: 1,000 mm lets 500 mm in 10 min through.
- **PMAXTP's upper quantiles.** Rejected: they carry PMAXTP's terms.

The areal reduction factor of ADR-069 stays the user's own, none by default. The response gives
the entered depth and the factor apart, so the reduction stays visible.

## Decision

1. **`hydrograph generate`** takes `precipitation_mm` for `duration_min` (up to 4,320 min, a
   whole number of `timestep_min` steps), distributed by the hyetograph `beta` or `block`, or an
   own series. `precipitation.source` is then `depth`, with `design_depth_mm` before the factor.
   No provider is asked and no precipitation data is read.
2. **Provenance.** The hand-off's rainfall is `{"source": "user"}`, with the factor when there is
   one. A depth the user typed is data of no provider, so it brings no provider's line.
3. **The form** asks for „Opad projektowy P [mm]” and has no default. The hint under it asks for
   the mean over the catchment above about 10 km²: at the Kaczawa (239 km², 12 h, p = 1 %) the
   value at the outlet was 6 % below the mean. It names IMGW-PIB's atlas as a place to look a
   depth up, on IMGW-PIB's terms, the user answering for the right to use the value, and
   Obserwator as a preview for non-commercial use. Hydrograf calls neither.
4. **PMAXTP leaves** in the same release: bootstrap step 6, the grid in the database, the command
   `precipitation depth`, the fields `duration`, `probability` and `pmaxtp_grid`, Euler II, the
   lines and the dependency `obserwator`. A migration deletes only the rows of PMAXTP.

## Consequences

- Breaking for clients of `hydrograph generate`, `hydrograph scenarios`, `precipitation depth`
  and for readers of `pmaxtp_grid`. The removed fields cannot answer for a deprecation period:
  they would need the data that leave.
- One more step for the user, and a result that depends on what was typed. The export and the
  hand-off name the depth, the duration and the factor.
- Hydrolog's GUI gets a design storm of the user's, never `pmaxtp`, and no Euler II curve.
