# Hydrograf: watershed delineation and design hydrographs for Poland

Hydrograf is a web application for watershed delineation, catchment parameters and design hydrographs in Poland. Click a point on the map to get the watershed boundary and its parameters (area, slopes, land cover, SCS-CN curve number, soil groups), then generate a design hydrograph from the design rainfall depth you enter or from your own rainfall series. Map interface, REST API and admin panel; FastAPI over PostGIS.

## When to use

- Delineate the watershed of a point or a stream segment in Poland from a digital elevation
  model (DEM, Polish NMT) and read its parameters: area, perimeter, slopes, hypsometric
  curve, shape indices, hydraulic length, land cover, CN and soil groups (HSG).
- Generate a design hydrograph for a catchment of up to 250 km² with the SCS-CN method and
  the antecedent moisture condition AMC I, II or III: the design rainfall depth P [mm] you
  enter for a duration of 5 min to 72 h, spread by a beta or block hietogram and optionally
  reduced by your own areal reduction factor, or your own rainfall series (typed, pasted or
  imported from CSV, such as a daily series exported by
  [Obserwator](https://github.com/Daldek/Obserwator)); SCS, Snyder or Nash unit hydrograph.
  Advanced mode lets you change the catchment parameters before the calculation.
- Look at streams, catchments, land cover, depressions, a storm-sewer network, the flood
  hazard map (MZP) of Wody Polskie and the results of external analyses (for example SFINCS
  flood depths from Hydraulik) on an interactive map, and cut a terrain profile along a line
  with the water level of the results you show.
- Work in a map interface in the Nogat visual identity: light and dark theme, a phone
  layout, (i) explanations with formulas next to the results, and a welcome dialog. The
  "Instrukcja" button in the top bar opens that dialog and links to the scrolling guide
  at `/guide/` (its former address `/instrukcja/` answers 308 to it).
- Run your own instance, for a municipality or a consultancy: the data stay in your
  PostGIS database.

## When not to use

| Need | Use instead |
|---|---|
| Catchments above 250 km² (the limit of SCS-CN) or other rainfall-runoff methods | [Hydrolog](https://github.com/Daldek/Hydrolog) as a library, or an external model such as HEC-HMS |
| Hydraulic modelling: flood inundation maps, channel routing, reservoir retention | [Hydraulik](https://github.com/Daldek/Hydraulik) (SFINCS flood models, in research), or HEC-RAS and EPA SWMM |
| Areas outside Poland | QGIS with GRASS or WhiteboxTools on your own DEM |
| Downloading spatial data files or browsing the downloaded stores | [Kartograf](https://github.com/Daldek/Kartograf), [Archiwista](https://github.com/Daldek/Archiwista) |
| Precipitation series, station data, PMAXTP design depths to look up | [Obserwator](https://github.com/Daldek/Obserwator) (the form names it as a place to look a depth up; Hydrograf never calls it) |
| User accounts, saved analyses, PDF reports, real-time or forecast data | not provided |

## Run

Requirements: Docker with Compose for the full stack; for development also Python 3.12 or
newer and [uv](https://docs.astral.sh/uv/). The map needs a browser with WebGL 2 (Chrome 56,
Firefox 51, Edge 79, Safari 15 or newer); without it the panels work without a map.

```bash
git clone https://github.com/Daldek/Hydrograf.git
cd Hydrograf
cp .env.example .env      # set POSTGRES_PASSWORD
docker compose up -d      # PostGIS, API and web server
```

The map is at `http://localhost:8080` (the port is `HYDROGRAF_PORT`), the admin panel at
`/admin/` (it asks for the admin key; see [Admin panel](#admin-panel)), and the scrolling user
guide at `/guide/` (on the test server: https://hydrograf-test.debever.pl/guide/),
linked from the map's top-bar "Instrukcja" button via the welcome dialog. The API is under
`/api/v1` (see [API](#api)), the map's vector tiles under `/api/tiles/` and the health
check at `/health`. The web server listens on the loopback interface
only (`127.0.0.1:${HYDROGRAF_PORT:-8080}`). In development `docker-compose.override.yml` is
loaded automatically (hot reload, the code mounted from `./backend`).

The API needs data before it can delineate: a one-off preprocessing of the DEM and its
derivatives for your area. The easiest way is the admin panel (in „Przetwarzanie NMT” give a
bounding box or a boundary file and press „Uruchom”); the same from the command line, which
takes a few hours for a large area:

```bash
cd backend
uv sync --locked
uv run python -m scripts.bootstrap --bbox "20.8,52.1,21.2,52.4"
```

The pipeline downloads the DEM from GUGiK, land cover from the topographic database BDOT10k
and soil data from SoilGrids, and writes
`frontend/data/instance.json`, from which the welcome dialog and the guide name the data area
(`--area-name`). The
[scripts README](https://github.com/Daldek/Hydrograf/blob/main/backend/scripts/README.md)
describes every script.

Development without Docker for the API:

```bash
docker compose up -d db
cd backend
uv run alembic upgrade head
uv run uvicorn api.main:app --reload   # API on :8000, OpenAPI at /docs and /api/v1/openapi.json
```

### First request

```bash
curl -s 'http://localhost:8080/api/v1/watershed/delineate?latitude=52.23&longitude=21.01&threshold_m2=10000'
```

The answer is the envelope `hydrograf-result/1`, whose `result` holds `mode` (`precomputed`
with a threshold, `precise` without), `watershed` (`boundary_geojson`, `outlet`,
`morphometry`, `land_cover_stats`, `hsg_stats` and the flow paths), `stream` (the selected
segment) and `upstream_segment_indices` (the segments above it). A hydrograph for the same
point runs as a job:

```bash
curl -s -X POST http://localhost:8080/api/v1/jobs \
  -H 'Content-Type: application/json' \
  -d '{"command": "hydrograph generate", "options": {"latitude": 52.23, "longitude": 21.01, "precipitation_mm": 40, "duration_min": 60}}'
```

The answer is the job (`nogat-job/1`); `GET /api/v1/jobs/<id>` follows it until it ends and
`GET /api/v1/jobs/<id>/result` gives the envelope, whose `result` holds `precipitation`
(total and effective depths), `hydrograph` (`times_min`, `discharge_m3s`,
`peak_discharge_m3s`, `time_to_peak_min`, `total_volume_m3`), `water_balance` and `metadata`
(the time of concentration and the methods used).

### API

Every operation is a command of Hydrograf's catalog (Nogat AGI §2 and §6, ADR-091), named
`<group> <verb>` and served at `/api/v1/<group>/<verb>`; the table under
[Capabilities](#capabilities) lists them. What a command takes and gives:

```bash
curl -s 'http://localhost:8080/api/v1/commands/list'
curl -s 'http://localhost:8080/api/v1/commands/schema?command=hydrograph%20generate'
curl -s 'http://localhost:8080/api/v1/server'
```

The list (`hydrograf-command-list/1`) names each command with its route; the schema
(`hydrograf-commands/1`) gives its options with their types, units, bounds and enums, its
rules, an example call with an excerpt of its answer and the error codes it can answer;
`/api/v1/server` (`nogat-server/1`) gives the version, the API's base, the GUI's address
and the regulamin. The OpenAPI document is at `/api/v1/openapi.json`, each command one
operation with the `operationId` `hydrograf_<group>_<verb>`. A command that reads a point
is a `GET` with query parameters; one that takes a geometry or a series is a `POST` with a
JSON body. Every answer of a command is the envelope `hydrograf-result/1`:
`{"status": "ok", "result": {"schema": "hydrograf-<kind>/1", …}, "notices": […]}`.

The two long commands, `hydrograph generate` and `network delineate`, run only as jobs:
their own routes answer 409 `conflict` with the reason `run_as_job`. `POST /api/v1/jobs`
with `{"command": …, "options": …}` answers 202 with the job and `Location: jobs/<id>`;
`GET /api/v1/jobs/<id>` gives its state (`queued`, `running`, then `succeeded`, `failed`,
`cancelled` or `interrupted`), `GET /api/v1/jobs/<id>/result` its envelope or its problem
(409 `job_running` before it ends), and `POST /api/v1/jobs/<id>/cancel` cancels it. A job
is kept one hour after it ends (then 404, reason `job_expired`); a restart of the server
ends the running ones `interrupted`. A client runs at most 2 jobs at once.

The map's vector tiles stay outside the API at `/api/tiles/{layer}/{z}/{x}/{y}.pbf`: they
are the map's own files, no command. The former routes under `/api/` (such as
`/api/delineate-watershed`) are gone; the
[changelog](https://github.com/Daldek/Hydrograf/blob/main/docs/CHANGELOG.md) maps each to
its command.

## Deploy

Production runs `docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d`: the
database password from `SECRETS_DIR`, the admin key file required, no reload, one API
process; the test server is reached through a Cloudflare Tunnel. Every variable is listed in
[`.env.example`](https://github.com/Daldek/Hydrograf/blob/main/.env.example); secrets come
from the environment or from files outside the checkout, and `.env` is not committed.
[docs/USAGE.md](https://github.com/Daldek/Hydrograf/blob/main/docs/USAGE.md) has the
details:

- the variables by group;
- the admin key in one host file, `~/.config/nogat/keys/hydrograf-admin.key`, named in `.env`
  by `ADMIN_API_KEY_HOST_FILE` with the group `HYDROGRAF_SECRETS_GID`, never as a value;
- `NOGAT_CONFIG`, the deployment's `nogat.toml`, whose table `[nogat.operator]` makes
  Hydrograf a [public service](#public-service), and `NOGAT_STATE_DIR`, the directory of the
  logs;
- the base maps the map offers (Nogat DEV-15.15, ADR-089): `basemaps`, `basemap_mirrors` and
  `basemap_extra` of that `nogat.toml` (`HYDROGRAF_BASEMAPS` or `NOGAT_BASEMAPS` for an API
  run on the host); a wrong value stops the API at start, and a copy or an own base map
  needs its origin in the deployment's nginx file;
- a second instance beside the first on the same Docker host, with its own compose project
  and env file;
- the service logs in `<state_dir>/hydrograf/logs/` (Nogat DEV-12.4 to DEV-12.9): 14 days,
  no client address (ADR-084), and how to read them.

### Public service

Hydrograf is open to anyone without signing in (Nogat DEV-15.7 to DEV-15.12, ADR-084):

- **Regulamin.** With `[nogat.operator]` in the file of `NOGAT_CONFIG` the API fills Nogat's
  regulamin (`frontend/nogat/nogat-terms.html`, kit 1.3.0, regulamin 1.1) once per process with the
  operator and the entry `hydrograf` of the table `gui`, and serves it at `/terms.html` (its
  former address `/regulamin.html` answers 308 to it).
  The link „Regulamin” (in a new tab) is at the bottom of the left rail, under the guide's
  table of contents, in the welcome window and in the menu „Aplikacje”.
- **Request limit.** Pages and API routes: 300 requests in 60 s per client address
  (`HYDROGRAF_REQUEST_LIMIT`, `HYDROGRAF_REQUEST_WINDOW`). The map's vector tiles
  (`/api/tiles/`) have a tile limit of their own instead: ten times the limit in the same
  window, 3,000 requests in 60 s by default, since one map move loads dozens of tiles.
  „Zgłoś uwagę” (`POST /api/v1/feedback`) has besides at most 5 reports in 5 minutes, and a
  client runs at most 2 jobs at once. `/health` and the static
  files that nginx serves are not counted. Over a limit the answer is 429 with
  `Retry-After`: a Polish page for a page, the problem `rate_limited` for a route. The client
  address is the right-most address of `X-Forwarded-For` that is no loopback or private hop
  (nginx appends its peer, the tunnel or Latarnik puts the client before it; Nogat AGI-6.9);
  it stays in the API's memory for its window and a job's run only.
- **Statistics.** One line per UTC day in `<data_dir>/hydrograf/stats.jsonl`
  (`HYDROGRAF_DATA_DIR`; `/data` in Docker, `HYDROGRAF_DATA_PATH` on the host), rewritten every
  10 minutes, at 00:00 UTC and at shutdown: `date`, `visitors` (distinct pairs of address and
  User-Agent of the day, counted as HMAC-SHA-256 hashes under a salt drawn daily and kept in
  memory only), `page_views` (GETs of a page served: the map, the guide, the regulamin),
  `stations_opened` (always 0: Hydrograf has no stations), `analyses_run`
  (successful delineations of a watershed and terrain profiles, and the jobs
  of a hydrograph or a network when they start; not the previews) and `downloads` (files
  the interface saves: hietogram CSV and JSON, the hand-off file; the
  interface reports each to `POST /api/v1/downloads`). Nothing
  else is stored. The requests of the admin panel count in no total (Nogat DEV-15.13).
- **„Zgłoś uwagę”.** The form sends the text and the view's context (the map mode, the map and
  the analysis settings); the server adds the app version and stores no User-Agent and no
  address. It has no contact field: it says „Nie wpisuj danych osobowych. Jeśli chcesz
  odpowiedzi, napisz na” the operator's e-mail.

The limit and the visitors live in the memory of one process: run the API with one uvicorn
process (the Compose files do).

### Admin panel

The panel is Nogat's kit page at `/admin/` (Nogat DEV-15.13, ADR-086; `/admin` answers 308
to it): „Zgłoszenia”, „Statystyki” and „Stan” of the kit, then Hydrograf's „Zasoby”,
„Przetwarzanie NMT”, „Czyszczenie” and „Granice i kanalizacja”. Its API is under
`/api/v1/admin/`; every route needs the header `X-Admin-Key` with the key of `ADMIN_API_KEY`
or of the file `ADMIN_API_KEY_FILE` names (a deployment's
`~/.config/nogat/keys/hydrograf-admin.key`, see [Deploy](#deploy)), read on
every request. No key is generated or logged: without one
every admin route answers 401 with `admin_key_not_configured`. The access paths are
`/admin`, `/admin/*` and `/api/v1/admin/*`, nothing else; Cloudflare Access protects them
besides the key. Every admin answer is `Cache-Control: no-store`; the page has CSP
`'self'` (its `img-src` and `connect-src` admit the area map's base map, GUGiK's
OpenStreetMap, and `worker-src` MapLibre's worker of `vendor/`) and its requests stay under
the request limit.

A GET of `/api/v1/admin/status` gives the app, its version, start and uptime, `data_dir`
(`HYDROGRAF_DATA_DIR`) with its free disk, and three checks: `database` (PostGIS answers),
`catchment_graph` (the graph of the delineation is in memory; `warning` while it loads and
when it is not) and `data_dir` (`<data_dir>/hydrograf`, where the statistics are written,
is writable).
A GET of `/api/v1/admin/stats?from=&to=` gives the days of `stats.jsonl` between the two UTC days
(default the last 30) with the current day as counted so far, and the sums of every total
but `visitors`.

## Capabilities

| Task | Route (prefix `/api/v1`) | Data source |
|---|---|---|
| Delineate a watershed and compute its parameters | `GET /watershed/delineate` | DEM and BDOT10k (GUGiK), SoilGrids |
| Preview of the sub-catchments of a delineation, for the animation of the interface | `GET /watershed/preview` | preprocessed data |
| Network of subcatchments, reaches and junctions at a closing section and control points above it, with its hand-off to Hydrolog | `POST /jobs` with `network delineate` | preprocessed data, saved rasters, DEM (GUGiK) |
| The same network composed on the catchment graph in a fraction of a second, before its characteristics: snapped points, ids, areas, outlines, reach lengths | `POST /network/preview` | preprocessed data, saved rasters around the points |
| Design hydrograph and water balance, with AMC I to III, from the design depth you enter or your own rainfall series | `POST /jobs` with `hydrograph generate`, `GET /hydrograph/scenarios` | the depth you enter, or your own series |
| Terrain profile along a line, with the water levels of the analysis results | `POST /terrain/profile` | DEM (GUGiK), analysis results (`frontend/data/results/`) |
| Everything known at one point of the map: coordinates, terrain, stream, land cover with its CN, soil group, sub-catchment, water of the analysis results | `GET /point/identify` | preprocessed data, analysis results |
| Optional layers that hold data (storm sewer) | `GET /layers/availability` | database |
| Vector tiles of streams, catchments, land cover, sewer network, served outside the API at `/api/tiles/{layer}/{z}/{x}/{y}.pbf`; the thresholds of the streams and sub-catchments | `GET /layers/thresholds` | preprocessed data |
| Closed depressions of the terrain | `GET /depressions/list` | DEM (GUGiK) |
| Feedback: a text and the context of the view | `POST /feedback` | none |
| The other GUIs of the ecosystem that this deployment runs, for the top bar's menu „Aplikacje” | `GET /gui` | `HYDROGRAF_GUI` or the `nogat.toml` of `NOGAT_CONFIG` |
| The base maps the map offers: the entries of Nogat's catalogue the deployment allows, then its own | `GET /basemaps` | `frontend/nogat/nogat-basemaps.json` and the settings `basemaps`, `basemap_mirrors`, `basemap_extra` |
| The address of the regulamin and the operator's e-mail, both null without an operator | `GET /terms` | the `nogat.toml` of `NOGAT_CONFIG` |
| Count one file that the interface saved, for the daily statistics | `POST /downloads` | none |
| The command catalog, a command's options and examples, the server's description; the jobs of the long commands | `GET /commands/list`, `GET /commands/schema`, `GET /server`, `POST /jobs` | none |
| Administration: reports, statistics, status, resources, DEM processing, cleanup, boundary and sewer upload | `/admin/*` with the `X-Admin-Key` header (see [Admin panel](#admin-panel)) | none |

The base maps of the interface are those of Nogat's kit (`frontend/nogat/nogat-basemaps.json`,
ADR-089): OpenFreeMap in the kit's grey style with Polish names (vector), the grey
OpenStreetMap of GUGiK and the orthophoto of GUGiK, the browser
keeping the choice; the flood hazard map (MZP) of Wody
Polskie is an overlay from their WMS service. The results of external analyses (for
example SFINCS runs of Hydraulik) are tile layers listed in the manifest
`frontend/data/results/index.json` (schema `hydrograf-results/1`). The interface is static
vanilla JS with the map on MapLibre GL JS (ADR-092), vendored in `frontend/vendor/` (no page
loads a script, style or font from another site), in the Nogat visual identity
(`frontend/css/tokens.css`) with Nogat's GUI kit (`frontend/nogat/`: the menu „Aplikacje”,
the hand-off, the strip of sources, the base maps, the charts with their zoom and PNG, the
regulamin template and the admin panel). Hydrograf uses
[Hydrolog](https://github.com/Daldek/Hydrolog) for the
calculations and [Kartograf](https://github.com/Daldek/Kartograf) for the spatial data. The
design rainfall depth is the user's: the form names
[Obserwator](https://github.com/Daldek/Obserwator) as a place to look a PMAXTP depth of
IMGW-PIB up, and Hydrograf neither calls it nor stores what the user takes from it (until
0.9.0 the depth came from PMAXTP through the package `obserwator`; ADR-095).

## For AI agents

Hydrograf is a service with preprocessing scripts, not a command-line tool or an MCP
server, so it has no `AGENTS.md` and no `llms.txt`. Its API is a command catalog for
agents (Nogat AGI §2, ADR-091): `GET /api/v1/commands/list` names every command with its
route and `GET /api/v1/commands/schema` gives its options, rules, examples and error
codes (see [API](#api)); the OpenAPI document is at `/api/v1/openapi.json`, with `/docs`
as the interactive page.
Developing this repository? Read
[CLAUDE.md](https://github.com/Daldek/Hydrograf/blob/main/CLAUDE.md).

## Related tools

- [Hydrolog](https://github.com/Daldek/Hydrolog): hydrological calculations (time of
  concentration, hietograms, unit hydrographs), used as a library.
- [Kartograf](https://github.com/Daldek/Kartograf): downloads the DEM, land cover and soil
  data that the preprocessing needs.
- [Obserwator](https://github.com/Daldek/Obserwator): IMGW-PIB's and ČHMÚ's data, where
  you can look a design depth up and export a rainfall series that Hydrograf imports.
- [Hydraulik](https://github.com/Daldek/Hydraulik): planned as a compute node for the
  hydraulic models of a catchment.
- [Archiwista](https://github.com/Daldek/Archiwista): browser of the Kartograf data stores.
- For other countries or custom terrain analysis, prefer QGIS with GRASS or WhiteboxTools.

## Errors and exit codes

Every error of the API is `application/problem+json` (RFC 9457) with `type` (the entry of
the code in the
[shared registry](https://github.com/Daldek/Nogat/blob/main/standards/ERROR_REGISTRY.md)),
`title`, `status`, `detail`, `instance`, `code`, `hint` when a fix is known, `details` (its
`reason` names the cause) and, for invalid values, `errors[]` with a JSON Pointer for each
value. A problem of a command, or of a job's result, names the command in `command`. The
HTTP status comes from the registry: invalid requests are 400, not 422. The
texts are English, and Polish with `Accept-Language: pl` (the interface sends it); codes
and `details` do not change with the language. The codes you meet most:

| Code | Status | When |
|---|---|---|
| `validation_error` | 400 | a value of the request is wrong; see `errors[]` |
| `not_found` | 404 | no catchment at the point, or an unknown route |
| `no_data` | 404 | the request is valid but there is no elevation data |
| `unsupported` | 422 | the catchment is above 250 km² or lacks the parameters of the chosen model |
| `unauthorized` | 401 | the `X-Admin-Key` of the admin panel is missing or wrong, or the server has no key |
| `conflict` | 409 | a long command called at its own route (`run_as_job`: start it as a job), or the result of a job that has not ended (`job_running`) |

Over the request limit every route answers 429 with `Retry-After` and the problem
`rate_limited` (`details`: `reason` `request_limit`, `tile_limit` or `feedback_limit`,
`retry_after_s`, `limit`, `window_s`); a third job of one client answers it with `reason`
`job_limit`. Only the gateway errors of nginx (502, 504) are not
problem documents. The preprocessing scripts exit with 0 on success, 1 on failure and 2
when the command line is invalid; a refusal of the bootstrap (a set of an Archiwista
project, the shared store) exits with the code of the registry, listed in the
[scripts README](https://github.com/Daldek/Hydrograf/blob/main/backend/scripts/README.md).

## Data and licensing

| Source | Data | Licence |
|---|---|---|
| GUGiK | DEM (NMT), BDOT10k land cover and hydrography; the orthophoto (WMTS) and the grey OSM basemap of geoportal.gov.pl | GUGiK's conditions of reuse (https://www.gov.pl/web/gugik/ponowne-wykorzystanie-informacji-sektora-publicznego): every response, view, export, image and hand-off with NMT or BDOT10k data carries G, „Źródło: Główny Urząd Geodezji i Kartografii – GUGiK, `<products>` (wytworzono `<period>`, pozyskano `<date>`); dane przetworzone”, dated from the Kartograf metadata of the files the instance used (`sources` of `frontend/data/instance.json`); the orthophoto is credited „Ortofotomapa © GUGiK” on the map |
| ISRIC SoilGrids | soil texture, input of the HSG groups | CC BY 4.0: the products with soil groups carry SG, „Źródło: ISRIC – World Soil Information, SoilGrids, licencja CC BY 4.0 (…); dane przetworzone” |
| IMGW-PIB, ČHMÚ | only in your own rainfall series, as Obserwator's series export holds them (`derived_from` `imgw` or `chmu`) | IMGW-PIB's terms of danepubliczne.imgw.pl: a product made with an `imgw` series carries S, „Źródłem pochodzenia danych jest Instytut Meteorologii i Gospodarki Wodnej – Państwowy Instytut Badawczy”, P, the note that the data were processed, and the link to the terms (https://danepubliczne.imgw.pl/regulations); a `chmu` series carries ČHMÚ's source with CC BY 4.0 and its processing note |
| Wody Polskie (KZGW, ISOK) | flood hazard map (MZP, 2020 update): water depth of river floods, as a WMS overlay | CC BY 4.0, „MZP © Wody Polskie / ISOK (CC BY 4.0)” on the map |
| OpenStreetMap, OpenMapTiles, OpenFreeMap | the base maps OpenFreeMap szary and OSM GUGiK szary | ODbL: the credit of Nogat's catalogue in the map's corner, „OpenFreeMap © OpenMapTiles, dane © autorzy OpenStreetMap” or „© autorzy OpenStreetMap, GUGiK”, linked to the copyright pages |

The lines of GUGiK, ISRIC and of an own series come from `backend/core/attribution.py` (Nogat DEV §20,
ADR-083, ADR-085, ADR-095) in `attribution` and `terms_notice`; the strip under the map shows
their short forms. CORINE Land Cover (Copernicus) is not used: the land cover is
BDOT10k's (ADR-074). Esri's orthophoto is no longer offered (ADR-085). The data are
downloaded by Kartograf, whose documentation has the details. Downloaded
and derived data are written to `data/` and `cache/` (outside Git) and to the database;
pass on the lines of `attribution` and `terms_notice` that Hydrograf gives with its
results when you publish them.

## Documentation

- [Changelog](https://github.com/Daldek/Hydrograf/blob/main/docs/CHANGELOG.md)
- [Usage: configuration, admin key, second instance, service logs](https://github.com/Daldek/Hydrograf/blob/main/docs/USAGE.md)
- [Scope](https://github.com/Daldek/Hydrograf/blob/main/docs/SCOPE.md) and
  [product requirements](https://github.com/Daldek/Hydrograf/blob/main/docs/PRD.md)
- [Architecture](https://github.com/Daldek/Hydrograf/blob/main/docs/ARCHITECTURE.md) and
  [data model](https://github.com/Daldek/Hydrograf/blob/main/docs/DATA_MODEL.md)
- [Decisions (ADR index)](https://github.com/Daldek/Hydrograf/blob/main/docs/DECISIONS.md)
- Integrations:
  [Kartograf](https://github.com/Daldek/Hydrograf/blob/main/docs/integrations/KARTOGRAF.md),
  [Hydrolog](https://github.com/Daldek/Hydrograf/blob/main/docs/integrations/HYDROLOG.md),
  [Obserwator (the integration removed in 0.9.0)](https://github.com/Daldek/Hydrograf/blob/main/docs/integrations/OBSERWATOR.md)
- [Current state and next steps](https://github.com/Daldek/Hydrograf/blob/main/docs/PROGRESS.md)
  and [backlog](https://github.com/Daldek/Hydrograf/blob/main/docs/BACKLOG.md)
- For users: the scrolling guide at `/guide/` of a running instance
  (`frontend/guide/`) and the separate
  [slide presentation](https://github.com/Daldek/Hydrograf/blob/main/docs/Hydrograf-prezentacja.html)
  (also as PDF; the PDF is not regenerated for guide edits).

## Development

`cd backend && uv sync --locked`, then `scripts/gate.sh` runs the checks (ruff, mypy, tests
with coverage, commit messages, the `?v=` versions of the front-end assets).
[CLAUDE.md](https://github.com/Daldek/Hydrograf/blob/main/CLAUDE.md) has the rules for
people and agents, and
[CONTRIBUTING.md](https://github.com/Daldek/Hydrograf/blob/main/CONTRIBUTING.md) the workflow
of a pull request.

## Status, licence, author

Alpha. Releases are the tags `vX.Y.Z` of `main`; 0.6.0, with Hydrolog 0.9.0 and Obserwator
3.1.0, is in the release set of Nogat 0.2.0 (standard 1.1). Licence: MIT
([LICENSE](https://github.com/Daldek/Hydrograf/blob/main/LICENSE)). Author:
[Piotr de Bever](https://www.linkedin.com/in/piotr-de-bever/).
