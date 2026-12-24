# ADR-100: The map's layers as collections of OGC API – Tiles

**Date:** 2026-12-24
**Status:** proposed. The list of the collections and their ids is a default until it is
confirmed; it is to be confirmed before the first release that serves them, since an id is
permanent after it.

## Context

Nogat's AGI-6.1 and AGI-6.9 ask a server with map data to serve them under `/ogcapi/`, so that
QGIS and one address over several tools can read them. Hydrograf's tiles are at `/api/tiles/` and
`/tiles/`, made for its own map: the streams take a parameter `threshold` of Hydrograf's own, and
the column stands before the row. A trial with one site opened such collections in QGIS LTR 3.44
and in MapLibre, with every tile byte for byte that of the map. GDAL's driver listed the
collections but offered no layer of vector tiles.

## Options considered

The threshold of the streams:

- **A collection per threshold of the pipeline (chosen).** Every client of the standard can ask
  for it, and the id says which one it is.
- **One collection with a fixed threshold.** Rejected: 1 ha and 10 km² answer other questions.
- **One collection whose threshold follows the zoom.** Rejected: a tile would no longer be the
  map's, and the streams would change under a person who zooms.

Which layers:

- **The streams, the land cover and the terrain (chosen).** The layers of the map made of GUGiK's
  data, under its conditions of reuse.
- **The storm sewer always.** Rejected: the terms of the network are those of its owner, and a
  collection makes it easy to download whole. It is one only where the operator says that he may
  offer it ([ADR-103](0103-the-maps-layers-for-another-page.md)).
- **The sub-catchments too.** Deferred: no layer of the map takes their tiles. A collection can
  join later without breaking a client; one cannot leave.

## Decision

1. **`/ogcapi/`** serves the landing page, `conformance` and `collections`:
   `hydrograf-streams-10000`, `-100000`, `-1000000` and `-10000000` (the least drained area in m²)
   and `hydrograf-land-cover`; `hydrograf-terrain`, PNG tiles under `map/tiles`, once the instance
   has them; `hydrograf-sewer` with `HYDROGRAF_SEWER_PUBLIC`. The ids are unique in the ecosystem and stand in Nogat's registry.
2. **Each collection** but the sewers carries GUGiK's line with the dates of the instance's data in its
   `attribution` and at the end of its `description`, which QGIS shows, and a `license` link to
   GUGiK's conditions of reuse.
3. **The links are absolute**, since QGIS follows them as they come: the request's `Host`, the
   scheme of `X-Forwarded-Proto` and, where `HYDROGRAF_PROXY_PREFIX` says that the proxy sets or
   clears it, the path of `X-Forwarded-Prefix`; both only from a proxy on a private network, and
   `X-Forwarded-Host` never.

## Consequences

- nginx passes `/ogcapi/` to the API with the port in `Host`. A deployment's own copy of
  `nginx.conf` needs the new location and the `map` above it.
- `GET /api/v1/server` names the landing page.
- The extents of the collections are kept in the process by the version of the data: a client that
  asks for `/ogcapi/collections` every minute costs no scan of a table.
- `/api/tiles/` and `/tiles/` stay as they are: the map keeps using them.
