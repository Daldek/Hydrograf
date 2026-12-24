# ADR-084: Hydrograf as a public service: the regulamin, the request limit in the app, logs without addresses, daily totals and a form without contact

> **Superseded in part by [ADR-104](0104-the-front-end-moves-to-the-front.md) (2026-12-24)**: the regulamin, the pages, the daily totals and the reports are the front's. The limits and the logs stay.

> **Amended by [ADR-099](0099-the-users-design-depth-replaces-pmaxtp.md) (2026-12-24):** the regulamin keeps no block `pmaxtp`: Hydrograf
> holds no PMAXTP data, and the service's lines are G and SG.

> **Amended by [ADR-085](0085-gugik-and-soilgrids-lines-own-files-and-logs.md) (2026-11-13):** the logs follow Nogat's ECO-066: `core/nogat_logging.py`
> writes access, app and lifecycle records to `<state_dir>/hydrograf/logs/`, deleted after 14
> days; nginx keeps no log and passes no `X-Request-ID`; Docker's log driver is `local`;
> journald, `docker/journald.conf` and structlog are gone. The regulamin drops the blocks
> `copernicus` and `esri`.

> **Amended by [ADR-086](0086-admin-panel-on-the-nogat-kit.md) (2026-11-14):** the admin paths are `/admin` (308 to `/admin/`),
> `/admin/` and `/api/admin/*`; `/admin.html` is gone. The panel's requests are limited but
> counted in no daily total, and its answers carry `Cache-Control: no-store`.

> **Amended by [ADR-091](0091-api-v1-command-catalog-envelopes-and-jobs.md) (2026-11-25):** the client's address is the right-most address of
> `X-Forwarded-For` that is no loopback or private hop; nginx appends its peer
> (`$proxy_add_x_forwarded_for`) and sends no `X-Real-IP`, and `CF-Connecting-IP` is not
> read. A client runs at most 2 jobs (429 `job_limit`). The routes are under `/api/v1`,
> the admin paths `/admin`, `/admin/` and `/api/v1/admin/*`; `analyses_run` counts the
> design depths and the start of a hydrograph's or a network's job.

> **Amended by [ADR-093](0093-english-identifiers.md) (2026-12-02):** the regulamin is served at `/terms.html`;
> `/regulamin.html` answers `308` to it and is no page view of the daily totals, and
> `GET /api/v1/terms` and `nogat-server/1`'s `terms.url` name `/terms.html`. Its title and text
> stay „Regulamin”.

> **Amended by [ADR-094](0094-social-preview-of-the-start-page.md) (2026-12-02):** the API answers `/index.html` itself, the start page
> read from `./frontend` (mounted at `/frontend`, not only `./frontend/nogat`) with its Open
> Graph tags filled from the entry `hydrograf` of `[nogat] gui` (Nogat DEV-15.18), not with
> `X-Accel-Redirect`; the admin page and the guide keep it.

**Date:** 2026-11-13
**Status:** accepted; amended 2026-11-13 (kit 0.6.0 without the block `imgw-terms`: Nogat
ECO-065; below)

## Context

Every public GUI of the ecosystem has one regulamin, with the rules that make its text true
(decided 2026-11-13). Nogat set them in DEV-15.7 to DEV-15.12 and the table
`operator` of DEV-18.1 (ECO-061 to ECO-063, kit 0.4.0 with regulamin 1.0, Nogat `develop`
`2b513d0`):

- DEV-15.7: the kit's `nogat-terms.html`, filled from `[nogat.operator]`, at
  `regulamin.html`; a link „Regulamin” in every view and in the app menu (`terms`);
- DEV-15.8: the statement of the service beside it;
- DEV-15.9: 300 requests in 60 s per client address by default, static files not
  counted, 429 with `Retry-After`, a Polish page or the problem `rate_limited`, the
  address in memory for the window only;
- DEV-15.10: no client address in any log, access, error or application; logs deleted
  after 14 days;
- DEV-15.11: daily totals only, a visitor being an HMAC of the address and the User-Agent
  under a salt drawn daily and kept in memory;
- DEV-15.12: „Zgłoś uwagę” with the text and the view's context, no contact field.

Hydrograf before this decision: nginx (`docker/nginx.conf`) limited `/api/` to 10 r/s
with a burst of 20, tiles to 30 r/s, the admin API to 5 r/s and the form to 1 r/min, keyed
by `$binary_remote_addr`; behind the Cloudflare Tunnel that is the tunnel connector's
address on the Docker network, so every client shared one
bucket, and the 429 was nginx's HTML page (the AGI-6.3 deviation of `CLAUDE.md`). The
access log wrote `$remote_addr`, `$remote_user` and the referrer, the error log the
`error` level with `client:`, uvicorn its own access log, and json-file kept up to
500 MiB per container, months of lines. The form ([ADR-053](../DECISIONS.md#adr-053-feedback-testerow-z-opt-in-diagnostyka-po-stronie-klienta)) sent an optional contact, the
page's URL and, opted in, diagnostics with the User-Agent, the URL and the last 50 events;
the server stored the User-Agent of every report. nginx served the HTML pages, which the
API never saw. The API ran one process under the development override (`--reload`) and
two workers under the prod overlay.

## Options

Limit:

- A. nginx `limit_req` keyed by the client's address (`real_ip_header CF-Connecting-IP`),
  the error log at `crit`: a leaky bucket, not „300 in 60 s”; `Retry-After` and the
  Polish text only as fixed strings; the daily totals still need the app.
- B. The app: one fixed window per address in the process's memory for pages and routes;
  the address from `CF-Connecting-IP`, believed only through the private hops of the
  tunnel and nginx; nginx never learns the client's address.

Pages:

- C. nginx serves the HTML and counts nothing: no page views, no limit on pages.
- D. nginx asks the API first (`auth_request`): a 429 page made by nginx.
- E. nginx passes each page to the API, which counts and limits it and answers
  `X-Accel-Redirect` to the file; nginx sends the file.

Logs kept 14 days:

- F. json-file or local: rotation by size only, the active file of nginx holds months.
- G. The journald driver and the host's journal with a time limit.
- H. Daily files and a pruning job of our own.

Reports of the old form (30 on production, 3 with a contact):

- I. Drop `contact` and `user_agent` and turn `page_url` and `diagnostics` into `context`:
  deletes what those reports hold before the operator has handled them.
- J. A column `context` for new reports; the old columns stay with the old reports until
  the operator has handled them, and a later migration drops them.

## Decision

B, E, G and J.

- The regulamin (`core/terms.py`): the kit's template (kit 0.4.0 copied into
  `frontend/nogat/`, mounted into the API at `/frontend/nogat`) filled once per process
  from `[nogat.operator]` of the `nogat.toml` in NOGAT_CONFIG (Docker mounts the host's
  file at `/config/nogat.toml`, `/dev/null` without it) and the entry `hydrograf` of the
  table `gui`; the blocks `pmaxtp` (with `imgw-terms` until kit 0.6.0, below), `gugik`,
  `copernicus`, `isric`, `wody-polskie`, `osm` and `esri`; served at `/regulamin.html`.
  `GET /api/terms` gives the front end its address and the operator's e-mail, both null
  without an operator: no footer, no menu entry, no e-mail under the form. The table `gui`
  now comes from HYDROGRAF_GUI and, when that is empty, from the same file (DEV-18.1's
  order), which amends [ADR-082](0082-nogat-kit-menu-and-handoff.md).
- The footer of the map (`#site-footer`, `js/terms.js`) and of the guide: the statement
  and „Regulamin”; the app menu gets `terms`.
- The limit and the totals (`api/traffic.py`, `core/request_limit.py`, `core/usage.py`):
  a middleware inside the request ID's; pages and routes 300 in 60 s per address
  (HYDROGRAF_REQUEST_LIMIT, HYDROGRAF_REQUEST_WINDOW), map tiles ten times that in the
  same window instead, the form besides at most 5 reports in 5 minutes, `/health` not
  counted. Over a limit: `Retry-After` with the seconds to the end of the address's
  window, the Polish page for a page, the problem `rate_limited` for a route (documented
  as 429 of every `/api/` operation), which amends [ADR-059](0059-rest-errors-as-problem-json.md). Ended windows are forgotten
  within 5 s. Visitors, page views (GET of a page served), analyses (successful
  delineations of a watershed or a network, hydrographs, terrain profiles) and downloads
  (`POST /api/downloads`, which the front end sends for each file it saves; it builds
  them in the browser) are stored as one line per UTC day of
  `<data_dir>/hydrograf/stats.jsonl` (HYDROGRAF_DATA_DIR, `/data` in Docker) every
  10 minutes, at 00:00 UTC and at shutdown; a restart adds to the day's line.
  `stations_opened` is 0: Hydrograf has no stations.
- One process: the prod overlay runs uvicorn without `--workers`, so the limit and the
  distinct visitors are those of the one process.
- nginx: no `limit_req`; the access log `$time_iso8601 "$request_method $request_uri"
  $status $body_bytes_sent request_time upstream_time request_id "$http_user_agent"`; the
  error log at `crit`; `X-Real-IP` is nginx's peer, `X-Forwarded-For` goes. Pages pass to
  the API (`\.html$`, `/admin` rewritten to `/admin.html`) and come back as
  `X-Accel-Redirect` to the internal `/_site/`; with the API down or starting nginx sends
  the file itself. uvicorn runs with `--no-access-log`; `api.main` logs each request
  with its method, path, status, duration and ID, never its client.
- The containers of nginx and the API log to journald (`tag` the container's name);
  `docker/journald.conf` gives the host's journal `MaxRetentionSec=12day` with daily
  files, at most 14 days. PostgreSQL keeps json-file: its log has no client of the
  service.
- „Zgłoś uwagę”: `{message, context: {view, station, parameters}}`, any other member
  refused with 400; the server adds `context.app_version` and stores no User-Agent.
  Migration 007 adds `context` and comments the old columns; the admin list gives each
  report `context` and `legacy` (the old fields, null for new reports). The form shows
  the DEV-15.12 line with the operator's e-mail; `js/diagnostics.js` with its event log
  and its wrapper of `fetch` is gone, which supersedes [ADR-053](../DECISIONS.md#adr-053-feedback-testerow-z-opt-in-diagnostyka-po-stronie-klienta).
- Admin: `/admin`, `/admin.html` and `/api/admin/*` stay, with `X-Admin-Key`; Cloudflare
  Access protects them in front of the tunnel.

## Consequences

- The address of a client exists only in the API's memory: in the window of its limit
  and, through the day, as a salted hash. nginx never knows it behind the tunnel; neither
  log of a request names it.
- Every page load costs one more request to the API, and pages count against the limit;
  a page still loads while the API restarts.
- The deployment sets NOGAT_CONFIG and installs `docker/journald.conf` before the date
  `terms_effective`; without the first there is no regulamin, without the second the
  journal keeps the logs longer than the regulamin says.
- A deployment with the prod overlay loses its second worker: two heavy requests share one
  process's CPU, threads running the I/O and the GIL-free parts in parallel.
- The 30 reports of production's form before this decision keep their contact (3), page
  URL, User-Agent and diagnostics until the operator deletes them; the migration that
  drops those columns follows.
- `X-Request-ID` no longer reaches the operator through the form; a person who wants an
  answer writes an e-mail.

## Amendment 2026-11-13: kit 0.6.0, the providers' terms linked (Nogat ECO-065)

Nogat's ECO-065 (develop `b29eada`) leaves the summary of the IMGW-PIB terms out of every
product. Kit 0.6.0, copied byte for byte into `frontend/nogat/`, has no block `imgw-terms`:
its § 5 says once that the providers' terms govern the data taken from the service, and
each source block holds the provider's lines and the link to its terms or licence (for
PMAXTP RK, „Regulamin danych PMAXTP: …”). `core/terms.py` no longer adds `imgw-terms` to
the blocks it keeps; the blocks are `pmaxtp`, `gugik`, `copernicus`, `isric`,
`wody-polskie`, `osm` and `esri`. The footer's statement (DEV-15.8) is unchanged. The page
is filled once per process, so a deployment serves the new regulamin after its restart.

## Amendment 2026-11-14: no footer (Nogat DEV-15.7, DEV-15.8)

Decided 2026-11-14: the footer goes, since with the statement of DEV-15.8 it took space,
and „Regulamin” is easy to reach elsewhere. The statement stays as the opening of § 3 of
the regulamin (its text and version 1.0 unchanged); no view shows it. A public view links
„Regulamin”, in a new tab, in three places only: the menu „Aplikacje” (the kit's `terms`,
unchanged); a small, muted last item of its left navigation, `#terms-link`, which
`js/terms.js` shows (the rail of the map, the last item of the bottom bar on phones, and
under the guide's table of contents); and the welcome window, whose content from the kit's
`fillSources` ends with „Regulamin serwisu”. The strip `<nogat-sources>` and its dialog
(„Źródła i warunki”, with „Regulamin serwisu”) stay as they are: the providers' lines on
screen are required by IMGW-PIB § 5. The page without an operator is unchanged: no link
anywhere.
