# ADR-102: The operator's routes under /api/admin/

**Date:** 2026-12-24
**Status:** accepted. Its `/api/v1/admin/` is gone: superseded in part by [ADR-104](0104-the-front-end-moves-to-the-front.md)

## Context

Nogat's DEV-15.22 keeps `/api/v1/` for the tool's API alone: a front passes it whole to the tool's
server. Hydrograf's panel had all its routes there. Its reports, statistics and status are those of
every tool's panel and go to the front with the page. The sections that run the instance, resources,
cleanup, DEM processing and the sewer network, stay in Hydrograf and are reached on the operator's
own network only (ECO-120).

## Options considered

- **Move the operator's routes and answer 404 at the former addresses (chosen).** Hydrograf is before
  1.0, the only page that calls them ships with them, and a script gets a clear refusal.
- **Keep an alias for a release.** Rejected: a front that passes `/api/v1/` would pass the operator's
  routes with it, which is what the move ends.
- **Move the whole admin API.** Rejected: the reports, statistics and status leave Hydrograf soon,
  and two moves are worse than one.

## Decision

1. `resources`, `cleanup`, `bootstrap` and `sewer` are under `/api/admin/`; `feedback`, `stats` and
   `status` stay under `/api/v1/admin/` until the page leaves Hydrograf.
2. Both ask for the admin key, and behind a front for a client's key before it (ADR-101). An address
   under either that no route has answers 401 without the key and 404 with it.
3. The OpenAPI document of `/api/v1` does not hold the operator's routes; `interface/routes.json`
   lists them.

## Consequences

- A gate in front of the panel protects `/api/admin/*` too.
- A deployment's own `nginx.conf` needs the locations of `/api/admin/`; without them uploads above
  1 MB are refused and the log of a running bootstrap arrives late.
