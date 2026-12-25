# ADR-093: English identifiers in the addresses, in Archiwista's project folders and in the public names

> **Superseded in part by [ADR-104](0104-the-front-end-moves-to-the-front.md) (2026-12-24)**: the pages' addresses. The page is the front's.

**Date:** 2026-12-02
**Status:** accepted (2026-12-02; Nogat's ECO decision of the round and standard 1.7). Amends [ADR-065](0065-nogat-visual-identity-and-archiwista-shell.md), [ADR-067](0067-archiwista-sets-as-the-only-kartograf-input.md), [ADR-068](0068-handoff-to-hydrolog-built-by-the-api.md),
[ADR-082](0082-nogat-kit-menu-and-handoff.md) and [ADR-084](0084-public-service-terms-limit-and-statistics.md). Released as the patch Hydrograf 0.8.1.

## Context

Nogat's identifiers are English (DEV-2.1, DEV-2.4, AGI-1.6, DEV-15.2), but no rule named a
GUI's address, the folders a tool writes or Polish words in public names. Hydrograf 0.8.0
served its guide at `/instrukcja/` with 50 Polish anchors of its 122, its terms at
`/regulamin.html` (Nogat DEV-15.7), and named the design hyetograph `hietogram` in five
public names: the request fields `hietogram_type`, `hietogram_alpha` and `hietogram_beta` of
`hydrograph generate`, the result fields `hietogram_type` of its metadata and
`hietogram_types` of `hydrograph scenarios`, and the reason `unknown_hietogram_type`. It also
imported Hydrolog's `BetaHietogram` and the other shape classes and wrote Hydrolog's
`hietogram_type` in the network of its hand-off. On 2026-12-02 it was decided to make all
of them English and ship it as patches, Archiwista's project layout included; the Polish
public names count as an error to be fixed in these patches. Archiwista 0.5.1 names
the project's area folder `areas/` within `archiwista-project/1` (kept at `/1`), and
Hydrolog 0.11.1 renames its own public names, its old ones deprecated through 0.11.x.

## Options considered

- **A. English names; old addresses permanent aliases; old public names deprecated for the
  patch line.**
- **B. Rename without aliases.** A published link (a guide's anchor, `/regulamin.html`) would
  break, and a patch would break every caller of the old request fields, against SemVer.
- **C. Keep the old public names for good beside the new.** A public name is not a published
  link, and a `0.y` minor may break (REL-1.1); two names for ever is the shim principle 12
  forbids.

## Decision

Option A.

1. **The guide at `/guide/`.** `frontend/instrukcja/` is `frontend/guide/`; its stylesheets and
   pictures take English names, and its 50 Polish anchors English ones. nginx answers `308`
   from `/instrukcja` and every path under it to the same path
   under `/guide/`, with a relative `Location`, so the browser keeps the fragment.
   `frontend/js/guide.js` holds the 50 old anchors as permanent aliases: on load and on
   `hashchange` it writes the new anchor with `history.replaceState`, without a new history
   entry, and scrolls to the part. An alias is never written, never linked and never removed.
2. **The terms at `/terms.html`.** `/regulamin.html` answers `308` to it (the API, with or
   without an operator); `GET /api/v1/terms` and `nogat-server/1`'s `terms.url` name
   `/terms.html`, and a redirect is not a page view in the daily totals. The page's title and
   text stay „Regulamin”. Nogat's kit `1.4.2` names the class `nogat-sources-terms`.
3. **Archiwista's `areas/`.** The bootstrap's reader of a project file accepts the area under
   `areas/` or `obszary/`, as `area.path` records it, within `archiwista-project/1`; any other
   folder stays `project_file_invalid`, `/2` and above stay `project_schema_unsupported`, and
   the manifest's member `layout` is ignored. Hydrograf 0.8.1 is deployed before any project
   is migrated (ECO-085's order).
4. **Hydrograf's public names.** `hietogram` becomes `hyetograph`, the word the code already
   used (`hydrograf_hyetograph_*`):
   - the request fields `hyetograph_type`, `hyetograph_alpha` and `hyetograph_beta`. The old
     names stay accepted through 0.8.x: hidden from `commands schema` and OpenAPI, taken under
     the new name by the model, refused as `validation_error` when given beside the new one
     with another value, and answered with the notice
     `{"level": "warning", "code": "deprecated"}` that names the new field and Hydrograf
     0.9.0, which removes them;
   - the outputs carry the new names only, since only Hydrograf's page reads them:
     `metadata.hyetograph_type`, `hyetograph_types` of `hydrograph scenarios`, the reason
     `unknown_hyetograph_type`, and the rainfall's JSON the page hands to a person;
   - the internal names follow: `HYETOGRAPH_TYPES`, `_hyetograph`, `_custom_hyetograph`,
     `renderHyetographChart` and the element ids `…hyetograph…`.
5. **Hydrolog 0.11.1's names.** Hydrograf imports `BetaHyetograph`, `BlockHyetograph`,
   `EulerIIHyetograph`, `Hyetograph`, `HyetographResult` and `hydrolog.precipitation.hyetograph`,
   so none of its code uses a name Hydrolog deprecates, and its hand-off writes
   `hyetograph_type` in the network's design rainfall. Hydrolog 0.11.0 and older refuse that
   field (`unknown_field`), so Hydrolog 0.11.1 is deployed first.
   Until Hydrolog's tag `v0.11.1` exists the pin names the commit of its patch branch; the
   release moves it to the tag.

## Consequences

- Every address of 0.8.0 keeps working: the guide's old path and anchors and the terms'
  old path open what they opened, and the address bar shows the English form.
- nginx's configuration ships with the image: the redirect of `/instrukcja` lives in
  `docker/nginx.conf` and `docker/nginx-ssl.conf.template`, so a deployment recreates nginx.
- Hydrograf 0.8.0 and older cannot read a project Archiwista 0.5.1 has migrated: they report
  its file as `project_file_invalid` (`/area/path`, `area_path`).
- A hand-off of 0.8.1 opens only in Hydrolog 0.11.1 or newer.
- Callers of the old request fields get the notice `deprecated` until Hydrograf 0.9.0, which
  removes the fields; a deliberate, time-boxed exception to Nogat's principle 12, recorded
  in Nogat's ECO decision of the round.
- Tests: `tests/contract/test_guide_anchors.py` and `tests/e2e/test_guide.py` (the anchors),
  `tests/integration/test_site.py` and `test_traffic.py` (the redirects),
  `tests/unit/test_bootstrap_set.py::TestAreaFolders` (`areas/`), and
  `tests/unit/test_public_names.py` (the public names, the hand-off read by
  `hydrolog.testing`, the imports without Hydrolog's `DeprecationWarning`).

## Update 2026-12-24

The request fields `hietogram_type`, `hietogram_alpha` and `hietogram_beta` are removed; no
project of the ecosystem sends them. `hydrograph generate` refuses a field it does not have
(`validation_error`, `extra_forbidden` with the field's name): an ignored old name would have
given the hydrograph of the default storm without a word.
