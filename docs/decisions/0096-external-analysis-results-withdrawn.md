# ADR-096: The results of external analyses are withdrawn until they return with their own plan

**Date:** 2026-12-15
**Status:** accepted (2026-12-15). Supersedes in part [ADR-083](0083-provider-attribution-in-every-product.md)
(decision 4 and option C2: the lines of the results manifest).

## Context

Hydrograf showed the results of other tools of the ecosystem beside its own. The front end
read the manifest `/data/results/index.json` (`frontend/data/results/`, schema
`hydrograf-results/1`) once at start (`js/results.js`): every entry of the kind `raster_tiles`
became a row of the „Warstwy” panel with its tiles, legend and (i), in the group the entry
named. An entry with a `water_level` raster added more through the API: `POST
/api/v1/terrain/profile` took `result_ids` and answered `water_levels`, the maximum water level
of each result along the line, and `GET /api/v1/point/identify` took `result_ids` and answered
`water`, the level and the depth at the point (`core/analysis_results.py`). The lines of the
providers of a result came from its entry ([ADR-083](0083-provider-attribution-in-every-product.md), decision 4).

The feature had one consumer: the maximum water depth of one SFINCS run of Hydraulik over one
catchment, listed by hand on one deployment. No other member of the ecosystem writes the
manifest, reads the profile's `water_levels` or the point's `water`, or depends on the schema
`hydrograf-results/1`; Nogat's `ecosystem.yaml` lists no exchange of it. The integration with
Hydraulik itself is paused until Hydraulik is ready ([`docs/BACKLOG.md`](../BACKLOG.md)).

The feature cost a module of the API, a front-end module, two request fields, two response
fields, a slot of the map's layer order, the water surface of the profile chart, the water of
the point card, the browser tests' result pyramid and a chapter of the guide and the slides,
for a layer that no tool produces today.

## Options considered

- **A. Keep the feature** as it is until Hydraulik's integration is planned. Rejected: code,
  tests and documents kept for one hand-made entry, and a schema the future integration may not
  want.
- **B. Keep the layers, withdraw the API's water** (`result_ids`, `water_levels`, `water`).
  Rejected: half a feature, still a manifest and a front-end module to maintain without a
  producer.
- **C. Withdraw the feature whole** (decided): it returns, if wanted, with a plan of its own
  that starts from what Hydraulik then produces.

## Decision

Option C, decided 2026-12-15:

1. **The API.** `core/analysis_results.py` is removed. `POST /api/v1/terrain/profile`
   (`terrain profile`, `hydrograf-terrain-profile/1`) has no request field `result_ids` and no
   response field `water_levels`; its `attribution` and `terms_notice` are G of the NMT alone.
   `GET /api/v1/point/identify` (`point identify`, `hydrograf-point/1`) has no query parameter
   `result_ids` and no response member `water`; its lines are those of the GUGiK and SoilGrids
   data it gives. An old client's `result_ids` is ignored, not refused: neither request model
   forbids unknown members.
2. **The front end.** `js/results.js` is removed with its `<script>`; the „Warstwy” panel has
   no rows of external results and the map no slot `results`; the group „Wyniki analiz” stays
   and holds the flow lines; the point card's section „Woda” gives the nearest stream and the
   water body; the profile chart draws the terrain alone.
3. **The schema versions stay `/1`.** Nogat's ECO-072 keeps every schema at version 1 until
   the first release with its tag on `main` and lets no agent raise one; the fields are removed
   within `hydrograf-terrain-profile/1` and `hydrograf-point/1`.
4. **The guide and the slides** lose the SFINCS layer, its step-by-step and its comparison
   with the hydrograph; the guide's anchors of those parts (`sfincs`, `step-sfincs`,
   `hydrograph-sfincs` and the former `krok-sfincs`, `hydrogram-sfincs`) open „Warstwy”
   (`js/guide.js`, [ADR-093](0093-english-identifiers.md)).

## Consequences

- Breaking for a client of the two commands that read `water_levels` or `water`; none is known
  in the ecosystem, and Hydrograf's own front end no longer asks for them.
- A deployment's `frontend/data/results/` (data, outside Git) is simply no longer read: nothing
  needs to be deleted, and nginx still serves it under `/data/` until the operator removes it.
- [ADR-083](0083-provider-attribution-in-every-product.md)'s decision 4 and option C2 no longer
  apply; its other decisions are unchanged.
- The return of external results is an item of [`docs/BACKLOG.md`](../BACKLOG.md), to be planned
  with Hydraulik's integration: the manifest, its schema and how the API samples a result are
  decided again then.
