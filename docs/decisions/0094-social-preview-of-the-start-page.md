# ADR-094: The start page's social preview: Open Graph tags, their address from `[nogat] gui`

> **Superseded by [ADR-104](0104-the-front-end-moves-to-the-front.md) (2026-12-24)**. The page is the front's.

**Date:** 2026-12-02
**Status:** accepted (2026-12-02; Nogat DEV-15.18 and ECO-102 of the standard 1.7). Amends
[ADR-082](0082-nogat-kit-menu-and-handoff.md) and [ADR-084](0084-public-service-terms-limit-and-statistics.md). Released with the patch Hydrograf 0.8.1.

## Context

A link to Hydrograf on LinkedIn shows no card: the start page has no description and no
`og:*` tag, and LinkedIn needs `og:title`, `og:description`, `og:url` and an absolute
`og:image` of at least 1200 × 627 that it can fetch without a login. Nogat's standard 1.7
asks every public GUI's start page for those tags (DEV-15.18): the fixed ones in English, the
image's name and tagline; `og:url` and `og:image` from the GUI's own address of `[nogat] gui`
(DEV-15.4), never from the request's `Host`, and none of the two without that address. The
image is Nogat's `design/social/hydrograf/og-image.png`, copied into the GUI's copy of
Nogat's files and listed with its SHA-256 (DEV-15.6).

Hydrograf's pages are files of `frontend/` that nginx sends after the API has counted them
([ADR-084](0084-public-service-terms-limit-and-statistics.md): the API answers `X-Accel-Redirect`), and while the API is down nginx sends the file
itself (`@page_file`). The API saw only `frontend/nogat/` (`/frontend/nogat` in Docker), for
the regulamin's template.

## Options considered

- **A. The API answers `/index.html` from memory, the marker line filled.** As it answers the
  regulamin; the address is the one the regulamin's `service_url` already names.
- **B. nginx fills the tags (`sub_filter` of an address in its configuration).** The address
  would be written twice, in `nogat.toml` and in nginx's configuration, and
  `docker/nginx.conf` is to stay unchanged.
- **C. The address written into `index.html`.** Wrong for every other deployment, and a page
  of the repository would name one operator's host.

## Decision

Option A.

1. **The page.** `frontend/index.html` carries after its title `<meta name="description">`,
   `og:type` `website`, `og:site_name` and `og:title` `Hydrograf`, `og:description` and
   `twitter:card` `summary_large_image`, the tagline „Watershed delineation and design
   hydrographs on the web”, then the line `<!-- og:address -->`. The raw file is a whole page,
   the marker a plain comment: nginx's `@page_file` sends it while the API is down.
2. **The server.** `start_page` of `api/endpoints/site.py` answers `GET` and `HEAD` of
   `/index.html` (`/` and the SPA's fallback reach it through nginx's `index` and `try_files`)
   with the file, read on every request so a deployed front end is served at once, and the
   marker replaced: with the entry `hydrograf` of `deployment_gui()`, `og:url` (that address
   with the request's query; `/` and `/index.html` are both the start page, its own path
   below the address empty), `og:image` (`nogat/og-image.png` under it), `og:image:type`
   `image/png`, `og:image:width` `1200`, `og:image:height` `630` and `og:image:alt`
   „Hydrograf, Nogat ecosystem: <tagline>”, every value HTML-escaped; without the entry,
   nothing. The answer is `text/html` with `Cache-Control: no-cache`, as nginx's `/_site/`
   gave it; when the API cannot read the file it answers `X-Accel-Redirect` as before. The
   guide, the admin page and the regulamin carry no tag.
3. **The API sees the front end.** `docker-compose.yml` mounts `./frontend` read-only at
   `/frontend` in place of `./frontend/nogat` at `/frontend/nogat`, the instance's data and
   tiles inside it at their tracked mountpoints, as nginx's. A directory, not the file alone:
   a checkout replaces `index.html`, which a bind mount of the file would not follow.
4. **The image.** `frontend/nogat/og-image.png` is Nogat's `design/social/hydrograf/og-image.png`
   at `develop` `843f8dc`, byte for byte, listed in the new `frontend/nogat/nogat.json` in the
   format of Kartograf's (`source`, `commit`, `files` with `from`, `commit` and `sha256`). nginx
   sends it as `image/png` from `location /`; a wrong path would answer the SPA's
   `index.html` with `200`, so the check of a deployment looks at the content type.
   *(Erratum of 2026-12-14, [ADR-091](0091-api-v1-command-catalog-envelopes-and-jobs.md)'s erratum, Nogat DEV-15.20: nginx has no
   fallback to the start page any more, so `/` alone reaches it and a wrong path is `404`.)*

## Consequences

- A link to a deployment that names Hydrograf in `[nogat] gui` shows Hydrograf's card on
  LinkedIn; one that does not carries the fixed tags only.
- `tests/integration/test_site.py` checks the tags with and without the entry, the query kept
  and escaped and the `Host` ignored; `tests/contract/test_frontend_kit.py` checks the raw
  page and the manifest's hashes.
- A deployment recreates the API container for the new mount (`docker compose up -d api`).
- [ADR-082](0082-nogat-kit-menu-and-handoff.md): the front end's copies of Nogat's files beside the kit have a manifest,
  `nogat/nogat.json`. [ADR-084](0084-public-service-terms-limit-and-statistics.md): `/index.html` is answered by the API, not by `X-Accel-Redirect`,
  and the API's mount is `./frontend`.
