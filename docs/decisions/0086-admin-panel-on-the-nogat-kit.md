# ADR-086: The admin panel on Nogat's kit: /admin/, the core API and Hydrograf's sections

> **Superseded in part by [ADR-104](0104-the-front-end-moves-to-the-front.md) (2026-12-24)**: the kit's panel. The page is the front's.

> **Amended by [ADR-089](0089-shared-base-maps-from-the-nogat-kit.md) (2026-11-25):** the area map draws the first raster base map the
> deployment allows (`gugik-osm` by default, none without one) through the kit's
> `nogat-basemaps.js`, and the page's `img-src` admits `data:` beside its origin (Leaflet's
> empty image of a removed tile).

> **Amended by [ADR-091](0091-api-v1-command-catalog-envelopes-and-jobs.md) (2026-11-25):** the admin API is at `/api/v1/admin/*` (the page's
> `api="../api/v1/admin/"`), and Cloudflare Access protects `/admin`, `/admin/*` and
> `/api/v1/admin/*`.

> **Amended by [ADR-092](0092-the-map-on-maplibre-gl-js.md) (2026-11-25):** the area map is MapLibre GL JS 6.14.0's (a drag draws
> the box, the map never pans; without WebGL 2 the dialog says so and the four fields are
> typed), and the page's CSP admits its base map's origin in `img-src` and `connect-src`,
> `worker-src 'self'`, no `data:`.

> **Erratum 2026-12-14 (Nogat DEV-15.20, DEV-15.13 amended; [ADR-091](0091-api-v1-command-catalog-envelopes-and-jobs.md)'s erratum):** "every
> admin route" includes every other address at or below `/api/v1/admin`: it checks the key
> first (`401` with the reasons of decision 3) and answers `404 not_found` only with it, so
> a caller without the key cannot tell which admin routes exist.

**Date:** 2026-11-14
**Status:** accepted

## Context

Nogat's ECO-067 and DEV-15.13 (kit 0.7.0, 2026-11-13) give every GUI
one admin panel: the page at `/admin/` (`/admin` answers 308), the API under `/api/admin/`
and nothing else, the kit's `<nogat-admin>` with „Zgłoszenia”, „Statystyki” and „Stan”,
the key of `ADMIN_API_KEY` or `ADMIN_API_KEY_FILE` read per request, `401 unauthorized`
with `admin_key_not_configured`, `admin_key_missing` or `admin_key_invalid`, no generated
key, `Cache-Control: no-store`, CSP `'self'`, the requests limited but not counted.
Hydrograf had a Bootstrap page at `/admin.html` with a dashboard, resources, the DEM
bootstrap, cleanup, the boundary and sewer uploads and the reports, and drew and logged a
random key when none was set ([ADR-034](../DECISIONS.md#adr-034-panel-administracyjno-diagnostyczny)).

## Options considered

- **Where the dashboard goes.** A: its version, uptime and database state into `status`,
  its row counts and the sizes of the data directories into `resources`. B: extra members
  of `status`. B breaks the core API, which is the same in every GUI.
- **The area map of the bootstrap.** A: keep it, with the page's CSP `'self'` but for the
  images of GUGiK's OpenStreetMap tiles. B: strict `'self'` without the map. A was chosen
  (2026-11-14): a basemap from its provider is what DEV-15.7 allows.
- **The reports of the old form.** The kit shows `message` and `context`; their old fields
  stay in the list's member `legacy`, which the kit does not show. The API is kept as it is
  (2026-11-14); those reports are decided on separately.

## Decision

A, A and the API kept.

1. `frontend/admin/index.html` is the kit's shell with four sections of Hydrograf's own,
   on the tokens and through the shell's `adminFetch`: „Zasoby” (`resources`),
   „Przetwarzanie NMT” (`bootstrap/*`, the bbox drawn on a Leaflet map), „Czyszczenie”
   (`cleanup*`) and „Granice i kanalizacja” (`bootstrap/upload-boundary`, `sewer/*`).
   Bootstrap, `/admin.html`, `js/admin/` and `css/admin.css` are gone.
2. `GET /api/admin/status` (checks `database`, `catchment_graph`, `data_dir`) replaces
   `dashboard`; `GET /api/admin/stats` reads `stats.jsonl` with the current day as counted.
3. `api/dependencies/admin_auth.py` generates no key: without one every admin route
   answers `admin_key_not_configured`.
4. `api/traffic.py` limits the page and the API of the panel, counts them in no total and
   sends each of their answers with `Cache-Control: no-store`; nginx serves the page with
   its own CSP and no fallback without the API.

## Consequences

- A deployment must set `ADMIN_API_KEY` or `ADMIN_API_KEY_FILE`, or the panel refuses.
- Cloudflare Access protects `/admin`, `/admin/*` and `/api/admin/*`; `/admin.html` is 404.
- [ADR-034](../DECISIONS.md#adr-034-panel-administracyjno-diagnostyczny) is amended: the page and its sections are those above.
