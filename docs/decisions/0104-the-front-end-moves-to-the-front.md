# ADR-104: The front end moves to the front; Hydrograf computes

**Date:** 2026-12-24
**Status:** accepted. Supersedes [ADR-082](0082-nogat-kit-menu-and-handoff.md) (its menu), [ADR-089](0089-shared-base-maps-from-the-nogat-kit.md), [ADR-090](0090-charts-on-the-nogat-kit.md) and
[ADR-094](0094-social-preview-of-the-start-page.md); in part [ADR-065](0065-nogat-visual-identity-and-archiwista-shell.md), [ADR-084](0084-public-service-terms-limit-and-statistics.md) (all but the limits and the logs), [ADR-086](0086-admin-panel-on-the-nogat-kit.md) (the kit's
panel), [ADR-092](0092-the-map-on-maplibre-gl-js.md) (the map) and [ADR-093](0093-english-identifiers.md) (the pages' addresses).

## Context

Nogat's ECO-120 gives a public deployment one front, which serves the pages of every tool, the
regulamin, the reports and the totals; a tool computes. Hydrograf's page has moved there and reads
the public API (ADR-101, ADR-103). The operator's sections, resources, cleanup, DEM processing and the
sewer network, stay in Hydrograf until the front of the operator's own network can take them.

## Options considered

- **Remove the page at once, without a shim (chosen).** ECO-120 asks for it: two copies of a page
  drift, and one would keep people's data in Hydrograf.
- **Keep it as an option for a single computer.** Rejected: the front runs there too, and QGIS, the
  API and its page `/api/v1/docs/` need none.

The operator's page:

- **At `/admin/`, served by the API from its package (chosen).** Its address and a gate's rules stay,
  and nginx needs no file.
- **On Nogat's kit.** Not possible: the kit has no panel since its 2.0.0. Hydrograf's copy of the shell
  is its own code now, without the views of reports, statistics and status.

The map's files, which stood in `frontend/data` and `frontend/tiles`:

- **`instance/data` and `instance/tiles` (chosen).** Beside `data/`, mounted as before by the same settings.
- **Below `data/`.** Rejected: a deployment that names its own directories would need new settings.

## Decision

1. `frontend/`, its pages and their addresses are gone: `/`, `/guide/`, `/terms.html` and every file. nginx is
   a proxy alone; `/` answers with the addresses of the API, any former address the problem `not_found`.
2. `/admin/` is the operator's page, with the four sections and its own `Content-Security-Policy`. It is
   for the operator's own network.
3. The regulamin and the base maps, with their settings, are the front's.
4. The map's files are in `instance/`; the settings that name them keep their names.

5. The routes only that page read are gone with it: `/api/v1/gui`, `/terms`, `/downloads`, `/feedback` and
   `/api/v1/admin/*`, and so are the daily totals and the map's own tiles at `/api/tiles/`. The catchments' tiles
   have no successor, since no page draws them; the other layers are the collections of `/ogcapi/`.
6. The table `feedback` goes by migration 010, which refuses while a report is in it. Rejected: dropping it
   unasked, since Hydrograf cannot know whether the front has the reports, and keeping it, since nobody
   could read them any more.

## Consequences

- People need a front. A person who opens Hydrograf's own address sees JSON.
- A deployment moves two directories once and takes over its reports before the start (USAGE, "Upgrading").
- Hydrograf stores nothing of its users.
- The settings `[nogat.operator]`, `basemaps`, `basemap_mirrors` and `basemap_extra` are read by the front.
- The sources of the page's explanations stay in `docs/INFO_TEXTS_SOURCES.md`, beside the code they cite.
