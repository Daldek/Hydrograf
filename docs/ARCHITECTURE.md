# ARCHITECTURE.md - System Architecture
## Hydrological Analysis System

**Version:** 2.47
**Date:** 2026-12-24
**Status:** Approved

---

## 1. Architecture Overview

### 1.1 High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                         USER LAYER                               │
│                      (Web Browser)                               │
│     Chrome, Firefox, Edge, Safari (latest - 2 versions)          │
└────────────────────────────┬────────────────────────────────────┘
                             │ HTTPS
                             │
┌────────────────────────────▼────────────────────────────────────┐
│                     PRESENTATION LAYER                           │
│                        (Nginx)                                   │
│  - Reverse Proxy                                                │
│  - Static Files Serving                                         │
│  - SSL Termination                                              │
│  - Pages, /api/v1/, /api/tiles/ to FastAPI (X-Accel-Redirect)   │
└───────────┬─────────────────────────────┬───────────────────────┘
            │                             │
            │ /api/v1/*, /api/tiles/*     │ /
            │                             │
┌───────────▼──────────────┐    ┌────────▼──────────────────────┐
│   APPLICATION LAYER      │    │     FRONTEND LAYER            │
│      (FastAPI)           │    │  (Static HTML/CSS/JS)         │
│                          │    │                               │
│  - REST API Endpoints    │    │  - MapLibre GL JS (Map)      │
│  - Request Validation    │    │  - Nogat kit charts (SVG)    │
│  - Business Logic        │    │  - Nogat tokens (UI)         │
│  - Error Handling        │    │  - Vanilla JavaScript        │
│  - Request Limit, Stats  │    │                              │
└───────────┬──────────────┘    └───────────────────────────────┘
            │
            │ SQL Queries
            │
┌───────────▼──────────────────────────────────────────────────┐
│                    CORE LOGIC LAYER                           │
│                     (Python Modules)                          │
│                                                               │
│  ┌──────────────┐  ┌──────────────┐  ┌─────────────────┐   │
│  │  Watershed   │  │  Parameters  │  │   Hydrograph    │   │
│  │  Delineation │  │  Calculator  │  │   Generator     │   │
│  └──────────────┘  └──────────────┘  └─────────────────┘   │
│                                                               │
│  ┌──────────────┐  ┌──────────────┐  ┌─────────────────┐   │
│  │  Catchment   │  │Precipitation │  │   Land Cover    │   │
│  │    Graph     │  │   Queries    │  │   Analyzer      │   │
│  └──────────────┘  └──────────────┘  └─────────────────┘   │
└───────────┬───────────────────────────────────────────────────┘
            │
            │ SQL (PostGIS queries)
            │
┌───────────▼─────────────────────────────────────────────────────┐
│                      DATA LAYER                                 │
│                  (PostgreSQL + PostGIS)                         │
│                                                                 │
│  ┌────────────────┐  ┌───────────────────┐  ┌────────────────┐  │
│  │  soil_hsg      │  │stream_catchments  │  │  land_cover    │  │
│  │ (HSG polygons) │  │ (Polygons)        │  │  (Polygons)    │  │
│  └────────────────┘  └───────────────────┘  └────────────────┘  │
│  ┌────────────────┐  ┌───────────────────┐  ┌────────────────┐  │
│  │ stream_network │  │precipitation_data │  │  depressions   │  │
│  │ (Lines)        │  │ (PMAXTP grid)     │  │ (Blue spots)   │  │
│  └────────────────┘  └───────────────────┘  └────────────────┘  │
│  ┌────────────────┐  ┌───────────────────┐                      │
│  │ sewer_nodes    │  │  sewer_network    │                      │
│  │ (Points)       │  │  (Lines)          │                      │
│  └────────────────┘  └───────────────────┘                      │
└─────────────────────────────────────────────────────────────────┘
```

---

### 1.2 Key Architectural Decisions (ADR)

The index of all architectural decisions: [docs/DECISIONS.md](DECISIONS.md)

Summary of the key ADRs:

| ADR | Decision | Rationale |
|-----|---------|--------------|
| [ADR-001](DECISIONS.md#adr-001-graf-w-bazie-zamiast-rastrow-runtime) | Graph in the database instead of runtime rasters | Runtime speed (< 10 s) at the cost of one-off preprocessing |
| [ADR-002](DECISIONS.md#adr-002-monolityczna-aplikacja-fastapi) | Monolithic FastAPI application | Simple deployment for the MVP (10 users) |
| [ADR-003](DECISIONS.md#adr-003-leafletjs-zamiast-google-maps) | ~~Leaflet.js instead of Google Maps~~ | ~~SUPERSEDED by [ADR-092](decisions/0092-the-map-on-maplibre-gl-js.md)~~ |
| [ADR-004](DECISIONS.md#adr-004-hietogram-beta-zamiast-blokowego) | Beta hyetograph instead of block | Realistic rainfall distribution (α=2, β=5) |
| [ADR-005](DECISIONS.md#adr-005-docker-compose-dla-deployment) | Docker Compose for deployment | Environment parity, isolated dependencies |
| [ADR-006](DECISIONS.md#adr-006-copy-zamiast-insert-dla-importu-dem) | COPY instead of INSERT | DEM import 27x faster (3.8 min vs 102 min) |
| [ADR-007](DECISIONS.md#adr-007-reverse-trace-zamiast-iteracji-po-head-cells) | Reverse trace | find_main_stream 330x faster (0.74 s vs 246 s) |
| [ADR-012](DECISIONS.md#adr-012-migracja-z-pysheds-na-pyflwdir-deltares) | pyflwdir instead of pysheds | Deltares: stable, efficient, 3 dependencies |
| [ADR-017](DECISIONS.md#adr-017-podzial-process_dempy-na-moduly-core-i-optymalizacja-pipeline) | Split process_dem into core/ modules | Thin orchestrator + testable modules |
| [ADR-021](DECISIONS.md#adr-021-graf-zlewni-czastkowych-zamiast-rastrowych-operacji-runtime) | CatchmentGraph instead of raster operations | BFS over the graph of sub-catchments instead of a CTE over 20M+ records |
| [ADR-022](DECISIONS.md#adr-022-eliminacja-flowgraph-z-runtime-api) | Remove FlowGraph from the runtime | RAM from ~1 GB to ~40 MB, startup from ~90 s to ~3 s |
| [ADR-024](DECISIONS.md#adr-024-precyzyjna-selekcja-cieku--segmentacja-konfluencyjna--fine-threshold-bfs) | ~~Confluence segmentation~~ | ~~SUPERSEDED by [ADR-026](DECISIONS.md#adr-026-selekcja-oparta-o-poligon-zlewni-2026-02-16)~~ |
| [ADR-025](DECISIONS.md#adr-025-warunkowy-prog-selekcji-cieku--fine-bfs-tylko-dla-display_threshold100) | ~~Conditional BFS threshold~~ | ~~SUPERSEDED by [ADR-026](DECISIONS.md#adr-026-selekcja-oparta-o-poligon-zlewni-2026-02-16)~~ |
| [ADR-026](DECISIONS.md#adr-026-selekcja-oparta-o-poligon-zlewni-2026-02-16) | Lookup by segment_idx | O(1) lookup by `(threshold_m2, segment_idx)` instead of the auto-increment `id` |
| [ADR-029](DECISIONS.md#adr-029-wyznaczanie-glownego-cieku-w-catchmentgraph-trace_main_channel) | trace_main_channel() | Selection of the main channel by Strahler order (for channel_slope) |
| [ADR-032](DECISIONS.md#adr-032-wygladzanie-granic-zlewni-chaikin-smoothing) | Boundary smoothing | `ST_SimplifyPreserveTopology(5.0)` + `ST_ChaikinSmoothing(3)` |
| [ADR-033](DECISIONS.md#adr-033-podniesienie-budynkow-w-nmt-building-raising) | Building raising | `raise_buildings_in_dem()` +5 m under the BUBD footprints |
| [ADR-034](DECISIONS.md#adr-034-panel-administracyjno-diagnostyczny) | Admin panel | amended by [ADR-086](decisions/0086-admin-panel-on-the-nogat-kit.md): `/admin/` on Nogat's kit, `/api/v1/admin/*` ([ADR-091](decisions/0091-api-v1-command-catalog-envelopes-and-jobs.md)) with the key of ADMIN_API_KEY, bootstrap SSE |
| [ADR-035](DECISIONS.md#adr-035-uzupelnienie-konteneryzacji-multi-stage-entrypoint-prod-override) | Multi-stage containerization | Multi-stage Dockerfile, entrypoint with wait-for-db, dev/prod override |
| [ADR-036](DECISIONS.md#adr-036-hardening-kontenerow-docker) | Docker container hardening | Security headers, resource limits, non-root user |
| [ADR-037](DECISIONS.md#adr-037-separacja-cachedata--kartograf-v050) | Separation of cache and data + Kartograf v0.5.0 | Separate directories for the cache and for generated data; the cache of the downloads is the Kartograf store `cache/kartograf/` since [ADR-061](decisions/0061-kartograf-data-output.md) |
| [ADR-038](DECISIONS.md#adr-038-hsg-poland-wide-cache--cleanup-extension) | HSG Poland-wide cache | A Poland-wide HSG cache: no need to download it per area; the raster is a version of the Kartograf store (`hsg/`) since [ADR-061](decisions/0061-kartograf-data-output.md) |
| [ADR-040](DECISIONS.md#adr-040-vector-boundary-file-support) | Vector boundary file support | GPKG/GeoJSON/SHP as area boundaries (instead of a bbox only) |
| [ADR-041](DECISIONS.md#adr-041-monotoniczne-wygładzanie-cieków) | Monotonic stream smoothing | Keep the elevation monotonic after the stream lines are smoothed; the direction of the lines amended by [ADR-072](decisions/0072-stream-smoothing-follows-the-digitized-direction.md) and [ADR-077](decisions/0077-burned-lines-flow-the-way-of-their-watercourse.md) (§2.5) |
| [ADR-042](DECISIONS.md#adr-042-optymalizacja-wydajnosci-select-stream-dla-duzych-zlewni) | delineate-watershed performance optimisation | Cascaded merge threshold, batched ST_Union, graph cache |
| [ADR-044](DECISIONS.md#adr-044-bdot10k-stream-matching-w-preprocessingu) | BDOT10k stream matching | Match the DEM streams to the BDOT10k reference streams (is_real_stream) |
| [ADR-045](DECISIONS.md#adr-045-wfs-prg-zamiast-grid-sampling-wms-dla-teryt-discovery) | WFS PRG instead of WMS grid sampling | TERYT discovery from the WFS PRG: faster and more accurate than the WMS grid; replaced by Kartograf, which finds the counties of an area itself ([ADR-061](decisions/0061-kartograf-data-output.md)) |
| [ADR-046](DECISIONS.md#adr-046-upstream_area_km2-jako-kryterium-wyboru-galezi-w-trace_main_channel) | upstream_area_km2 in trace_main_channel | Branch selection by upstream_area_km2 instead of Strahler order |
| [ADR-047](DECISIONS.md#adr-047-wygładzanie-chaikin-cieków-w-preprocessingu) | Chaikin smoothing of streams in preprocessing | Smooth the stream geometry during preprocessing |
| [ADR-048](DECISIONS.md#adr-048-droga-spływu-z-działu-wód-jako-osobna-geometria) | Flow path from the watershed divide | Longest flow path + divide flow path as morphometric parameters |
| [ADR-049](DECISIONS.md#adr-049-dem-auto-discovery-z-lancuchem-fallback) | DEM auto-discovery with a fallback chain | Find the DEM file automatically (VRT → mosaic → single TIFF) |
| [ADR-050](DECISIONS.md#adr-050-unified-delineate-watershed-endpoint) | Unified delineate-watershed endpoint | One endpoint, the command `watershed delineate` since [ADR-091](decisions/0091-api-v1-command-catalog-envelopes-and-jobs.md), with the modes precomputed (BFS) and precise (pyflwdir on the fly) |
| [ADR-051](DECISIONS.md#adr-051-integracja-kanalizacji-deszczowej-2026-03-27) | Storm-sewer network integration | Inlet burning + FA routing through the sewer network in preprocessing |
| [ADR-060](decisions/0060-pin-producer-heads-by-commit.md) | Pin the Hydrolog and IMGWTools heads by commit | The producers are pinned by the commit of their head until their tags exist (REL-5.3); Kartograf joins them by [ADR-061](decisions/0061-kartograf-data-output.md) |
| [ADR-061](decisions/0061-kartograf-data-output.md) | Kartograf data output | The store `cache/kartograf/` for the NMT, BDOT10k and the HSG raster of Poland; plain files for the HSG raster of one analysis |
| [ADR-065](decisions/0065-nogat-visual-identity-and-archiwista-shell.md) | Nogat visual identity and the Archiwista shell | A consistent GUI across the ecosystem (ECO-055) instead of glassmorphism panels; no Bootstrap since [ADR-086](decisions/0086-admin-panel-on-the-nogat-kit.md); the base maps from Nogat's kit since [ADR-089](decisions/0089-shared-base-maps-from-the-nogat-kit.md); the map on MapLibre since [ADR-092](decisions/0092-the-map-on-maplibre-gl-js.md) |
| [ADR-082](decisions/0082-nogat-kit-menu-and-handoff.md) | Nogat's app menu and hand-off | The ecosystem's GUIs from `HYDROGRAF_GUI` (`GET /api/v1/gui`) in the kit's menu „Aplikacje”; the hand-off through the kit's module, which the IIFE scripts reach through `js/nogat.js` |
| [ADR-083](decisions/0083-provider-attribution-in-every-product.md) | The providers' lines in every product | PMAXTP's lines of Nogat DEV §20 from one module (`core/attribution.py`) in the responses, the hand-off and every export; the front end shows what a response carries (the lines of the results manifest withdrawn by [ADR-096](decisions/0096-external-analysis-results-withdrawn.md)) |
| [ADR-084](decisions/0084-public-service-terms-limit-and-statistics.md) | Hydrograf as a public service | Nogat's regulamin from `[nogat.operator]` of NOGAT_CONFIG; the request limit per client address and the daily totals in the API (one process), the pages through the API; logs without addresses, 14 days (the API's own files since [ADR-085](decisions/0085-gugik-and-soilgrids-lines-own-files-and-logs.md)); the form with the text and the view's context |
| [ADR-085](decisions/0085-gugik-and-soilgrids-lines-own-files-and-logs.md) | GUGiK's and ISRIC's lines, own files and the logs of ECO-066 | G and SG with the dates of `instance.json` on every product of their data, the GUGiK orthophoto, no remote scripts, the logs `nogat-log/1` of `<state_dir>/hydrograf/logs` |
| [ADR-086](decisions/0086-admin-panel-on-the-nogat-kit.md) | The admin panel on Nogat's kit | `/admin/` is the kit's `<nogat-admin>` with Hydrograf's sections, `GET /api/v1/admin/status` and `stats`, the key of `ADMIN_API_KEY` or `ADMIN_API_KEY_FILE` |
| [ADR-089](decisions/0089-shared-base-maps-from-the-nogat-kit.md) | The base maps from Nogat's kit | The kit's catalogue and `<nogat-basemaps>` fed by `GET /api/v1/basemaps` (settings `basemaps`, `basemap_mirrors`, `basemap_extra`), drawn by the kit's `maplibreBasemap` ([ADR-092](decisions/0092-the-map-on-maplibre-gl-js.md)); OpenFreeMap in the kit's grey style with vendored glyphs; the choice kept in the browser; a static nginx CSP checked against the catalogue |
| [ADR-091](decisions/0091-api-v1-command-catalog-envelopes-and-jobs.md) | The API at /api/v1: a command catalog, result envelopes and jobs | One API for every tool behind Latarnik (Nogat AGI-4.1, AGI-4.2, AGI-6.1 to AGI-6.10): 14 commands of `api/catalog.py` at `/api/v1/<group>/<verb>`, `GET /api/v1/commands/list` and `schema`, the envelope `hydrograf-result/1`, `/api/v1/openapi.json`, `GET /api/v1/server`, the hydrograph and the network as jobs `nogat-job/1`, `precipitation depth`, the client's address from `X-Forwarded-For`; `/api` removed but the tiles at `/api/tiles/` |
| [ADR-092](decisions/0092-the-map-on-maplibre-gl-js.md) | The map on MapLibre GL JS 6.14.0 | One map library and version with Obserwator and Archiwista instead of Leaflet, VectorGrid and a bridge: `js/map.js` the one owner, slots for the order of the layers, vector tiles one level lower at a scale (the pre-generated tiles from level 7), WebGL 2 required, `worker-src 'self'` |
| [ADR-093](decisions/0093-english-identifiers.md) | English identifiers | The guide at `/guide/` and the terms at `/terms.html`, their old paths `308` and the guide's old anchors permanent aliases (`js/guide.js`); Archiwista's area under `areas/` or `obszary/` within `archiwista-project/1`; the request fields `hyetograph_*`, `hietogram_*` deprecated with the notice `deprecated` until 0.9.0; Hydrolog 0.11.1's names and the hand-off's `hyetograph_type` |
| [ADR-094](decisions/0094-social-preview-of-the-start-page.md) | The start page's social preview | The Open Graph tags of Nogat DEV-15.18 on `/` and `/index.html`: the fixed ones in `index.html`, `og:url` and `og:image` filled by the API from the entry `hydrograf` of `[nogat] gui`, none without it; the image `nogat/og-image.png`, Nogat's, listed in `frontend/nogat/nogat.json`; the API reads the page from `./frontend`, mounted at `/frontend` |
| [ADR-095](decisions/0095-a-project-store-without-root-is-this-hosts-store.md) | A project's Kartograf store without `root` is this host's store | Nogat DEV-18.7 and Archiwista's ADR-066: a store of `archiwista-project/1` may name no `root`, and the bootstrap from a set then reads `HYDROGRAF_KARTOGRAF_ROOT`, else the root Kartograf resolves (`kartograf.store_root()`: `KARTOGRAF_ROOT`, `[kartograf] root` of `nogat.toml`, `<data_dir>/kartograf`); the checks of [ADR-067](decisions/0067-archiwista-sets-as-the-only-kartograf-input.md) unchanged, a missing store `store_unavailable` (exit 8) with the setting that named it |
| [ADR-096](decisions/0096-external-analysis-results-withdrawn.md) | The results of external analyses withdrawn | The results manifest, its rows in „Warstwy” and the water of `terrain profile` and `point identify` removed until they return with their own plan; [ADR-083](decisions/0083-provider-attribution-in-every-product.md) superseded in part (decision 4) |
| [ADR-097](decisions/0097-one-rule-of-soil-group-and-curve-number.md) | One rule of soil group and curve number | The CN of every BDOT10k class from Hydrolog's table; a gap of the soil data takes the nearest group and its share is reported (`soil_hsg.assumed`, `hsg_assumed_pct`); without soil data no CN and no default 75, a group from `soil.default_hsg`; the CN from Kartograf's data by the same rule |

---

## 2. Backend Architecture

### 2.1 FastAPI Application Structure

```
backend/
├── api/
│   ├── __init__.py                # API_BASE = "/api/v1", the base of the API (ADR-091)
│   ├── catalog.py                 # The command catalog hydrograf-commands/1 (ADR-091): 14 commands, each with its function, options model, domain document, method and route /api/v1/<group>/<verb>, English and Polish texts, rules, examples and registry codes; commands list and commands schema
│   ├── envelope.py                # The result envelope hydrograf-result/1 of every command: Outcome (document, notices, Cache-Control), envelope(), the OpenAPI models of each answer (ADR-091)
│   ├── errors.py                  # Problem responses application/problem+json (RFC 9457) of every error, with `command` on a command's route and in a job's result; the OpenAPI document at /api/v1/openapi.json, its paths relative to the base and `servers` ../v1, a command's operationId from the catalog (hydrograf_<group>_<verb>), another's the route function's name (ADR-059, ADR-091)
│   ├── jobs.py                    # The jobs of the long commands, nogat-job/1 (ADR-091): JobStore in the process's memory, 4 running at once in daemon threads, an ended job kept one hour, the active ones listed in <state_dir>/hydrograf/jobs.json and marked interrupted at the next start
│   ├── main.py                    # FastAPI app instance, the routers under /api/v1 (the tiles under /api, the pages and /health at the root), lifespan (the logs' start and stop; a wrong setting of the base maps stops the start with hydrograf-error/1 on stderr; the jobs a previous process left marked interrupted), middleware (the access log outermost); no Swagger UI or ReDoc (docs_url and redoc_url None)
│   ├── nogat/                     # Nogat's kit 1.6.0 API page, copied byte for byte (DEV-15.6): nogat-api-docs.html, .js and .css, answered by endpoints/api_docs.py (Nogat AGI-6.12)
│   ├── traffic.py                 # Middleware of the public service (ADR-084): the client address (the right-most X-Forwarded-For address that is no loopback or private hop, ADR-091), the request limit, at most 2 active jobs per client (JobSlots), the 429 page or problem, the daily totals
│   ├── dependencies/
│   │   ├── __init__.py
│   │   └── admin_auth.py          # Admin API key verification (X-Admin-Key header)
│   └── endpoints/
│       ├── __init__.py
│       ├── admin.py               # /api/v1/admin/*: status, stats (Nogat DEV-15.13), resources, cleanup, bootstrap, sewer (ADR-086)
│       ├── api_docs.py            # The API page at /api/v1/docs/ (Nogat AGI-6.12): the kit's three files from api/nogat/, no-cache with an ETag, CSP 'self'; /api/v1/docs answers 308 to docs/
│       ├── basemaps.py            # GET /api/v1/basemaps: the base maps the map offers, the kit's catalogue as the deployment's settings allow it (Nogat DEV-15.15, ADR-089)
│       ├── commands.py            # One route per command of the catalog at /api/v1/<group>/<verb>: GET options from the query, POST from the JSON body, the envelope of the run; a long command's route answers 409 run_as_job (ADR-091)
│       ├── depressions.py         # The command depressions list
│       ├── feedback.py            # POST /api/v1/feedback (the text and the view's context), the admin list GET/PATCH/DELETE /api/v1/admin/feedback
│       ├── gui.py                 # GET /api/v1/gui: the ecosystem's GUIs of the deployment (HYDROGRAF_GUI, else [nogat] gui of NOGAT_CONFIG) for the app menu (ADR-082, ADR-084)
│       ├── health.py              # GET /health
│       ├── hydrograph.py          # The commands hydrograph generate (long: a job) and hydrograph scenarios
│       ├── identify.py            # The command point identify (core/point_info.py)
│       ├── jobs.py                # /api/v1/jobs: POST starts a job of a long command; GET jobs/<id>, GET jobs/<id>/result, POST jobs/<id>/cancel (ADR-091)
│       ├── layers.py              # The commands layers availability and layers thresholds (ADR-091)
│       ├── network.py             # The commands network delineate (ADR-080; long: a job): the network at control points and its hand-off, one network at a time per process; network preview (ADR-081): the same network composed on the catchment graph
│       ├── precipitation.py       # The command precipitation depth: a catchment's PMAXTP design depth, the Thiessen mean that hydrograph generate takes (ADR-069, ADR-091)
│       ├── profile.py             # The command terrain profile
│       ├── server.py              # GET /api/v1/server: nogat-server/1, the version, the API's base, capabilities, GUI, regulamin and providers' lines (ADR-091)
│       ├── site.py                # The pages answered with X-Accel-Redirect, the start page /index.html with its Open Graph tags filled (ADR-094), /terms.html (its former /regulamin.html answers 308), GET /api/v1/terms, POST /api/v1/downloads (ADR-084)
│       ├── tiles.py               # The map's MVT tiles, GET /api/tiles/streams|catchments|landcover|sewer/{z}/{x}/{y}.pbf, outside the API (ADR-091)
│       └── watershed.py           # The commands watershed delineate (precomputed + precise modes) and watershed preview
│
├── core/
│   ├── __init__.py
│   ├── _errors.py                 # The error registry of the Nogat standard 1.5, generated from schemas/nogat/error_registry.json by scripts/generate_errors.py (ERR-3)
│   ├── active_run.py              # The pointer <output_dir>/active_run.json to the published run by PGW units, whose VRT mosaics the raster resolvers of core/config.py return (ADR-071)
│   ├── attribution.py             # The lines the providers' terms require (Nogat DEV §20, ADR-083, ADR-085): PMAXTP's PS, PP, M and the terms line RK, GUGiK's G with the dates of core/data_sources.py, ISRIC's SG; ProviderLines, merge, is_terms, data_lines
│   ├── basemaps.py                # The base maps of the deployment (Nogat DEV-15.15, DEV-18.1; ADR-089): the kit's catalogue frontend/nogat/nogat-basemaps.json and the settings basemaps, basemap_mirrors, basemap_extra (deployment_basemaps, current_basemaps once per process), the regulamin's blocks they name (basemap_blocks); InvalidSettingError stops the API at start
│   ├── catchment_graph.py         # In-memory sub-catchment graph (~87-285k nodes, scipy CSR + BFS), reloaded when the network in the database changes
│   ├── cell_parameters.py         # Parameters measured from the cells of a watershed on the saved rasters (area, elevations, flow paths, overland segment, main channel): the export of catchment parameters, process_dem's overland segments
│   ├── cn_calculator.py           # The land cover and CN of a watershed from Kartograf's data in memory (ADR-097)
│   ├── cn_tables.py               # The BDOT10k class of each land cover source, its CN from Hydrolog's table (ADR-097)
│   ├── config.py                  # YAML config loading (load_config(), get_settings(), resolve_dem_path() — DEM auto-discovery ADR-049), gui_table() of HYDROGRAF_GUI or of nogat.toml (ADR-082, ADR-084), the request limit, the data_dir of the statistics, state_dir() of the logs (Nogat DEV-18.1, DEV-18.2), the base maps' environment variables and KIT_DIR, the kit's directory
│   ├── constants.py               # Project-wide constants (CRS, unit conversions, limits)
│   ├── data_sources.py            # The products of the instance's data and when they were made and downloaded: `sources` of frontend/data/instance.json (ADR-085)
│   ├── database.py                # Database connection pool
│   ├── db_bulk.py                 # Bulk INSERT via COPY, timeout mgmt
│   ├── divide_flow_path.py        # The longest flow paths of a watershed from its farthest cell and from its boundary, on the saved rasters (ADR-048, ADR-070); the equal-area slope of the longest one's profile on the filled DEM, Lutz's Jg (ADR-088)
│   ├── errors.py                  # HydrografError and its subclasses, one code of the registry each (ERR-1, ERR-4)
│   ├── formula_versions.py        # The formula_version of each of Hydrolog's formulas a hydrograph or a delineated watershed depends on, read from Hydrolog's specs (Nogat CMP-2.8)
│   ├── handoff.py                 # The hand-off nogat-handoff/1 to Hydrolog's GUI: build_handoff (a watershed, ADR-068), build_network_handoff (a network, ADR-080)
│   ├── hydrolog_notices.py        # Hydrolog's warnings of a hydrograph as the Polish notices of its response: one warnings.showwarning hook (api/main.py, after the log starts), a collector per request in a context variable (E5b-06)
│   ├── hydrolog_refusals.py       # Hydrolog's refusals of a hydrograph's inputs as problem documents by the standard's details.reason and details.constraint, in Polish (Nogat CMP-3.1, CMP-3.2)
│   ├── hydrology.py               # Hydrology: fill, fdir, acc, burning, building raising (ADR-033)
│   ├── land_cover.py              # Land cover analysis, determine_cn()
│   ├── messages.py                # The message catalogue of the errors, English and Polish (ERR-6)
│   ├── morphometry.py             # Shape indices (calculate_shape_indices)
│   ├── morphometry_raster.py      # Slope, aspect, TWI, Strahler (raster)
│   ├── network_delineation.py     # Network at control points on the rasters (ADR-080): snapping, the window of the closing section's catchment, the element raster and its splits, the area check, the measures of the elements, their coverage, the reaches
│   ├── network_preview.py         # The network composed on the catchment graph (ADR-081): the full run's snapping and tree, areas exact to the cell, reach lengths, outlines from a cover of the sub-catchment polygons
│   ├── network_tree.py            # Network at control points on the catchment graph (ADR-080): the points drawn to the nodes of the network, parents, trunks, junctions, elements of the units, ids J/P/Z/R from the closing section upward in the order of the hand-off
│   ├── nogat_logging.py           # Copy of Nogat's reference module (never edited here, schemas/nogat/README.md): ServerLog (the files nogat-log/1 of <state_dir>/hydrograf/logs, deleted after 14 days; lifecycle and reduced errors on stderr) and the middleware AccessLog (Nogat DEV-12.4 to DEV-12.9)
│   ├── point_info.py              # What Hydrograf knows at one point (the command point identify, GET /api/v1/point/identify)
│   ├── precipitation.py           # Precipitation queries
│   ├── raster_io.py               # Raster I/O (ASC, VRT, GeoTIFF); cells_window + read_window: a window around a query (the API)
│   ├── raster_service.py          # Precise-mode delineation (pyflwdir) in a window of the flow directions and the DEM
│   ├── request_limit.py           # Fixed windows of requests per client address, in memory; ended windows forgotten (ADR-084)
│   ├── soil_hsg.py                # HSG soil group data (SoilGrids)
│   ├── stream_extraction.py       # Stream vectorization, subcatchments
│   ├── sewer_service.py            # Storm-sewer integration (SewerGraph, burn inlets, FA routing, ADR-051/052)
│   ├── sewer_topology.py           # Sewer topology parser and validator (ParsedTopology, parse_sewer_topology, validate_against_fdir, ADR-052)
│   ├── terms.py                   # The regulamin: the kit's nogat-terms.html filled once per process from [nogat.operator] of NOGAT_CONFIG and the gui entry hydrograf, with DATA_BLOCKS and the blocks of the allowed base maps (kept_blocks; ADR-084, ADR-089)
│   ├── unit_flow_paths.py         # Flow-path operations on the disk-backed D8 cells of the PGW units (ADR-071)
│   ├── unit_hydrology.py          # The fill and D8 of the whole grid once, taken by owner and routed on disk (ADR-071)
│   ├── unit_ownership.py          # The PGW owners (or the catchments grouped into them) rasterized on the DEM grid (ADR-071)
│   ├── unit_rasters.py            # Per-owner GeoTIFF tiles and a whole-area VRT for every unit raster (ADR-071)
│   ├── unit_run_store.py          # The runs and units of the unit bootstrap (processing_runs, processing_units, migration 005): a checkpoint per unit, publish all or nothing
│   ├── usage.py                   # The daily totals (visitors by a salted HMAC, page views, analyses, downloads) and <data_dir>/hydrograf/stats.jsonl (DEV-15.11, ADR-084)
│   ├── version.py                 # get_version(): the version of backend/pyproject.toml (REL-1.1)
│   ├── watershed_service.py       # Shared delineation logic (CatchmentGraph-based, ADR-022, Chaikin smoothing ADR-032)
│   ├── zonal_stats.py             # Zonal statistics: zonal_summary (numba passes, process_dem); bincount, min, max, histogram (generate_depressions)
│   └── boundary.py               # Vector boundary file handling (GPKG/GeoJSON/SHP), validation, bbox conversion (ADR-040)
│
├── models/
│   ├── __init__.py
│   └── schemas.py                 # Pydantic models
│
├── scripts/
│   ├── __init__.py
│   ├── bootstrap.py               # Orchestrator: runs the full preprocessing pipeline
│   ├── process_dem.py             # NMT processing of the whole raster into the stream and catchment tables; --units runs process_dem_units.py
│   ├── process_dem_units.py       # The DEM bootstrap by PGW units on the grid of the input DEM (ADR-071)
│   ├── prepare_area.py            # Downloads and processes the NMT of one area (point + buffer); its Kartograf store is <output>/kartograf
│   ├── download_dem.py            # Downloads the NMT (DEM) from GUGiK into the Kartograf store (ADR-061): download_sheets() -> NmtDownloadReport / NmtDownloadError
│   │                              #   store: <cache_dir>/kartograf/nmt/pl_<system>_<res>_evrf2007/ (a hard-linked standard path, versions/)
│   │                              #   MetadataCache: <cache_dir>/kartograf_meta.db (local disk, never a network share); mosaic from the step 2 list
│   │                              #   details: docs/integrations/KARTOGRAF.md §3 and §7
│   ├── download_landcover.py      # Downloads land cover (BDOT10k per county, CORINE) into the store; merge_hydro_gpkgs()
│   ├── import_landcover.py        # Imports land cover into PostGIS
│   ├── preprocess_precipitation.py # Imports precipitation from IMGW
│   ├── generate_tiles.py          # Pre-generates the MVT tiles of the streams and catchments per threshold (tippecanoe, PMTiles) under frontend/tiles
│   ├── generate_dem_overlay.py    # DEM overlay (PNG)
│   ├── generate_dem_tiles.py      # XYZ tile pyramid of the DEM (hillshade)
│   ├── generate_streams_overlay.py # Streams overlay (PNG)
│   ├── generate_depressions.py    # Generates depressions (blue spots)
│   ├── analyze_watershed.py       # Watershed analysis (CLI)
│   ├── check_stream_directions.py # Diagnostic of the flow direction of the burned BDOT10k lines by the rules of ADR-077 (GeoPackage); does not change the pipeline
│   ├── diagnose_catchment_exits.py # Where the NMT D8 flow leaves given polygons: exits with destination, area, share (GeoPackage)
│   ├── export_catchment_parameters.py # The panel's basic parameters, shape indices and land cover for given polygons (GeoPackage)
│   ├── download_sewer.py          # Loads the sewer network from a file (SHP/GPKG/GeoJSON; the source types wfs, database and url are refused), CRS validation, EPSG:2180. Returns the tuple (points_gdf, lines_gdf), either None when absent
│   ├── write_instance_info.py     # frontend/data/instance.json (hydrograf-instance/1): the area of the instance for the welcome screen and the guide, `sources` of its data (ADR-085)
│   ├── backfill_flow_path_heads.py # Fills the flow path heads, overland segments and stream heads of migration 004 from the saved rasters
│   ├── backfill_outlet_flow_dist.py # Fills stream_catchments.outlet_flow_dist_m (migration 003)
│   ├── generate_errors.py         # Generates core/_errors.py from the vendored error registry (ERR-3)
│   ├── README.md                  # The scripts and their options
│   └── clean.py                  # Cleans generated data (rasters, tiles, DB, cache)
│
├── migrations/
│   └── versions/                  # 001–008: 001 the squashed initial schema, 006 drops land_cover.cn_value (ADR-075), 007 adds feedback.context (ADR-084), 008 soil_hsg.assumed (ADR-097)
│
├── utils/
│   ├── __init__.py
│   ├── archiwista_project.py      # The project file of Archiwista (archiwista-project/1), read strictly for a bootstrap from a set (ADR-067); the area under areas/ or obszary/ (ADR-093); a store without root is this host's (ADR-095)
│   ├── dem_color.py               # DEM color palette, hillshade blending
│   ├── geometry.py                # Geometric operations, CRS transforms
│   ├── kartograf_store.py         # Where Kartograf writes (store, metadata cache), this host's store of a project without root (host_store_root(), ADR-095), describe_error(), download_bdot10k() (ADR-061), the HSG rules of soil.hsg_depth_rule (ADR-079)
│   ├── kartograf_set.py           # The Kartograf inputs of the bootstrap taken from a set of an Archiwista project (ADR-067)
│   ├── soil_groups.py             # The soil groups of an area as polygons, a gap with the nearest group (ADR-097)
│   ├── raster_utils.py            # Raster tools: VRT mosaic, CRS normalisation, alignment to the cell size, resampling
│   ├── nmt_coverage.py            # NMT sheets that leave the area or a hole of their mosaic uncovered (ADR-076)
│   └── sheet_lookup.py            # NMT sheet lookup, thin wrapper over kartograf.find_sheets_for_bbox (ADR-057)
│
├── tests/
│   ├── unit/                      # 100+ unit test files (offline)
│   ├── integration/               # 20+ integration test files (TestClient; marker db: PostGIS)
│   ├── contract/                  # Contracts: error registry, messages, the command catalog, its envelopes and the server and job documents, OpenAPI, problems, README, .env.example, kit, vendor, the nginx CSP against the kit's catalogue of base maps
│   ├── performance/               # Performance tests (benchmarks)
│   ├── e2e/                       # Browser tests of the map and the panels in Chromium (marker e2e: PostGIS, Playwright)
│   ├── fixtures/                  # Test data
│   └── conftest.py
│
├── pyproject.toml           # dependencies (ranges), dev group, tool configuration
├── uv.lock                  # exact versions (uv sync --locked)
└── Dockerfile
```

---

### 2.2 API Endpoints

#### 2.2.0 The API at /api/v1 (ADR-091)

The REST API is `/api/v1` (`API_BASE` of `api/__init__.py`, Nogat AGI-6.1): the routes of the commands of the catalog `api/catalog.py` (§2.2.0a), the server document (§2.2.0b), the jobs of the long commands (§2.2.0c), the GUI's own routes (`/gui`, `/basemaps`, `/terms`, `/downloads`, `/feedback`; §2.2.1a to §2.2.1c) and the admin API `/api/v1/admin/*` (§2.2.8). Outside it stay `/health` (§2.2.1), the pages (§2.2.1b) and the map's MVT tiles at `/api/tiles/` (§2.2.7), the one path below `/api/` that is no part of the API. The routes of `/api/` before [ADR-091](decisions/0091-api-v1-command-catalog-envelopes-and-jobs.md) are gone, and nginx proxies none of them (§5.2).

Each command is one route `/api/v1/<group>/<verb>` (`api/endpoints/commands.py`): `GET` with its options in the query string (a list option as a repeated parameter) or `POST` with a JSON body, both checked by the command's Pydantic model (`models/schemas.py`). Every command reads only and needs no key.

| Command | Route | Result | § |
|---|---|---|---|
| `watershed delineate` | `GET /api/v1/watershed/delineate` | `hydrograf-watershed/1` | 2.2.2 |
| `watershed preview` | `GET /api/v1/watershed/preview` | `hydrograf-watershed-preview/1` | 2.2.2a |
| `network delineate` (long) | a job, `POST /api/v1/jobs` | `hydrograf-network/1` | 2.2.2b |
| `network preview` | `POST /api/v1/network/preview` | `hydrograf-network-preview/1` | 2.2.2c |
| `hydrograph generate` (long) | a job, `POST /api/v1/jobs` | `hydrograf-hydrograph/1` | 2.2.3 |
| `hydrograph scenarios` | `GET /api/v1/hydrograph/scenarios` | `hydrograf-scenarios/1` | 2.2.4 |
| `precipitation depth` | `POST /api/v1/precipitation/depth` | `hydrograf-design-depth/1` | 2.2.4a |
| `terrain profile` | `POST /api/v1/terrain/profile` | `hydrograf-terrain-profile/1` | 2.2.5 |
| `point identify` | `GET /api/v1/point/identify` | `hydrograf-point/1` | 2.2.5a |
| `depressions list` | `GET /api/v1/depressions/list` | `hydrograf-depressions/1` | 2.2.6 |
| `layers availability` | `GET /api/v1/layers/availability` | `hydrograf-layers/1` | 2.2.3a |
| `layers thresholds` | `GET /api/v1/layers/thresholds` | `hydrograf-thresholds/1` | 2.2.7 |
| `commands list` | `GET /api/v1/commands/list` | `hydrograf-command-list/1` | 2.2.0a |
| `commands schema` | `GET /api/v1/commands/schema` | `hydrograf-commands/1` | 2.2.0a |

A command answers the envelope `hydrograf-result/1` (`api/envelope.py`, Nogat AGI-4.2, `result-1`), synchronously or as the result of its job:

```
{"schema": "hydrograf-result/1", "tool": "hydrograf", "version": "0.11.0",
 "command": "watershed delineate", "check": false, "status": "ok",
 "result": {"schema": "hydrograf-watershed/1", "mode": "precomputed", "watershed": {...}, ...},
 "notices": [{"level": "warning", "code": "outlet_far_from_point", "message": "Ujście zlewni leży 1,9 km od wskazanego punktu, …"}]}
```

`result` is the command's domain document, the body its route answered before [ADR-091](decisions/0091-api-v1-command-catalog-envelopes-and-jobs.md) with its `schema` as the first member; the sections below show the members of `result`. `notices` are the `{level, code, message}` notices of the run: an outlet far from the point of a delineation (§2.2.2) and Hydrolog's warnings of a hydrograph (§2.2.3); `[]` without. The network keeps its own `notices` inside `result`, since they name its points and reaches (§2.2.2b). `status` is `ok`, or `cancelled` with `result` null for a cancelled job; `check` is always false. The routes outside the catalog (the server, the jobs, the GUI's routes, the admin API) answer their own documents, with no envelope. A delineation, a terrain profile and the depressions answer with `Cache-Control: public, max-age=3600`.

An error is `application/problem+json` (RFC 9457, [ADR-059](decisions/0059-rest-errors-as-problem-json.md)) with a code of the registry and `details.reason`; on a command's route and in a job's result it carries `command`, the catalog's name. The texts follow `Accept-Language` (English without it, Polish for `pl`). The OpenAPI document is `/api/v1/openapi.json` (`install_openapi` of `api/errors.py`, Nogat AGI-6.2): its paths relative to the base, `servers` `[{"url": "../v1"}]`, so that it reads right behind a prefix; each command's `operationId` `hydrograf_<group>_<verb>` and its error responses from the catalog's codes, `rate_limited` and `internal_error` included; any other operation named by its route function (e.g. `start_job`). `/health`, the pages and the tiles are not in it.

#### 2.2.0a The Command Catalog (`commands list`, `commands schema`)
```
GET /api/v1/commands/list

Response: 200 OK; the envelope of `commands list`, its result:
{
  "schema": "hydrograf-command-list/1", "tool": "hydrograf", "version": "0.11.0",
  "commands": [
    {"name": "watershed delineate", "operation_id": "hydrograf_watershed_delineate",
     "summary": "Delineate the watershed of a point in Poland and compute its parameters.",
     "read_only": true,
     "effects": {"read_only": true, "writes": "none", "idempotent": true, "network": false, "destructive": false},
     "check": null, "rest": {"method": "GET", "path": "/api/v1/watershed/delineate", "key": false}},
    {"name": "network delineate", ..., "rest": {"method": "POST", "path": "/api/v1/network/delineate", "key": false},
     "long": true},   // served as a job only
    ...
  ]
}

GET /api/v1/commands/schema                                  — every command
GET /api/v1/commands/schema?command=watershed%20delineate    — one command

Response: 200 OK; the envelope of `commands schema`, its result:
{
  "schema": "hydrograf-commands/1", "tool": "hydrograf", "version": "0.11.0",
  "commands": [
    {"name": "watershed delineate", "operation_id": "hydrograf_watershed_delineate",
     "function": "api.endpoints.watershed.delineate_watershed", "summary": "…", "description": "…",
     "options": [{"name": "latitude", "type": "number", "required": true,
                  "description": "Latitude in WGS84 (decimal degrees)", "unit": "°", "min": -90, "max": 90,
                  "examples": [52.23]}, ...],
     "result": {"schema": "hydrograf-watershed/1", "cardinality": "single"},
     "effects": {...}, "check": null, "rest": {...},
     "families": ["core"], "rules": ["Give latitude and longitude in WGS84 decimal degrees.", ...],
     "examples": [{"call": "GET /api/v1/watershed/delineate?latitude=51.01917&longitude=15.88497&threshold_m2=100000",
                   "result": {"status": "ok", "result": {...}, "notices": []}}],
     "errors": ["validation_error", "not_found", "unsupported", "calculation_error", "store_unavailable",
                "rate_limited", "internal_error"],
     "i18n": {"pl": {"summary": "…", "description": "…", "rules": [...]}}}
  ]
}

Errors: 400 validation_error (unknown_command): `command` names no command of the catalog
```

`api/catalog.py` (`hydrograf-commands/1`, Nogat AGI §2) holds the 14 commands: for each its name `<group> <verb>`, the function that runs it (`function`, the dotted path of the backend function: Hydrograf has no command line), the Pydantic model of its options, from which the catalog derives each option's JSON type, unit (from the suffix of its name, DEV-8.2), bounds, default, enum with the meaning of each value, examples and description, its domain document, its method and route, its English and Polish texts, its rules, its examples (an example's `call` is the HTTP call: the method, the path with its query and, for a POST, the JSON body on the same line; for a long command the start of its job) and the registry codes its route answers. `commands list` is the summary to start discovery with, `commands schema` the full entry. The same table builds the routes (`api/endpoints/commands.py`), the operation ids and the error responses of the OpenAPI document, and the jobs (§2.2.0c).

#### 2.2.0b The Server Document
```
GET /api/v1/server

Response: 200 OK (no envelope)
{"schema": "nogat-server/1",
 "services": [{"tool": "hydrograf", "version": "0.11.0", "api": {"1": "/api/v1"},
               "capabilities": ["watershed", "network", "hydrograph", "precipitation", "terrain", "point",
                                "depressions", "layers", "catalog", "jobs"],
               "gui": "/",                                            // the entry hydrograf of the deployment's GUIs (§2.2.1a), else /
               "terms": {"url": "/terms.html", "version": "1.1"},  // left out without an operator
               "attribution": [...], "terms_notice": [...]}]}         // as GET /api/v1/terms gives them
```

What this server serves, `nogat-server/1` (Nogat AGI-6.7, `api/endpoints/server.py`): one entry for Hydrograf with its version, its API's major and base, its capabilities (the groups of the catalog in its order, without `commands`, then `catalog` and `jobs`), the address of its GUI (`deployment_gui()` of `core/config.py`), its regulamin with the version of the filled template (`core/terms.py`) where the deployment names an operator, and the providers' lines of its data. Latarnik and Goniec read it to find the API, and a GUI finds its own API base here.

#### 2.2.0c Jobs (Nogat AGI-6.10, `nogat-job/1`)
```
POST /api/v1/jobs
Content-Type: application/json

Request:
{"command": "hydrograph generate",   // a long command: hydrograph generate or network delineate
 "options": {"latitude": 51.01917, "longitude": 15.88497, "duration": "1h", "probability": 1}}
                                     // its options, as its route takes them in its body

Response: 202 Accepted, Location: jobs/<id>
{"schema": "nogat-job/1", "id": "3f9c2a7be1d04c56a8e2b7f01d9c4e6a", "tool": "hydrograf",
 "command": "hydrograph generate", "state": "queued", "created_at": "2026-11-25T10:15:02.120Z",
 "started_at": null, "finished_at": null}

GET  /api/v1/jobs/<id>          — 200: the job's document
GET  /api/v1/jobs/<id>/result   — once the job has ended: the envelope of a succeeded job (status
                                  cancelled and result null for a cancelled one), the problem of a
                                  failed one with its own status and command; 409 conflict before it
                                  ends (job_running) and for an interrupted job (job_interrupted)
POST /api/v1/jobs/<id>/cancel   — 202 and the document: a queued job ends cancelled at once, a running
                                  one when its computation returns, its result discarded; an ended job
                                  stays as it is

Errors (application/problem+json):
- 400 validation_error: a command of no catalog entry (unknown_command); a command that is not long
  (not_a_job, details.allowed); options its model refuses (errors[].pointer /body/options/…)
- 404 not_found (job_expired): an id this server does not keep
- 429 rate_limited (job_limit, details retry_after_s 10 and limit 2), Retry-After: 10: the client holds 2 active jobs
```

`hydrograph generate` and `network delineate` can outlast a request: they carry `long: true` in the catalog and run only as jobs. Their routes, `POST /api/v1/hydrograph/generate` and `POST /api/v1/network/delineate`, check the body and answer 409 `conflict`, reason `run_as_job`; `POST /api/v1/jobs` checks the options as the route would, starts the job and answers at once. A job is `queued` or `running` while it is active and ends `succeeded`, `failed`, `cancelled` or `interrupted` (the schema's `partial` is never set). The store (`JobStore` of `api/jobs.py`, `app.state.jobs`) keeps every job in the process's memory, its options and result included, never on disk (ECO-059); its id, 128 random bits as 32 hexadecimal digits, is the only way to it. At most 4 jobs run at once (`WORKERS`), each in a daemon thread with a database session of its own, the others waiting `queued`; an unexpected failure ends a job `failed` with 500 `internal_error`, reason `job_failed`. An ended job is kept one hour (`KEEP_S`), then answers 404 `job_expired`. A client address holds at most 2 active jobs (`JobSlots` of `api/traffic.py`, §2.2.1b), each place given back when its job ends. At every change the ids, commands and times of the active jobs (never their options, results or clients) are written to `<state_dir>/hydrograf/jobs.json`, so that the next start of the API marks them `interrupted` (their result 409 `job_interrupted`, kept like an ended job); the ended jobs of a previous process are not kept. The front end runs both commands through `runJob` of `js/api.js` (§4.2.2).

#### 2.2.0d The API Page (Nogat AGI-6.12)
```
GET /api/v1/docs/                      — 200, the kit's nogat-api-docs.html, text/html; charset=utf-8
GET /api/v1/docs/nogat-api-docs.js     — 200, text/javascript; charset=utf-8
GET /api/v1/docs/nogat-api-docs.css    — 200, text/css; charset=utf-8
                                         (HEAD too; each Cache-Control: no-cache, a weak ETag, 304 for
                                         If-None-Match, Content-Security-Policy: default-src 'self'; …)
GET /api/v1/docs                       — 308, Location: docs/
```

The kit's API page draws the OpenAPI document of this server, `../openapi.json` of the page (`api/endpoints/api_docs.py`). Its three files are Nogat's `design/kit/` files of kit 1.6.0, copied byte for byte (DEV-15.6) into the backend's package `api/nogat/`, read once with `importlib.resources` and answered from memory; `tests/integration/test_api_docs.py` compares them with the kit's SHA-256 and every answer with them. They belong to the API, not to the front end's copy of the kit `frontend/nogat/` (kit 1.4.2, whose manifest stays Nogat's verbatim): the API serves them, behind nginx or alone. Every address of the page is relative, so it reads right under a prefix. The page needs no key, is no operation of the document and is the only documentation page: FastAPI's `docs_url` and `redoc_url` are `None`. No release served FastAPI's `/docs` or `/redoc` through nginx (the site's `/docs` was always the front end's), so neither answers a 308. nginx passes `/api/v1/docs/` to the API in `location ^~ /api/v1/docs/`, which takes the two files before the regular expression of the static `.js` and `.css` and adds no CSP of its own (the API's alone reaches the browser), and `/api/v1/docs` in an exact location, so that the API's 308 answers it, not nginx's 301.

#### 2.2.1 Health Check
```
GET /health   (HEAD too)
Response: 200 OK, Cache-Control: no-store
{
  "status": "ok",
  "app": "hydrograf",
  "version": "0.11.0"
}

Response, when the database does not answer: 503 Service Unavailable, Cache-Control: no-store
{
  "status": "failed",
  "app": "hydrograf",
  "version": "0.11.0",
  "reason": "database_unavailable"
}
```
`/health` asks PostGIS `SELECT 1` and nothing else (Nogat AGI-6.11, ECO-118): the API owns its database and cannot answer without it, so when the query fails it answers `503` `failed` with the reason `database_unavailable`, and the error goes to the application log (§7.1), never into the answer; a producer or a provider that does not answer leaves it `ok`. `version` is Hydrograf's version, `get_version()` of `core/version.py` (declared in `backend/pyproject.toml` only, REL-1.1); the admin status (`GET /api/v1/admin/status`) reports the same. `/health` stays outside the API `/api/v1` and its OpenAPI document; the request limit and the daily totals leave it out, and it is never cached, so an uptime monitor checks this path and no other (Nogat DEV-15.21).

#### 2.2.1a The Ecosystem's GUIs (ADR-082)
```
GET /api/v1/gui
Response: 200 OK
{
  "hydrolog": "http://127.0.0.1:8070/",
  "archiwista": "http://127.0.0.1:8090/"
}
```
The table `gui` of `[nogat]` (Nogat DEV-15.4, DEV-18.1) of the deployment: `HYDROGRAF_GUI` (`docker-compose.yml`, `.env.example`), else the table `gui` of `[nogat]` in the nogat.toml of NOGAT_CONFIG (`deployment_gui()`): a registry name in lower case to an http or https URL or a path from `/` on this host; `{}` without either. The settings refuse any other value of `HYDROGRAF_GUI` when they load (`gui_table()` of `core/config.py`), so the API does not start with it; a table of the file that the menu cannot use is logged and ignored. `js/nogat.js` sets the table as the `apps` of the app menu of every page (§4.2.0).

#### 2.2.1b The Public Service (ADR-084)
```
GET /api/v1/terms
Response: 200 OK
{"url": "/terms.html", "operator_email": "kontakt@example.org",   // both null without [nogat.operator]
 "attribution": ["Źródłem pochodzenia danych jest …", …],     // PMAXTP's lines when precipitation_data has rows (or the database cannot tell), then G and SG of the instance's data (core/attribution.py)
 "terms_notice": ["Regulamin danych PMAXTP: https://klimat.imgw.pl/opady-maksymalne"],   // [] without PMAXTP data
 "layers": {"elevation": {"attribution": ["Źródło: Główny Urząd Geodezji i Kartografii – GUGiK, NMT (…); dane przetworzone"], "terms_notice": []},
            "drainage": {…}, "topography": {…}, "soils": {…}}}   // the lines of each kind of the map's layers

GET /index.html                — the start page (text/html, Cache-Control: no-cache), read from frontend/index.html on every request; `/` reaches it through nginx's `index` (ADR-094)
GET /terms.html                — the regulamin of the deployment (text/html); 404 without an operator; GET /regulamin.html answers 308 to it
POST /api/v1/downloads         — 204: count one file the interface saved (the daily total downloads)

POST /api/v1/feedback
{"message": "…", "context": {"view": "select", "station": null, "parameters": {...}}}
Response: 200 {"id": 41, "status": "ok"}; any other member, at the top or in context: 400 validation_error

Over a limit: 429, Retry-After: <s>; a page: a Polish HTML page; a route: the problem
rate_limited, details {reason: request_limit|tile_limit|feedback_limit, retry_after_s,
limit, window_s}; a third active job of a client: rate_limited, details {reason: job_limit,
retry_after_s: 10, limit: 2}, Retry-After: 10 (§2.2.0c)
```
`core/terms.py` fills the kit's `nogat/nogat-terms.html` (mounted into the API at `/frontend/nogat`) once per process from `[nogat.operator]` of the `nogat.toml` that NOGAT_CONFIG names (`/config/nogat.toml` in Docker) and the address of the entry `hydrograf` of the table `gui`, with the blocks of Hydrograf's own data, `DATA_BLOCKS` (`pmaxtp`, `gugik`, `isric`, `wody-polskie`), and those the allowed base maps name (`osm` with `openfreemap` or `gugik-osm`; `kept_blocks`, §2.2.1c) (kit 1.3.0, regulamin 1.1; no `copernicus`: CORINE is not used; [ADR-085](decisions/0085-gugik-and-soilgrids-lines-own-files-and-logs.md), [ADR-089](decisions/0089-shared-base-maps-from-the-nogat-kit.md)). The providers' lines of GUGiK's and ISRIC's data, G and SG, come from `core/attribution.py` with the dates of `sources` in `frontend/data/instance.json` (`core/data_sources.py`), which the bootstrap and `scripts/write_instance_info.py` write from the Kartograf metadata of the files used. `context` of a report is the map mode (`browse`, `select`, `network`, `profile`, `identify`), `station` (always null) and `parameters` (the map, the clicked point, the watershed, the hydrograph settings, the profile line); the server adds `app_version` and stores no User-Agent.

The start page carries the Open Graph tags of Nogat DEV-15.18 ([ADR-094](decisions/0094-social-preview-of-the-start-page.md)): `index.html` holds the description, `og:type`, `og:site_name`, `og:title`, `og:description` and `twitter:card` after its title, then the marker line `<!-- og:address -->`, which `start_page` of `api/endpoints/site.py` replaces with `og:url` (the entry `hydrograf` of the table `gui`, the address `service_url` of the regulamin names, with the request's query; `/` and `/index.html` are both the start page) and `og:image` (`nogat/og-image.png` under that address, `image/png`, 1200 × 630, with its alt), every value HTML-escaped; without the entry the marker becomes nothing, and the request's `Host` is never used. The API reads the page from the front end, mounted read-only at `/frontend` in Docker; when it cannot, and while the API is down (`@page_file`), nginx sends the file itself, a whole page with the fixed tags and the marker as a comment.

The middleware `api/traffic.py` runs inside the access log's (§7.1), which records its refusals too. The client address (Nogat AGI-6.9, [ADR-091](decisions/0091-api-v1-command-catalog-envelopes-and-jobs.md)): when the API's peer is a loopback or private hop (RFC 1918, ULA, link-local: nginx, or a proxy on the host), the API takes the right-most address of `X-Forwarded-For` that is no such hop (nginx appends its own peer, `$proxy_add_x_forwarded_for`, §5.2; behind the Cloudflare Tunnel or Latarnik the proxy has put the client's address before it), and a public peer is the client itself; `X-Real-IP` and `CF-Connecting-IP` are not read. Pages (`GET` of `/index.html`, `/admin/index.html`, `/guide/index.html`, `/terms.html`) and routes count against `HYDROGRAF_REQUEST_LIMIT` in `HYDROGRAF_REQUEST_WINDOW` (300 in 60 s); `/api/tiles/` against ten times that instead; `POST /api/v1/feedback` besides against 5 in 300 s; `/health` not at all; and a client holds at most 2 active jobs (`JobSlots`, §2.2.0c). An address lives in memory for its window (ended windows are forgotten within 5 s), while it holds an active job's place, and, through the UTC day, as an HMAC-SHA-256 of the address and the User-Agent under a salt drawn daily. `core/usage.py` writes one line per UTC day to `<data_dir>/hydrograf/stats.jsonl` every 10 minutes, at 00:00 UTC and at shutdown: `visitors`, `page_views`, `stations_opened` (0), `analyses_run` (successful `GET /api/v1/watershed/delineate`, `POST /api/v1/terrain/profile`, `POST /api/v1/precipitation/depth` and `POST /api/v1/jobs`, a hydrograph or a network counted when its job starts; not the previews) and `downloads`. Both need one API process.

#### 2.2.1c The Base Maps (ADR-089)
```
GET /api/v1/basemaps
Response: 200 OK
[
  {"id": "openfreemap", "label": "OpenFreeMap szary", "kind": "vector",
   "url": "https://tiles.openfreemap.org/planet", "origin": "https://tiles.openfreemap.org",
   "minzoom": 0, "maxzoom": 14, "bounds": [-180, -85.051129, 180, 85.051129],
   "grey": true, "default": true,
   "credit": {"text": "OpenFreeMap © OpenMapTiles, dane © autorzy OpenStreetMap",
              "links": [["OpenFreeMap", "https://openfreemap.org"], …]},
   "blocks": ["osm"]},
  {"id": "gugik-osm", …, "bounds": [13.8, 48.8, 24.4, 55.0], "blocks": ["osm", "gugik"]},
  {"id": "gugik-ortho", …},
  {"id": "powiat-ortho", "label": "Ortofotomapa powiatu", "kind": "raster",   // an own base map of basemap_extra: no zoom range, bounds or blocks
   "url": "https://maps.example.org/wms?SERVICE=WMS&…&BBOX={bbox-epsg-3857}",
   "origin": "https://maps.example.org", "grey": false, "default": false,
   "credit": {"text": "Ortofotomapa © Starostwo", "links": []}}
]
```
The entries of Nogat's catalogue `frontend/nogat/nogat-basemaps.json` (kit 1.3.0, Nogat DEV-15.15) that the setting `basemaps` allows, in the catalogue's order and as it writes them, but for the `url` and `origin` of a copy the deployment serves (`basemap_mirrors`); then the deployment's own base maps (`basemap_extra`); `[]` means no base map. `core/basemaps.py` reads the settings once per process (`current_basemaps()`, called at the start of the API): `basemaps` is the first of `HYDROGRAF_BASEMAPS` and `NOGAT_BASEMAPS` (ids joined by `,`; set but empty, none), then `basemaps` of `[hydrograf]`, then of `[nogat]` in the nogat.toml of NOGAT_CONFIG (a list of ids), else every entry; `basemap_mirrors` (a table of catalogue ids to http or https addresses) and `basemap_extra` (a list of tables `{id, name, kind = "xyz"|"wms"|"vector", url, attribution, grayscale?}`; `name` becomes `label`, `xyz` and `wms` `raster`, a WMS address a tile template with `{bbox-epsg-3857}` as Archiwista builds it) come from the first of the two sections that has the key. An unknown id or a wrong value raises `InvalidSettingError` (`validation_error`; `basemap_unknown`, `basemaps_invalid`, `basemap_mirrors_invalid`, `basemap_extra_invalid`, `basemap_extra_missing`; `details` `option`, `value`, `source`, `reason`, and `field` of an own base map), an unreadable catalogue `FileOperationError` (`basemap_catalogue_unreadable`), and the API stops at start after printing the error document `hydrograf-error/1` on standard error. The CSP of nginx is not built from these settings (§5.2).

#### 2.2.2 Delineate Watershed (ADR-050)
```
Precomputed mode (with threshold_m2: the sub-catchment at the point + BFS over the graph):
GET /api/v1/watershed/delineate?latitude=52.123456&longitude=21.123456&threshold_m2=10000

Precise mode (no threshold_m2; raster delineation with pyflwdir on the fly):
GET /api/v1/watershed/delineate?latitude=52.123456&longitude=21.123456&include_hypsometric_curve=true

include_hypsometric_curve (false by default) adds the hypsometric curve in the precise mode; the
precomputed mode always adds it.

Response: 200 OK, Cache-Control: public, max-age=3600; the envelope of `watershed delineate`, its result:
{
  "schema": "hydrograf-watershed/1",
  "mode": "precomputed",  // or "precise"
  "watershed": { "boundary_geojson": { "type": "Feature", ... }, "outlet": {...}, "morphometry": {...}, ... },
  "stream": { "segment_idx": 42, "strahler_order": 3, ... },   // precomputed mode only
  "upstream_segment_indices": [42, 43, 44, ...],              // for the MVT highlighting
  "display_threshold_m2": 10000,                              // the threshold of those indices
  "info_message": null,                                       // a note when threshold_m2 was raised
  "snap_distance_m": 1918.5,                                  // from the point to watershed.outlet (E7-GAP-04)
  "handoff": {"schema": "nogat-handoff/1", ...},              // the watershed for Hydrolog's GUI (ADR-068)
  "attribution": ["Źródło: Główny Urząd Geodezji i Kartografii – GUGiK, NMT, BDOT10k (…); dane przetworzone", …],   // G, and SG with soil groups (ADR-085)
  "terms_notice": []
}
The envelope's notices: [{"level": "warning", "code": "outlet_far_from_point", "message": "Ujście zlewni leży 1,9 km od wskazanego punktu, …"}]
above 500 m; [] otherwise

Errors (application/problem+json):
- 404 not_found: no sub-catchment at this point
- 400 validation_error: coordinates, a non-positive threshold_m2; in the precise mode a point off the rasters
- 422 calculation_error: the boundary could not be built
- 422 unsupported (reason window_too_large): precise mode, the window of the rasters holds more than 40 million cells
- 503 store_unavailable: the catchment graph is not loaded; in the precise mode the DEM is not on the grid of the flow directions (reason raster_grids_differ)
- 500 internal_error: the delineation failed
```

The precise mode delineates the watershed of the point with pyflwdir on the flow directions of the preprocessing (`core/raster_service.py`), but reads them and the DEM only in a window: the bounding box of the precomputed watershed of the point at `DEFAULT_THRESHOLD_M2` (`ST_Extent` of its sub-catchments, `catchments_bounds`) plus 50 m. While the delineated watershed touches a side of the window that is not the edge of the rasters, that side moves out by half the window (at least 64 cells) and the delineation runs again, so the result is the one of the whole rasters. A window of more than 40 million cells (1000 km² of 5 m cells, about 1.5 GB at the peak of a delineation) is refused before it is read, and the DEM must have the transform and the shape of `dem_mosaic_03_flowdir.tif`.

#### 2.2.2a Delineation Preview
```
GET /api/v1/watershed/preview?latitude=50.929&longitude=16.119&threshold_m2=10000

Query as in the precomputed mode; threshold_m2 is required, the precise mode has no preview.

Response: 200 OK; the envelope of `watershed preview`, its result:
{
  "schema": "hydrograf-watershed-preview/1",
  "threshold_m2": 100000,      // threshold of the sub-catchments after the minimum threshold and the cascade
  "segment_count": 289,        // how many sub-catchments watershed delineate merges
  "catchments": {              // GeoJSON FeatureCollection (WGS84), ascending by depth
    "type": "FeatureCollection",
    "features": [
      { "type": "Feature", "geometry": { "type": "MultiPolygon", ... }, "properties": { "depth": 0 } },
      ...
    ]
  },
  "attribution": ["Źródło: Główny Urząd Geodezji i Kartografii – GUGiK, NMT, BDOT10k (…); dane przetworzone"],   // G (ADR-085)
  "terms_notice": []
}

Errors (application/problem+json):
- 404 not_found: no sub-catchment at this point
- 400 validation_error: coordinates, a missing or non-positive threshold_m2
- 503 store_unavailable: the catchment graph is not loaded
```

A preview for the animation of the GUI, before `watershed delineate` merges the boundary. The selection of the sub-catchments is shared with the precomputed mode (`_select_precomputed`: the minimum threshold `DEFAULT_THRESHOLD_M2`, the sub-catchment at the point, BFS, the cascade above 300 segments), so the preview covers the same area as the result. `depth` is the number of links upstream from the outlet sub-catchment (`CatchmentGraph.upstream_segments_by_depth`); each depth is one MultiPolygon collected by `ST_Collect` (no union), the polygons are simplified by `ST_Simplify` with a tolerance of √A / 500 m (about one pixel once the map fits the catchment, at least 1 m), and the coordinates have 5 decimal places. At most 5000 sub-catchments, the nearest to the outlet. Time (review instance): 52 km², 25 ms against 4.6 s of the full delineation; 778 km² (4418 sub-catchments, 147 depths), 0.15–0.24 s against 88 s.

#### 2.2.2b Delineate Network (ADR-080)
```
POST /api/v1/jobs
Content-Type: application/json

Request: {"command": "network delineate", "options": {…}} (§2.2.0c); POST /api/v1/network/delineate
checks the same options and answers 409 conflict (run_as_job). The options:
{
  "outlet": {"id": "P1", "latitude": 51.128, "longitude": 15.909, "name": "Kaczawa"},  // the closing section; id required (the client's handle, no default)
  "points": [                  // 0–30 control points above it; none: the closing section alone is a network
    {"id": "P2", "latitude": 51.01538, "longitude": 15.890496, "name": "Kamiennik"},
    {"id": "P3", "latitude": 51.0712, "longitude": 15.8021}
  ],
  "threshold_m2": 100000       // the stream network the points snap to (the streams of the map), ≥ 10000
}

Result of the job (GET /api/v1/jobs/<id>/result): the envelope of network delineate, its result:
{
  "schema": "hydrograf-network/1",
  "threshold_m2": 100000,
  "unit_threshold_m2": 10000,  // the sub-catchments the elements are made of
  "area_km2": 238.712375,      // the closing section's catchment, exact to the cell
  "area_check": {"watershed_km2": 238.712375, "elements_km2": 238.712375},
  "boundary_geojson": {"type": "Feature", ...},   // the closing section's boundary (WGS84)
  "points": [                  // the closing section, then the points in the order of the request
    {"id": "P1", "name": "Kaczawa", "latitude": 51.12801, "longitude": 15.90897,
     "snap_distance_m": 7.1, "at_node": false, "node": "P1"},   // id: the handle; node: J<n> or P<n>
    {"id": "P2", "name": "Kamiennik", "latitude": 51.0155, "longitude": 15.88991,
     "snap_distance_m": 4.0, "at_node": true, "node": "J1"}, ...
  ],
  "subcatchments": [           // Z1, Z2, … in the order of the hand-off
    {"id": "Z1", "kind": "headwater", "to": "J1", "point": "P2", "reach": null,   // point: the handle of the person's point at `to`
     "watershed": {...}}       // a WatershedResponse, as for a delineated watershed
  ],
  "reaches": [
    {"id": "R1", "from": "J1", "to": "P1", "length_km": 5.0712, "slope_m_per_m": 0.00981,
     "slope_method": "nmt", "upstream_elevation_m": 281.4, "downstream_elevation_m": 231.66,
     "vector_length_km": 4.87, "geojson": {"type": "Feature", ...}}
  ],
  "junctions": [               // the nodes: J<n> at a confluence, P<n> elsewhere
    {"id": "J1", "kind": "point", "point": "P2", "name": "Kamiennik", "latitude": 51.0157,
     "longitude": 15.8901, "inflows": ["Z1", "Z2"]}
  ],
  "notices": [                // in result, not the envelope's: one per reach shorter than 200 m or of the minimum slope (D10a)
    {"code": "reach_short_or_flat", "ids": ["R2"], "reach": {"length_m": 50.4,
     "slope_minimum": true, "upper_point": "P3", "lower": "J1",   // upper_point: the handle at the upper node
     "move_to": {"latitude": 50.9197045, "longitude": 15.9542906},  // the cell above J1 on P3's branch
     "lag_min": 2}}           // the lag the hand-off writes for a flat reach; null otherwise
  ],
  "handoff": {"schema": "nogat-handoff/1", ...},   // the network for Hydrolog's „Sieć i trasowanie”
  "attribution": [...], "terms_notice": []         // G and SG of the network's data (ADR-085), as in its hand-off
}

Errors (application/problem+json with command; the 400 of the options' model at the start of the job, every other one as the
failed job's result; details.point_id or details.point_ids name the point):
- 400 validation_error: coordinates, more than 30 points, an outlet without an id, an id not ^[A-Za-z0-9][A-Za-z0-9_-]{0,15}$, two ids equal without regard to case, a name with control characters, threshold_m2 below 10000 (reason invalid_request, errors[].pointer); a point that does not drain to the closing section (network_point_outside); two points on one node or stream cell, the closing section included (network_points_coincide: „Punkty {point_ids} trafiają w ten sam węzeł sieci: …”)
- 404 not_found (network_point_off_stream): no stream cell of threshold_m2 within 100 m of a point, or a point off the rasters
- 422 unsupported (network_window_too_large): the window of the closing section's catchment holds more than 60 million cells (details cells, max_cells)
- 503 store_unavailable: the catchment graph is not loaded (catchment_graph_unavailable); a raster missing (network_rasters_missing) or not on the grid of the others (raster_grids_differ); another network of this process still running after 600 s (network_delineation_busy, details.wait_s)
- 500 internal_error: the elements do not add up to the closing section's catchment (network_area_mismatch); any other failure (network_delineation_failed)
```

The network of a closing section and the control points above it (`api/endpoints/network.py`, `core/network_tree.py`, `core/network_delineation.py`, §2.4.10). Each point, the closing section included, snaps to the nearest stream cell of `threshold_m2` within 100 m, then moves to the nearest node of the network (a stream cell of `threshold_m2` into which two or more such streams drain) within 50 m of flow distance below or above it (`at_node`). Every point is a node: `points[].node` is `J<n>` at a confluence and `P<n>` elsewhere. The ids of the request are only the client's handles (`details.point_id` and `details.point_ids` name them); the ids of the response and the hand-off are the network's, numbered by a walk from the closing section (`J1` or `P1`) upward, each kind on its own, and the same points in any order give the same ids. `subcatchments[].kind` is `headwater` (a river entering a node with no reach, also one without a point; `point` the handle of the person's point at its node, else null) or `intermediate` (the przyrzecze of the reach `reach`); `reaches[].from` is the JSON name of the field `from_node`, and `slope_method` is `minimum` where the NMT does not fall between the ends of a reach (0.0001); `junctions[]` are the nodes, `kind` `confluence` (one the network made, `point` and `name` null), `point` (a person's point, a `J` or a `P`) or `outlet` (the closing section, which flows into `O`), with the `name` of its point. `notices` lists `over_scs_cn_limit` (the subcatchments whose `hydrograph_available` is false, above 250 km²) (each only when it has ids) and one `reach_short_or_flat` for every reach shorter than 200 m (`SHORT_REACH_M`) or of the minimum slope (ADR-080 D10a): its length, whether it is flat, the point at its upper end, the junction below, `move_to` (from a point into a confluence: the outlet cell above the confluence on the reach's branch, from where the point is drawn to the node; the map mode's „Przesuń P… do zbiegu”) and `lag_min`, the lag of a flat reach; the front end words them. A reach of the minimum slope is a `lag` reach of `lag_min` = max(1, round(length / 0.5 m/s / 60)) in the hand-off, with `method_reason: "flat"` and its length and slope in `node_provenance`: Hydrolog's Muskingum-Cunge cannot route a flat reach. `handoff` is one `nogat-handoff/1` with `node_provenance` around one `hydrolog-network/1` (`build_network_handoff`, [`docs/integrations/HYDROLOG.md`](integrations/HYDROLOG.md)).

A network reads the saved rasters of the closing section's whole catchment and holds at most 21 bytes a cell of them (the slope only for the statistics of the elements, the labels only until the element raster: about 1.3 GB at the cap of 60 M cells; production's whole grid of 58.6 M cells peaks at 1.77 GB with the interpreter), so each process delineates one network at a time: the run holds a `threading.Lock` of its process, and a job waits for it at most `NETWORK_LOCK_WAIT_S` (600 s; a job, unlike the request it replaced, has no proxy timeout), then ends with 503 `network_delineation_busy`. The API runs one process ([ADR-084](decisions/0084-public-service-terms-limit-and-statistics.md)), so one network runs at a time while other jobs may run beside it (§2.2.0c). The OpenAPI responses of the command are the catalog's codes (`validation_error`, `not_found`, `unsupported`, `calculation_error`, `store_unavailable`, `conflict`, besides `rate_limited` and `internal_error`); any exception that is not a `HydrografError` is logged and becomes 500 `network_delineation_failed`.

#### 2.2.2c Network Preview (ADR-081)
```
POST /api/v1/network/preview
Content-Type: application/json

Request: the options of network delineate (§2.2.2b)

Response: 200 OK; the envelope of `network preview`, its result:
{
  "schema": "hydrograf-network-preview/1",
  "threshold_m2": 100000,
  "unit_threshold_m2": 10000,
  "area_km2": 240.328025,      // the closing section's catchment, exact to the cell: the full run's
  "points": [                  // as the full run's, and whether a raster splits the point's unit
    {"id": "P1", "name": "Kaczawa", "latitude": 51.12801, "longitude": 15.90897,
     "snap_distance_m": 11.8, "at_node": false, "node": "P1", "inside_unit": true}, ...
  ],
  "subcatchments": [           // the full run's ids, kinds and nodes
    {"id": "Z1", "kind": "headwater", "to": "J1", "point": null, "reach": null,
     "area_km2": 71.87555,     // exact to the cell: the full run's
     "outline_approximate": false,   // it holds a part of a unit that a point splits
     "boundary_geojson": {"type": "Feature", ...}}   // null without a polygon of its own
  ],
  "reaches": [                 // the full run's length; the stream lines between its ends
    {"id": "R1", "from": "J1", "to": "P1", "length_km": 1.2969, "geojson": {"type": "Feature", ...}}
  ],
  "junctions": [...],          // as the full run's
  "notices": [{"code": "over_scs_cn_limit", "ids": ["Z1"], "reach": null}],   // and the full run's reach_short_or_flat
  "attribution": [...], "terms_notice": []    // G of the network's drainage (ADR-085)
}

Errors: those of network delineate but 422 and network_delineation_busy (no window, no lock);
any other failure is 500 internal_error (network_preview_failed)
```

The option „Sieć zlewni” of „Wybierz zlewnię” asks for it after every change of its points ([ADR-081](decisions/0081-network-preview-on-the-catchment-graph.md); `core/network_preview.py`, §2.4.10). The points snap as for the full run (`snap_point`, the windows around the clicks) and `build_network_tree` builds the same tree, so the ids, the places of the points and junctions and the errors of the composition are the full run's. The areas are the cells of the units, a unit split by a point counted from the accumulation at the point; the reach lengths are the differences of the flow distances; the outlines unite on a grid of 10 m the largest sub-catchment of any threshold that one element holds whole, the units of 1 ha only around the outlets of the elements (production's whole area: 91 polygons); a unit split by a point goes whole to the element with most of its cells (`inside_unit`, `outline_approximate`). No window of the closing section's catchment is read and no lock is taken: on production 0.08 s for the Kamiennik and 0.37 s for the whole area of 792 km².

#### 2.2.3 Generate Hydrograph
```
POST /api/v1/jobs
Content-Type: application/json

Request: {"command": "hydrograph generate", "options": {…}} (§2.2.0c); POST /api/v1/hydrograph/generate
checks the same options and answers 409 conflict (run_as_job). The options:
{
  "latitude": 52.123456,
  "longitude": 21.123456,
  "duration": "1h",            // required without custom_precipitation
  "probability": 10,           // required without custom_precipitation
  "amc": "II",                 // I | II | III, II by default
  "custom_precipitation": {    // optional: your own series instead of PMAXTP and the hietogram
    "timestep_min": 10,        // > 0 and ≤ 1440
    "depths_mm": [0.5, 2.0, 6.5, 3.0, 1.0],  // ≥ 0, 1–2000 values, sum > 0
    "derived_from": null,      // "pmaxtp": a copy of a PMAXTP hyetogram; "imgw", "chmu": a series of
                               // IMGW-PIB's archives or ČHMÚ's open data (ADR-083, amended 2026-11-25)
    "attribution": [],         // the lines of the series' file unchanged (Obserwator's series export),
    "terms_notice": []         // each a line of the data derived_from names, ≤ 20 of ≤ 1000 characters
  },
  "morphometry": { ... }       // optional: the fast path (advanced mode), fractional cn
}

Result of the job (GET /api/v1/jobs/<id>/result): the envelope of hydrograph generate, its result
hydrograf-hydrograph/1 (full structure in DATA_MODEL.md, section 6.4):
  precipitation.source: "pmaxtp" | "custom"; probability_percent = null for your own series
  water_balance.cn_used: float (the CN after the AMC conversion)
  metadata.amc; metadata.hyetograph_type = null for your own series
  attribution: PMAXTP's [PS, PP, M] for PMAXTP and a series derived from it, IMGW-PIB's [S, P] or
  ČHMÚ's [C, CP] for a series of their data, then G and SG of the watershed's data (delineated,
  or with morphometry_origin); terms_notice: [RK] with PMAXTP, [RD] with IMGW-PIB's archives;
  [] and [] for your own rainfall on your own morphometry (ADR-083, ADR-085); the hand-off has
  the same fields, without them when they are empty
  the envelope's notices (not a member of result): [{"level": "warning", "code": "outside_applicability", "message": "Hydrogram
  jednostkowy SCS: powierzchnia zlewni = 100 km² – powyżej zakresu stosowania 0–51,8 km². …"}]:
  Hydrolog's warnings while it computed this hydrograph, identical ones once, in Polish from
  core/hydrolog_notices.py (`outside_applicability` for the applicability range of a formula,
  `outside_unverified_range` for a typical range without a published source; Hydrolog's English
  message for a code it does not word); [] without warnings; a Snyder hydrograph leaves out
  those of the tc it does not use (E5b-06)
  hydrolog_version, formula_versions: Hydrolog's version and {spec name: formula_version} of
  each of its formulas the hydrograph depends on (core/formula_versions.py, Nogat CMP-2.8): the
  weighting of the PMAXTP grid, the hyetograph, the SCS-CN retention and runoff, the AMC
  conversion, the tc and the unit hydrograph or Nash's estimation, the convolution, and, for a
  delineated watershed, its tr55_cn and equal_area_slope; the hand-off's result.computed_with
  carries both
Problems (application/problem+json with command): the 400 of the options' model at the start of
          the job (errors[].pointer /body/options/…), every other one as the failed job's result
Response: 400 validation_error (application/problem+json), e.g. for the rainfall series; before
          anything is computed, unknown_attribution_line (with details.line) for a line of
          custom_precipitation that is not one of the data derived_from names, or that comes
          without derived_from; storm_not_whole_steps (reason not_multiple) for a duration that
          is not a whole number of timestep_min, euler_ii_step_below_curve (reason not_covered)
          for an Euler II step under 5 min (Hydrolog ADR-0046, ADR-0042); Hydrolog's refusals of
          an input by the standard's reason (outside_physical_range, invalid_type,
          precondition_failed with details.constraint; core/hydrolog_refusals.py):
          formula_input_outside_physical_range, formula_input_invalid_type,
          formula_physical_condition and formula_precondition_failed name the formula and
          the input or the constraint; lutz_centroid_beyond_length (Lc ≤ L),
          lutz_shares_over_area (U + W ≤ 100 %) and kerby_kirpich_overland_not_shorter (the
          flow path longer than its overland segment) have sentences of their own; any other
          refusal is invalid_parameters with Hydrolog's message
Response: 422 unsupported (catchment_too_large) above area_limit_km2 (250 km²), for a
          delineated catchment (before its boundary is merged) and for one given in
          morphometry alike; lutz_parameters_missing and snyder_parameters_missing (reason
          missing_morphometry) without the longest flow path, its equal-area slope (Lutz)
          or Lc
```

Without `morphometry` (the full path) the command delineates the watershed as `watershed delineate` does in the precomputed mode at 10 000 m², with its cascade to a coarser threshold above 300 sub-catchments (E5b-04: merging thousands of 1 ha sub-catchments took minutes), and computes with that watershed's morphometry, CN, PMAXTP cells and lines, as the GUI sends them on the fast path; `watershed` is the delineation without its hypsometric curve, and the area of the computation the graph's, unrounded.

Euler II is built from the PMAXTP depth–duration curve of the probability: each of the 16
durations weighed as the design depth and multiplied by the user's areal reduction factor
([ADR-088](decisions/0088-lutz-jg-at-request-time-and-the-euler-ii-curve-scaled-by-the-areal-reduction-factor.md), Hydrolog ADR-0042); the hand-off's rainfall carries it as `depth_duration_mm`. Lutz's
estimation reads `flow_path_length_km` and `flow_path_equal_area_slope_m_per_m` (ADR-088,
Hydrolog ADR-0053), Snyder's L `flow_path_length_km` (Hydrolog ADR-0043).

`attribution` and `terms_notice` are the lines of Nogat DEV-20.2 and DEV-20.7 for PMAXTP data, byte for byte from `core/attribution.py`: the source with the address of the PMAXTP page (PS), the note that the data were processed (PP), the monograph of the project (M) and the link to the PMAXTP terms (RK, „Regulamin danych PMAXTP: https://klimat.imgw.pl/opady-maksymalne”); no summary of the terms (Nogat ECO-065); then G of the GUGiK data of the watershed with the dates of `instance.json` and SG with its soil groups ([ADR-085](decisions/0085-gugik-and-soilgrids-lines-own-files-and-logs.md)). A product made with the result shows them visibly and carries them on ([ADR-083](decisions/0083-provider-attribution-in-every-product.md)).

`hydrograph scenarios` (§2.2.4) also returns `amc` (`["I", "II", "III"]`), `custom_precipitation_max_steps` (2000) and `area_limit_km2` (250). The messages of `errors[]` of a 400 follow `Accept-Language` like `detail`: pydantic's English without the header, a Polish text of the error type with its limits for `pl` (e.g. `/body/options/hyetograph_alpha` of a job's start: „Wartość nie może być większa niż 20.”); pointers and types do not change.

#### 2.2.3a Layer Availability
```
GET /api/v1/layers/availability

Response: 200 OK; the envelope of `layers availability`, its result:
{"schema": "hydrograf-layers/1", "sewer": true}   // whether sewer_network or sewer_nodes holds data
```
The „Warstwy” panel shows the layer „Kanalizacja deszczowa” only with `sewer: true`.

#### 2.2.4 List Scenarios
```
GET /api/v1/hydrograph/scenarios

Response: 200 OK; the envelope of `hydrograph scenarios`, its result:
{
  "schema": "hydrograf-scenarios/1",
  "durations": ["5min","10min","15min","30min","45min","1h","1.5h","2h","3h","6h","12h","18h","24h","36h","48h","72h"],
  "probabilities": [0.01,0.02,0.03,0.05,0.1,0.2,0.3,0.5,1,2,3,5,10,20,30,40,50,60,70,80,90,95,98,98.5,99,99.5,99.9],
  "tc_methods": [...],
  "hyetograph_types": [...],
  "uh_models": [...],
  "snyder_defaults": {...},
  "nash_estimation_methods": [...]
}
```

#### 2.2.4a Design Depth (ADR-069, ADR-091)
```
POST /api/v1/precipitation/depth
Content-Type: application/json

Request:
{
  "boundary": {"type": "Polygon", "coordinates": [[[15.85, 51.0], [15.95, 51.0], [15.95, 51.06], [15.85, 51.06], [15.85, 51.0]]]},
                               // a GeoJSON Polygon or MultiPolygon, or a Feature of one, in WGS84:
                               // result.watershed.boundary_geojson of watershed delineate
  "duration_min": 60,          // a duration of PMAXTP's tables: 5, 10, 15, 30, 45, 60, 90, 120, 180, 360, 720, 1080, 1440, 2160, 2880, 4320
  "probability_percent": 1     // an exceedance probability of PMAXTP's tables (those of hydrograph scenarios)
}

Response: 200 OK; the envelope of `precipitation depth`, its result:
{
  "schema": "hydrograf-design-depth/1",
  "pmaxtp_depth_mm": …,        // the Thiessen mean over the boundary, unrounded
  "duration_min": 60,
  "probability_percent": 1.0,
  "interpolation": "thiessen",
  "area_km2": …,               // the area of the boundary, to 0.0001 km²
  "pmaxtp_points": [{"easting_m": ..., "northing_m": ..., "latitude": ..., "longitude": ...,
                     "precipitation_mm": ..., "weight": ..., "area_km2": ..., "distance_m": null}, ...],
  "attribution": [...],        // PMAXTP's PS, PP and M
  "terms_notice": [...]        // PMAXTP's RK
}

Errors (application/problem+json):
- 400 validation_error: a duration or probability outside PMAXTP's tables; a boundary that is no
  Polygon or MultiPolygon, empty, invalid or outside WGS84 (boundary_invalid)
- 422 unsupported (boundary_too_large): a boundary above 10 000 km² (details area_km2, limit_km2)
- 404 no_data (no_design_depth_data): no PMAXTP data of the scenario around the boundary
- 500 internal_error (design_depth_failed)
```

The design depth of a catchment, for a client that computes the hydrograph elsewhere (Nogat's flow F1: one point gives one design depth in the ecosystem; `api/endpoints/precipitation.py`). It is the depth `hydrograph generate` takes for the same watershed and scenario before any areal reduction factor (`thiessen_cells` and `areal_depth` of `core/precipitation.py`, [ADR-069](decisions/0069-pmaxtp-watershed-mean-by-thiessen-polygons.md), §2.4.8), so a hydrograph made from it by Hydrolog with that total equals Hydrograf's own. No areal reduction factor is applied.

#### 2.2.5 Terrain Profile
```
POST /api/v1/terrain/profile
Content-Type: application/json

Request:
{
  "geometry": { "type": "LineString", "coordinates": [[lon, lat], ...] },
  "n_samples": 100
}

Response: 200 OK, Cache-Control: public, max-age=3600; the envelope of `terrain profile`, its result:
{
  "schema": "hydrograf-terrain-profile/1",
  "distances_m": [0.0, 10.5, ...],
  "elevations_m": [150.0, 151.2, ..., 0.0],
  "dem_gaps": [false, false, ..., true],
  "total_length_m": 1050.0,
  "attribution": ["Źródło: Główny Urząd Geodezji i Kartografii – GUGiK, NMT (wytworzono …, pozyskano …); dane przetworzone"],
  "terms_notice": []
}
Response: 404 no_data (no_elevation_data) when no sample has DEM data
```

`dem_gaps` marks the samples where the DEM has no data (off its extent, e.g. past the boundary of the clipped data); `elevations_m` holds 0.0 there, so a client must read the mask, not the value (the frontend draws a gap, B5).

`attribution` and `terms_notice` are G of the NMT of the elevations ([ADR-085](decisions/0085-gugik-and-soilgrids-lines-own-files-and-logs.md)), once, and no terms line. The water of the analysis results was withdrawn with them ([ADR-096](decisions/0096-external-analysis-results-withdrawn.md)).

#### 2.2.5a Identify Point
```
GET /api/v1/point/identify?latitude=51.0158&longitude=15.9042&threshold_m2=100000

Response: 200 OK; the envelope of `point identify`, its result hydrograf-point/1
```
Everything Hydrograf knows at one point, for the mode „Identyfikuj”: `coordinates` (WGS84; PL-1992 `easting_m`/`northing_m`; `pl2000` with `zone`, `epsg`, `easting_m` and `northing_m` in the PL-2000 zone of the longitude, EPSG:2176–2179; only the Polish systems), `elevation_m` and `slope_percent` (DEM rasters), `stream` (the nearest `bdot_streams` line up to 5 km away, a nearest-neighbour search over its GiST index, with `distance_m`), `water_body` (BDOT10k `OT_PTWP_A` polygon from `FRONTEND_DATA_DIR/bdot_lakes.geojson`, not in the database), `land_cover` (category, BDOT10k class, `cn` for AMC II as in the catchment CN, `cn_amc_i` and `cn_amc_iii` converted by Hydrolog's `SCSCN.adjust_cn_for_amc` as for the hydrograph, imperviousness), `soil_hsg`, `depression` and `subcatchment` (`stream_catchments` + `stream_network` at `threshold_m2`, floored to 10000; `channel_length_km`, the main channel at the segment's downstream end traced as for a watershed delineated there, and `distance_to_outlet_km`, the D8 flow distance from there to the outlet of the network, where the water leaves the data area, both from the in-memory `CatchmentGraph` and `null` without it). A member is `null` where its source has nothing; a point off the DEM is outside the data: 404 `no_data`; no DEM: 503 `store_unavailable`.

The query parameters: `latitude` and `longitude` (required, WGS84) and `threshold_m2` (optional, > 0). An invalid parameter is a `validation_error` problem (400) whose `errors[].pointer` names it, e.g. `/query/latitude`. The answer has no side effects and can be cached; the front end keeps it for 5 minutes (`js/api.js`).

`attribution` and `terms_notice` are G and SG of the GUGiK and SoilGrids data of the members the answer gives ([ADR-085](decisions/0085-gugik-and-soilgrids-lines-own-files-and-logs.md)), each once. The water of the analysis results was withdrawn with them ([ADR-096](decisions/0096-external-analysis-results-withdrawn.md)).

#### 2.2.6 Depressions (Blue Spots)
```
GET /api/v1/depressions/list?min_volume=0&max_volume=1e9&min_area=100&max_area=1e9&bbox=minlon,minlat,maxlon,maxlat

Response: 200 OK, Cache-Control: public, max-age=3600; the envelope of `depressions list`, its
          result hydrograf-depressions/1: a GeoJSON FeatureCollection in WGS84, at most 500
          features, the largest volume first, each with id, volume_m3, area_m2, max_depth_m
          and mean_depth_m; bbox optional, in WGS84
```

#### 2.2.7 MVT Tiles
```
GET /api/tiles/streams/{z}/{x}/{y}.pbf?threshold=100000      (threshold [m²], default 100000)
GET /api/tiles/catchments/{z}/{x}/{y}.pbf?threshold=100000
GET /api/tiles/landcover/{z}/{x}/{y}.pbf
GET /api/tiles/sewer/{z}/{x}/{y}.pbf

Response: Mapbox Vector Tiles (PBF)
```
The tiles stay at `/api/tiles/` (`api/endpoints/tiles.py`, [ADR-091](decisions/0091-api-v1-command-catalog-envelopes-and-jobs.md)), the one path below `/api/` outside `/api/v1`: they are no command and no part of the API (no envelope, not in the OpenAPI document), the map's URLs and caches key them, and they keep their own limit (ten times the general one, §2.2.1b) and their quiet access log (§7.1). Their thresholds, which an agent reads to choose `threshold_m2`, are the command `layers thresholds`:
```
GET /api/v1/layers/thresholds

Response: 200 OK; the envelope of `layers thresholds`, its result:
{"schema": "hydrograf-thresholds/1", "streams": [10000, 100000, …], "catchments": [10000, 100000, …]}
// [m²], smallest first: the DISTINCT threshold_m2 of stream_network and of stream_catchments
// (catchments [] while stream_catchments does not exist)
```

#### 2.2.8 Admin Panel (ADR-034)
```
All endpoints require the X-Admin-Key header with the key of ADMIN_API_KEY or ADMIN_API_KEY_FILE
(read per request); without a key on the server every one answers 401 admin_key_not_configured.
Every answer is Cache-Control: no-store; the requests are limited, never counted (ADR-086).
Prefix: /api/v1/admin (ADR-091). Any other address at or below it needs the key the same way
and answers 404 not_found only with it (Nogat DEV-15.20).

GET  /api/v1/admin/status             — app, version, started_at, uptime_s, data_dir, disk, checks (database, catchment_graph, data_dir) of Nogat DEV-15.13
GET  /api/v1/admin/stats?from=&to=    — the days of stats.jsonl between two UTC days (default the last 30), the current day as counted, totals but visitors
GET  /api/v1/admin/resources          — CPU, RAM (psutil), DB size and pool, rows per table, catchment graph, MB of the data directories (each walked in a thread of its own, the request waiting at most 5 s: null and total_mb null until its first walk ends; E5b-02)
GET  /api/v1/admin/cleanup/estimate   — estimate of the space that cleanup frees (size_mb null while a directory of the target is walked for the first time)
POST /api/v1/admin/cleanup            — {"targets": ["all" | "cache"]}: the processing data (rasters, overlays, tiles, the tables) or the download cache, through execute_clean() of scripts/clean.py
GET  /api/v1/admin/bootstrap/status   — status of the bootstrap process
POST /api/v1/admin/bootstrap/start    — start the bootstrap subprocess
POST /api/v1/admin/bootstrap/cancel   — cancel bootstrap
GET  /api/v1/admin/bootstrap/stream   — SSE stream of the bootstrap logs (timeout 3600s)
POST /api/v1/admin/bootstrap/upload-boundary — upload a watershed boundary

POST   /api/v1/admin/sewer/upload     — upload a sewer network file (ADR-051/052), auto-detects the format, returns detected_format and layers
GET    /api/v1/admin/sewer/status     — status of the sewer data
DELETE /api/v1/admin/sewer            — delete the sewer data
PUT    /api/v1/admin/sewer/config     — enabled, source file and layers, field_mapping and role_mapping (ADR-052)

GET    /api/v1/admin/feedback         — reports, newest first (limit, offset), with unread_count; each {id, created_at, message, context, is_read, legacy}: legacy the contact, page_url, user_agent and diagnostics of a report of the old form, null for new reports
PATCH  /api/v1/admin/feedback/{id}    — {"is_read": true|false}: mark a report read or unread
DELETE /api/v1/admin/feedback/{id}    — delete a report
```

---

### 2.3 Business Logic - Data Flow

#### Watershed Delineation (Sequence Diagram)
```
User → Frontend → API → Core Logic → Database → Core Logic → API → Frontend → User
  |       |        |         |           |          |        |       |        |
  Click   GET      Validate  Find        Query     Build    JSON    Render   See
  point   request  coords    nearest     graph     GeoJSON  response boundary boundary
                             stream      upstream
```

**Detailed flow ([ADR-022](DECISIONS.md#adr-022-eliminacja-flowgraph-z-runtime-api), [ADR-026](DECISIONS.md#adr-026-selekcja-oparta-o-poligon-zlewni-2026-02-16)):**
1. **Frontend:** The user clicks a point (lat, lon) → `GET /api/v1/watershed/delineate` with the point in the query (precomputed mode with `threshold_m2`, else precise)
2. **API (FastAPI):** Pydantic validation (are lat/lon in range)
3. **Core Logic** (`watershed_service.py` + `catchment_graph.py`):
   - `CatchmentGraph.find_catchment_at_point(x, y, threshold, db)` → the sub-catchment containing the point (`ST_Contains` on `stream_catchments`), the threshold raised to `DEFAULT_THRESHOLD_M2` ([ADR-026](DECISIONS.md#adr-026-selekcja-oparta-o-poligon-zlewni-2026-02-16))
   - `CatchmentGraph.traverse_upstream()` → BFS over the graph of sub-catchments
   - Cascaded merge threshold: above 300 segments (`_MAX_MERGE`) the merge takes the first coarser threshold of the graph whose BFS selects at most 300 (10000 → 100000 → 1000000 → 10000000 m²), else the coarsest
   - `merge_catchment_boundaries()` → ST_UnaryUnion of the pre-computed polygons in PostGIS
   - `get_segment_indices()` → the `segment_idx` of the BFS at the clicked threshold (`upstream_segment_indices`, `display_threshold_m2`) for the highlighting of the MVT tiles
   - Aggregation of the pre-computed stats from numpy arrays (zero raster operations)
4. **Database:** PostGIS queries to `stream_network` + `stream_catchments`
5. **Core Logic:** Conversion to GeoJSON (EPSG:2180 → WGS84)
6. **API:** Return the envelope `hydrograf-result/1`: the delineation as its `result`, the notice of an outlet far from the point as its `notices` (§2.2.0)
7. **Frontend:** MapLibre GL JS renders the polygon on the map, MVT tiles highlight the sub-catchments

**Execution time:** < 1s (typical), < 5s (large watersheds)

---

#### Hydrograph Generation (Sequence Diagram)
```
0. The front end starts a job of hydrograph generate (POST /api/v1/jobs, §2.2.0c) and follows it (GET /api/v1/jobs/<id>) until it ends
1. Delineate the watershed (as above)
2. Compute the parameters (area, length, slope, CN)
3. Take the PMAXTP depth (the mean over the Thiessen polygons of the grid in the watershed, ADR-069; times an areal reduction factor if given) or your own series (custom_precipitation)
4. Generate the hyetograph (Beta / Block / Euler II; skipped for your own series)
5. Compute the effective precipitation (SCS CN converted by the AMC)
6. Compute tc by the chosen method (NRCS by default; Hydrolog, from each method's own inputs; none for Nash)
7. Generate the UH (SCS, Nash or Snyder)
8. Convolution Pe * UH = Q(t)
9. End the job: GET /api/v1/jobs/<id>/result answers the envelope, the hydrograph as its result and Hydrolog's warnings as its notices
```

**Execution time:** < 5s

---

### 2.4 Core Logic Modules

#### 2.4.1 `core/morphometry.py`
**Responsibilities:**
- The shape indices of a watershed (`calculate_shape_indices`: compactness, circularity, elongation, form factor, lemniscate ratio, mean width), compatible with Hydrolog's `WatershedParameters`

It is the only function of the module. The rest of the morphometry of the runtime API (area, perimeter, length, elevation,
slope, channel, drainage indices, hypsometric curve) is computed from the catchment graph by
`build_morph_dict_from_graph()` in `core/watershed_service.py` and `CatchmentGraph.aggregate_stats()`.
The main stream is traced by `CatchmentGraph.trace_main_channel()` in `core/catchment_graph.py`.

The delineation itself (nearest catchment, upstream traversal over the catchment graph, boundary
merge) is in `core/watershed_service.py` and `core/catchment_graph.py`; the API endpoint and
`scripts/analyze_watershed.py` both run it through `watershed delineate` (`GET /api/v1/watershed/delineate`).

#### 2.4.2 `core/catchment_graph.py`

Singleton in-memory graph of sub-catchments based on numpy arrays and a scipy sparse CSR matrix (~87-285k nodes depending on the area, ~0.5 MB of RAM). Loaded in a thread of its own, started at the start of the API and again when the network in the database changes: every request takes it from `loaded_catchment_graph()`, which reads `network_version()` (the file nodes and the write counters of `stream_catchments` and `stream_network` in PostgreSQL's cumulative statistics, under a millisecond) and returns the current graph when it was loaded at that version. Otherwise (no graph yet, a published run, a run of the whole raster, the BDOT10k matching after it, a clean-up) it starts a daemon thread that loads a new graph in a session of its own and makes it the current one, unless a load already runs, and returns None at once, so the endpoints answer 503 `catchment_graph_unavailable` until the new graph is current instead of holding the request for the load (about 20 s for the 201,195 nodes of the area h07; about 6 min for the 163,750 sub-catchments of the scenario test of 2026-11-15/16 while another bootstrap shared the disk, so nginx answered 504 at 120 s: E5b-01). One load runs at a time; a request that finds the network changed again during a load starts the next one after it. A request keeps the graph it started with. A failed load is logged and leaves no graph, so the next request loads again. `wait_for_catchment_graph(timeout_s)` waits for the running load, for the callers that need the graph itself: the admin panel's bootstrap after its run and `analyze_watershed`.

**Key concepts:**
- **BFS traversal** — `traverse_upstream` to delineate the watershed
- **trace_main_channel** — selects the main channel with branch selection by `upstream_area_km2` ([ADR-046](DECISIONS.md#adr-046-upstream_area_km2-jako-kryterium-wyboru-galezi-w-trace_main_channel)) and returns a FeatureCollection with the segment geometries
- **aggregate_stats** — aggregation of the pre-computed zonal stats (area, elevation, slope, stream metrics) + hydraulic length relative to the outlet
- **is_real_stream** — marks the segments matched to the BDOT10k reference streams ([ADR-044](DECISIONS.md#adr-044-bdot10k-stream-matching-w-preprocessingu))
- **aggregate_hypsometric** — hypsometric curve from merging the elevation histograms per segment

Details: `core/catchment_graph.py`

#### 2.4.3 `core/watershed_service.py`

Delineation logic shared by two endpoints (watershed, hydrograph). It avoids expensive raster operations at runtime: all work is based on CatchmentGraph and pre-computed stats.

**Key responsibilities:**
- **Merge catchment boundaries** — 3 strategies: direct (small watersheds), batched ST_UnaryUnion, fallback to a coarser snap grid. Cascade threshold escalation for large watersheds (`cascade_escalate`): above 300 segments, the first coarser threshold of the graph with at most 300, else the coarsest
- **Boundary smoothing** — `ST_SimplifyPreserveTopology(5.0)` + `ST_ChaikinSmoothing(3)` ([ADR-032](DECISIONS.md#adr-032-wygladzanie-granic-zlewni-chaikin-smoothing))
- **Main channel FeatureCollection** — geometry of the main channel with the `is_real_stream` flag per segment ([ADR-044](DECISIONS.md#adr-044-bdot10k-stream-matching-w-preprocessingu))
- **Flow path GeoJSON** — longest flow path + divide flow path ([ADR-048](DECISIONS.md#adr-048-droga-spływu-z-działu-wód-jako-osobna-geometria)) as geometries to display
- **Morphometric parameters** — `build_morph_dict_from_graph()` builds a dictionary compatible with Hydrolog
- **Land cover / HSG stats** — helpers that compute the CN and the land cover within the watershed boundary

Details: `core/watershed_service.py`

#### 2.4.4 `core/db_bulk.py`
**Responsibilities:**
- Bulk INSERT via PostgreSQL COPY (55k rec/s vs 2.6k rec/s with INSERT)
- Management of statement_timeout (override + restore)

#### 2.4.5 `core/stream_extraction.py`
**Responsibilities:**
- Vectorization of streams from the accumulation raster
- Segmentation at confluences ([ADR-024](DECISIONS.md#adr-024-precyzyjna-selekcja-cieku--segmentacja-konfluencyjna--fine-threshold-bfs)) and at changes of the Strahler order
- Generation of the label raster for `pyflwdir.basins()`

#### 2.4.6 `core/zonal_stats.py`
**Responsibilities:**
- `zonal_summary`: the statistics of the sub-catchments of process_dem (count, min/max/mean of the elevation, mean slope, the largest flow distance, the elevation histograms) in two numba passes over the raster, the memory per label only
- `zonal_bincount`, `zonal_min`, `zonal_max`, `zonal_elevation_histogram` (`np.bincount`, scipy): `generate_depressions.py` and the reference of `zonal_summary` in the tests

#### 2.4.7 Hydrolog library (external)
**Responsibilities:** (delegated to `hydrolog`, pinned by its tag `v0.17.0` (0.17.0, Hydrograf 0.11.0) in `backend/pyproject.toml`, REL-5.3, REL-6.4; range `>=0.17.0,<0.18`, REL-5.2; Hydrograf 0.10.0 pinned its tag `v0.16.0`; Hydrograf 0.9.0 pinned its tag `v0.15.0`; Hydrograf 0.8.3 and 0.8.4 pinned its tag `v0.14.2` within `>=0.11.0,<0.15`; Hydrograf 0.8.2 pinned its tag `v0.14.1` (candidate-22); Hydrograf 0.8.1 pinned its tag `v0.11.1` (candidate-20), which carries the names of the hyetograph Hydrograf imports ([ADR-093](decisions/0093-english-identifiers.md)), within `>=0.11.0,<0.12`; during that patch's work the commits `20b3f67` and earlier of Hydrolog's branch `hotfix/english-identifiers`; Hydrograf 0.8.0 pinned its tag `v0.11.0` (candidate-19), Hydrograf 0.7.3 pinned its tag `v0.10.2` (candidate-18) within `>=0.10.0,<0.11`, Hydrograf 0.7.2 pinned its tag `v0.10.1` (candidate-17), Hydrograf 0.7.0 pinned its tag `v0.10.0` (candidate-16), Hydrograf 0.6.1 pinned its tag `v0.9.1` within `>=0.9.0,<0.10`)
- Hyetograph generation (Beta, Block, Euler II)
- SCS CN model (effective precipitation)
- Unit hydrograph: SCS, Nash IUH, Snyder
- Numerical convolution
- Time of concentration (Kirpich, NRCS, Giandotti, FAA, Kerby, Kerby-Kirpich)
- Equal-area slope of a longitudinal profile (`equal_area_slope`): Lutz's Jg of the longest flow path (`core/divide_flow_path.py`, [ADR-088](decisions/0088-lutz-jg-at-request-time-and-the-euler-ii-curve-scaled-by-the-areal-reduction-factor.md))

Hydrograf calls Hydrolog through the endpoint `api/endpoints/hydrograph.py`:
```python
from hydrolog import BetaHyetograph, HydrographGenerator, WatershedParameters
```

#### 2.4.8 `core/precipitation.py`
**Responsibilities:**
- Queries to the `precipitation_data` table
- The design depth of a watershed: the mean of the PMAXTP grid points weighted by their
  Thiessen polygons inside it ([ADR-069](decisions/0069-pmaxtp-watershed-mean-by-thiessen-polygons.md)); IDW at a point without a boundary

**Main functions:**
```python
def thiessen_cells(boundary_2180: BaseGeometry, db: Session) -> list[ThiessenCell]:
    """Grid points whose Thiessen polygons overlap the watershed, with the overlap."""

def areal_depth(cells, duration, probability, db) -> DesignDepth | None:
    """Watershed mean of a scenario (Hydrolog's thiessen_polygons)."""

def point_depth(point, duration, probability, db) -> DesignDepth | None:
    """IDW of the 4 nearest grid points at a point (Hydrolog's inverse_distance_weighting)."""
```

#### 2.4.9 `core/land_cover.py`
**Responsibilities:**
- Intersection of the boundary with the land cover
- Computing the weighted CN

**Main functions:**
```python
def get_land_cover_for_boundary(boundary: Polygon | MultiPolygon, db: Session) -> dict | None:
    """The land cover of the watershed and the area-weighted CN of its soil-cover
    complexes (ADR-075, ADR-097): categories, total_area_m2, weighted_cn (None without soil
    groups), weighted_imperviousness, forest_pct, urban_pct, hsg_assumed_pct, complexes;
    None without land cover."""

def determine_cn(boundary, db, config_cn=None, use_kartograf=True, cache_dir=None,
                 teryt=None) -> tuple[float, str, dict | None]:
    """The CN of a watershed: the explicit one, else the database's, else Kartograf's data
    by the same rule; NoDataError (cn_not_determined) without them (ADR-097)."""
```

#### 2.4.10 Network delineation: `core/network_tree.py`, `core/network_delineation.py`, `core/network_preview.py`, `core/handoff.py` (ADR-080, ADR-081)
**Responsibilities:**
- `core/network_tree.py` (pure, on the catchment graph; `build_network_tree(cg, outlet, points, threshold_m2)`): the nodes of the network (stream cells of `threshold_m2` into which two or more such streams drain), every control point, the closing section included, drawn to the nearest node within 50 m below or above it (`at_node`), the parent of each control point, the trunk of each control point and of each branch of points that enter a trunk through one unit by `trace_main_channel` ([ADR-046](DECISIONS.md#adr-046-upstream_area_km2-jako-kryterium-wyboru-galezi-w-trace_main_channel)), the junctions, every branch that joins at a point at a node entering it (a river without a point as a headwater of its own), the element of every unit of the closing section's catchment (`CatchmentGraph.upstream_tree`), the units split by points, the ids `J…` and `P…` of the nodes, `Z…`, `R…` and the outlet `O` (`OUTLET_ID`), numbered by a walk from the closing section upward and listed in the order of the hand-off; a `Junction` carries its `kind`, the handle of its `point` and its `inflows`, a `PointNode` the handle, the place, `at_node` and its `node`
- `core/network_delineation.py` (`delineate_network(cg, db, outlet, points, threshold_m2, settings=None) -> Network`): snapping in a window of 100 m, one window of the six saved rasters over the closing section's catchment (at most 60 M cells), the element raster with the split units (pyflwdir basins), the area check in cells (B5), the measures of every element from its cells (`core/cell_parameters.py`, a `WatershedResponse` each), the boundaries as one coverage simplified at 5 m, the reaches (length from the flow distances, slope from the NMT, the BDOT10k check length from `bdot_streams`)
- `core/network_preview.py` (`preview_network(cg, db, outlet, points, threshold_m2, settings=None) -> NetworkPreview`, [ADR-081](decisions/0081-network-preview-on-the-catchment-graph.md)): the snapping and the tree of the full run, the areas of the elements from the cells of their units (a split unit from the accumulation at its points, `Place.accumulation_cells`), the reach lengths from the flow distances and their lines from `stream_network`, the outlines from a cover of the closing section's catchment by the largest sub-catchment of any threshold that one element holds whole (`outline_cover`, `CatchmentGraph.coarser_at_outlets`) united by element on a grid of 10 m in PostGIS; no window of the closing section's catchment
- `core/handoff.py`: `build_handoff` writes the hand-off of a watershed ([ADR-068](decisions/0068-handoff-to-hydrolog-built-by-the-api.md), `Z1` into `OUT`), `build_network_handoff(network, names, created_at=None)` that of a network: one `nogat-handoff/1` with `node_provenance` around one `hydrolog-network/1` with the network's ids and the outlet `O`, no id of the request, no rainfall, time step, result or reach sections ([`docs/integrations/HYDROLOG.md`](integrations/HYDROLOG.md))

The steps and their reasons: [`docs/COMPUTATION_PIPELINE.md`](COMPUTATION_PIPELINE.md) (Phase 7), [ADR-080](decisions/0080-network-delineation-at-control-points.md) and [ADR-081](decisions/0081-network-preview-on-the-catchment-graph.md).

---

### 2.5 New Concepts (CP4+)

#### County discovery (ADR-045, ADR-061)
Kartograf finds the counties (TERYT) of an area itself: `kartograf.download_landcover` takes a bbox, a sheet code or a TERYT code and covers every county the area intersects (`scripts/download_landcover.py`, the bootstrap). Hydrograf's own discovery from the WFS PRG ([ADR-045](DECISIONS.md#adr-045-wfs-prg-zamiast-grid-sampling-wms-dla-teryt-discovery)) is gone.

#### DEM auto-discovery (ADR-049)
A mechanism that finds the DEM file automatically with a fallback chain: `DEM_PATH` → the VRT mosaic of the active unit run (`core/active_run.py`) → `dem_mosaic.vrt` → `dem_mosaic_01_dem.tif` → `dem_mosaic.tif` → `dem_mosaic_02_filled.tif` in `DEM_DIR`. Of the files of `DEM_DIR`, the first on the grid of the flow directions (the same transform and shape as `dem_mosaic_03_flowdir.tif`) wins, and the first that exists only when none is: the input mosaic `dem_mosaic.vrt` that a bootstrap leaves is the uncut mosaic once the rasters are cut to the area, and the precise mode refuses a DEM off that grid (503 `raster_grids_differ`). It is `resolve_dem_path()` of the settings in `core/config.py`; `resolve_stream_distance_path()`, `resolve_flowdir_path()`, `resolve_slope_path()` and `resolve_subcatchment_labels_path()` find the other rasters of the pipeline the same way (`resolve_pipeline_raster()`).

#### Chaikin stream smoothing (ADR-047)
Smoothing of the stream geometry with the Chaikin algorithm during preprocessing: `insert_stream_segments` of `core/db_bulk.py` inserts the lines with `ST_ChaikinSmoothing(geom, 3)`, which keeps their end points. It reduces the noise of the raster vectorization and keeps the topology of the network. Used together with monotonic smoothing ([ADR-041](DECISIONS.md#adr-041-monotoniczne-wygładzanie-cieków)).

#### BDOT10k stream matching (ADR-044)
Matching of the streams derived from the DEM to the reference streams of BDOT10k (the topographic objects database). Matched segments are marked `is_real_stream=True` in `stream_network`. The flag is propagated to CatchmentGraph and returned in the main channel FeatureCollection.

#### Divide flow path (ADR-048)
Determination of the flow path from the watershed divide (the longest path from the watershed boundary to the outlet). It complements the longest flow path as an additional morphometric parameter. The geometries of both paths are stored per sub-catchment in `stream_catchments` (columns `longest_flow_path_geom`, `divide_flow_path_geom`). For a delineated watershed, `core/divide_flow_path.py` reads the cells of the watershed itself (cells of its sub-catchments in `dem_mosaic_10_subcatchments_<threshold>.tif`) once and draws both paths from them: the longest flow path starts at the cell farthest along the flow (`dem_mosaic_04b_stream_distance.tif`), the divide flow path at the farthest boundary cell (a 4-neighbour outside); both follow `dem_mosaic_03_flowdir.tif` to the outlet, so the drawn longest flow path has the length of `flow_path_length_km` (D8 steps of 5 m or 5√2 m), and the divide flow path, with the same baseline, is never longer. The lines join the cell centres where the direction changes, as `stream_network` joins them, so they lie on the streams they follow. Neither `longest_flow_path_geom` nor `divide_flow_path_geom` is read for a watershed; without the rasters the response has no flow path lines.

The same window of the filled DEM (`dem_mosaic_02_filled`, on the grid of the labels) gives the longest flow path the equal-area slope of its longitudinal profile, `flow_path_equal_area_slope_m_per_m`, Lutz's Jg ([ADR-088](decisions/0088-lutz-jg-at-request-time-and-the-euler-ii-curve-scaled-by-the-areal-reduction-factor.md), Hydrolog ADR-0053): the cells of the traced path from its end cell up to its head, each at its flow distance from the end cell and its elevation, S = 2A/L² by Hydrolog's `equal_area_slope` (`profile_equal_area_slope`); null without the saved filled DEM, for a gap in the profile or a profile without positive area. The elements of a network and the parameters export get it from their own cells (`core/cell_parameters.py::flow_path_parameters`).

#### Monotonic stream smoothing (ADR-041, ADR-072, ADR-077)
The DEM along every burned BDOT10k line descends strictly in the direction of its flow (`smooth_streams_monotonic`, `core/hydrology.py`). The direction of a line is the first of: towards the mouth of its MPHP watercourse; down the DEM of its whole watercourse for the blocks of lines digitized against the rest of it (a block whose own DEM falls more than 2 m the way it is digitized keeps it); the digitized direction, reversed only where the DEM rises along the line by more than 2 m over at least 200 m ([ADR-072](decisions/0072-stream-smoothing-follows-the-digitized-direction.md)). An artificial connector never takes its direction from the DEM along it. `classify_endorheic_lakes` takes the burned lines in the directions the smoothing returns. The diagnostic `scripts/check_stream_directions.py` writes for each line the rule that decides it and whether it is reversed (`regula`, `odwraca`, `blok_zachowany`) to a GeoPackage, without changing the pipeline.

#### Storm-sewer network integration (ADR-051, ADR-052)
Inclusion of the storm-sewer network in the hydrological model. The network topology is defined explicitly by the user (it is not detected by heuristics). Two input formats: Format A (points with `downstream_id`) and Format B (points + lines with `from_node`/`to_node`). 4 node roles: inlet, outlet, junction, storage (compatible with SWMM/HEC-RAS).

**Two-phase pipeline:**
- **Phase 1 — Clean fdir:** DEM preprocessing without the sewer network (fill → fdir → acc), validation of the fdir loops (`validate_against_fdir()`)
- **Phase 2 — Sewer burning + hydrology:**
  - **Step 3b — Inlet burning:** burning of the sewer inlets into the DEM (`burn_inlets()`): lowering the elevation in the inlet cells
  - **Step 4a — FA reconstruction:** reconstruction of the flow accumulation in the inlet cells (`reconstruct_inlet_fa()`)
  - **Step 4b — Sewer routing:** routing of the flow accumulation through the sewer network (`route_fa_through_sewer()`)
  - **Step 4c — FA propagation:** propagation of the modified FA down the stream network (`propagate_fa_downstream()`)

Sewer data are stored in the tables `sewer_nodes` (nodes: inlets, outlets, junctions, storage) and `sewer_network` (pipe segments). A file is uploaded through the admin panel (`/api/v1/admin/sewer/upload`, SHP, GPKG, GeoJSON or ZIP up to 50 MB, the limit of nginx, format auto-detection) and loaded by the pipeline with CRS validation and reprojection to EPSG:2180. Modules: `core/sewer_topology.py` (parser + topology validator, 11 validation rules), `core/sewer_service.py` (graph building and FA routing logic), `scripts/download_sewer.py` (loads a file, returns the tuple `(points_gdf, lines_gdf)`).

---

## 3. Database Architecture

### 3.1 Schema Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                     precipitation_data                          │
├─────────────────────────────────────────────────────────────────┤
│ id (PK)              SERIAL                                     │
│ geom                 GEOMETRY(Point, 2180)                      │
│ duration             VARCHAR(10)  ('5min'...'72h', 16 values)   │
│ probability          FLOAT        (0.01...99.9, 27 values)      │
│ precipitation_mm     FLOAT                                      │
│ source               VARCHAR(50)  ('IMGW_PMAXTP')              │
│ updated_at           TIMESTAMP                                  │
│                                                                 │
│ Indexes:                                                        │
│   - idx_precipitation_geom (GIST on geom)                       │
│   - idx_precipitation_scenario (on duration, probability)       │
│   - idx_precipitation_duration, idx_precipitation_probability   │
│   - UNIQUE (geom, duration, probability)                        │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│                          land_cover                              │
├─────────────────────────────────────────────────────────────────┤
│ id (PK)              SERIAL                                     │
│ geom                 GEOMETRY(MultiPolygon, 2180)              │
│ category             VARCHAR(50)  ('las', 'zabudowa', etc)     │
│ imperviousness       FLOAT        (0.0 - 1.0)                  │
│ bdot_class           VARCHAR(20)  (source: layer[:kind])        │
│                                                                 │
│ Indexes:                                                        │
│   - idx_land_cover_geom (GIST on geom)                         │
│   - idx_category (on category)                                 │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│                        stream_network                            │
├─────────────────────────────────────────────────────────────────┤
│ id (PK)              SERIAL                                     │
│ geom                 GEOMETRY(LineString, 2180)                │
│ name                 VARCHAR(100)                               │
│ length_m             FLOAT                                      │
│ strahler_order       INT                                        │
│ threshold_m2         INT                                        │
│ upstream_area_km2    FLOAT                                      │
│ mean_slope_percent   FLOAT                                      │
│ source               VARCHAR(50)  ('DEM_DERIVED')              │
│ segment_idx          INTEGER  -- 1-based per threshold (ADR-026) │
│ is_real_stream       BOOLEAN  -- matched to BDOT10k (ADR-044)│
│ is_sewer_augmented   BOOLEAN  -- flag: modified by the sewer network (ADR-051) │
│                                                                 │
│ Indexes:                                                        │
│   - idx_stream_network_geom (GIST on geom)                     │
│   - idx_stream_geom_t<threshold>, idx_stream_geom_dem_derived    │
│     (partial GIST)                                             │
│   - idx_stream_threshold (threshold_m2, strahler_order)        │
│   - idx_stream_threshold_segidx (threshold_m2, segment_idx)    │
│   - idx_stream_unique (UNIQUE: name, threshold_m2, geohash)    │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│                      stream_catchments                          │
├─────────────────────────────────────────────────────────────────┤
│ id (PK)              SERIAL                                     │
│ geom                 GEOMETRY(MultiPolygon, 2180)               │
│ segment_idx          INT                                        │
│ threshold_m2         INT                                        │
│ area_km2             FLOAT                                      │
│ mean_elevation_m     FLOAT                                      │
│ mean_slope_percent   FLOAT                                      │
│ strahler_order       INT                                        │
│ downstream_segment_idx INT                                      │
│ elevation_min_m      FLOAT                                      │
│ elevation_max_m      FLOAT                                      │
│ perimeter_km         FLOAT                                      │
│ stream_length_km     FLOAT                                      │
│ elev_histogram       JSONB                                      │
│ hydraulic_length_km  FLOAT                                      │
│ max_flow_dist_m      FLOAT                                      │
│ longest_flow_path_geom GEOMETRY(LineString, 2180)               │
│ divide_flow_path_geom  GEOMETRY(LineString, 2180)               │
│ outlet_flow_dist_m   FLOAT  -- migration 003                     │
│ flow_path_head_elev_m, overland_length_m, overland_drop_m,      │
│ stream_head_elev_m   FLOAT  -- migration 004 (ADR-070)          │
│                                                                 │
│ Indexes:                                                        │
│   - idx_catchments_geom (GIST on geom)                         │
│   - idx_catchment_geom_t<threshold> (partial GIST)             │
│   - idx_catchments_threshold (threshold_m2, strahler_order)    │
│   - idx_catchments_threshold_segment (threshold_m2, segment_idx) │
│   - idx_catchments_downstream (threshold_m2, downstream_segment_idx) │
│   - idx_catchments_area, idx_catchments_flow_path_geom,        │
│     idx_catchments_divide_flow_path_geom                       │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│                         depressions                             │
├─────────────────────────────────────────────────────────────────┤
│ id (PK)              SERIAL                                     │
│ geom                 GEOMETRY(Polygon, 2180)                    │
│ volume_m3            FLOAT                                      │
│ area_m2              FLOAT                                      │
│ max_depth_m          FLOAT                                      │
│ mean_depth_m         FLOAT                                      │
│                                                                 │
│ Indexes:                                                        │
│   - idx_depressions_geom (GIST on geom)                        │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│                          soil_hsg                               │
├─────────────────────────────────────────────────────────────────┤
│ id (PK)              SERIAL                                     │
│ geom                 GEOMETRY(MultiPolygon, 2180)               │
│ hsg_group            VARCHAR(1)  ('A', 'B', 'C', 'D')          │
│ area_m2              FLOAT                                      │
│                                                                 │
│ Indexes:                                                        │
│   - idx_soil_hsg_geom (GIST on geom)                           │
│   - idx_soil_hsg_group (on hsg_group)                          │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│                        bdot_streams                              │
├─────────────────────────────────────────────────────────────────┤
│ id (PK)              SERIAL                                     │
│ geom                 GEOMETRY(LineString, 2180)                 │
│ layer_type           VARCHAR(10)                                │
│ name                 VARCHAR(200)                               │
│ length_m             FLOAT                                      │
│                                                                 │
│ Indexes:                                                        │
│   - idx_bdot_streams_geom (GIST on geom)                       │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│                        sewer_nodes                              │
├─────────────────────────────────────────────────────────────────┤
│ id (PK)              SERIAL                                     │
│ geom                 GEOMETRY(Point, 2180)                      │
│ node_type            VARCHAR(20)  ('inlet','outlet','junction','storage')  │
│ component_id         INTEGER                                    │
│ depth_m              FLOAT                                      │
│ invert_elev_m        FLOAT                                      │
│ dem_elev_m           FLOAT                                      │
│ burn_elev_m          FLOAT                                      │
│ fa_value             INTEGER                                    │
│ total_upstream_fa    INTEGER                                    │
│ root_outlet_id       INTEGER  → sewer_nodes(id)                │
│ nearest_stream_segment_idx INTEGER                              │
│ source_type          VARCHAR(20)                                │
│ rim_elev_m           FLOAT                                      │
│ max_depth_m          FLOAT                                      │
│ ponded_area_m2       FLOAT                                      │
│ outfall_type         VARCHAR(20)                                │
│ updated_at           TIMESTAMP                                  │
│                                                                 │
│ Indexes:                                                        │
│   - idx_sewer_nodes_geom (GIST on geom)                        │
│   - idx_sewer_nodes_node_type (on node_type)                   │
│   - idx_sewer_nodes_root_outlet_node_type (root_outlet_id, node_type) │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│                       sewer_network                             │
├─────────────────────────────────────────────────────────────────┤
│ id (PK)              SERIAL                                     │
│ geom                 GEOMETRY(LineString, 2180)                 │
│ node_from_id         INTEGER  → sewer_nodes(id)                │
│ node_to_id           INTEGER  → sewer_nodes(id)                │
│ diameter_mm          INTEGER                                    │
│ width_mm             INTEGER                                    │
│ height_mm            INTEGER                                    │
│ cross_section_shape  VARCHAR(20)                                │
│ invert_elev_start_m  FLOAT                                      │
│ invert_elev_end_m    FLOAT                                      │
│ material             VARCHAR(50)                                │
│ manning_n            FLOAT                                      │
│ length_m             FLOAT                                      │
│ slope_percent        FLOAT                                      │
│ source               VARCHAR(255)                               │
│ updated_at           TIMESTAMP                                  │
│                                                                 │
│ Indexes:                                                        │
│   - idx_sewer_network_geom (GIST on geom)                      │
│   - idx_sewer_network_node_from_id (on node_from_id)           │
│   - idx_sewer_network_node_to_id (on node_to_id)              │
└─────────────────────────────────────────────────────────────────┘
```

Besides: `feedback` (migrations 002 and 007: the reports of „Zgłoś uwagę”) and `processing_runs` and `processing_units` (migration 005: the runs of the bootstrap by PGW units, [ADR-071](decisions/0071-pgw-units-and-boundary-event-routing.md)); the columns of every table are in [`docs/DATA_MODEL.md`](DATA_MODEL.md).

---

### 3.2 Example SQL Queries

#### Find the Sub-catchment at a Point (stream_catchments)
```sql
-- CatchmentGraph.find_catchment_at_point
SELECT segment_idx FROM stream_catchments
WHERE threshold_m2 = :threshold
  AND ST_Contains(geom, ST_SetSRID(ST_Point(:x, :y), 2180))
LIMIT 1;
```

The runtime API walks upstream with `CatchmentGraph.traverse_upstream()` (an in-memory BFS, ~5–50 ms); no recursive query runs.

#### Fetch Precipitation (Thiessen polygons)
```sql
-- core/precipitation.py, areal_depth: the depths of a scenario at the grid points whose
-- Thiessen polygons overlap the watershed (thiessen_cells, shapely); Hydrolog's
-- thiessen_polygons weighs them by the areas of the polygons inside the watershed
SELECT ST_X(geom) AS x, ST_Y(geom) AS y, precipitation_mm
FROM precipitation_data
WHERE duration = :duration
  AND probability = :probability
  AND geom && ST_MakeEnvelope(:x0, :y0, :x1, :y1, 2180);
```

#### Compute the CN for a Watershed
```sql
-- The pieces of the soil-cover complexes (core/land_cover.py, _COMPLEXES_SQL, which
-- also returns the land cover whole and the assumed groups); the CN of a piece is the
-- one of its source on its soil group in Hydrolog's table (core/cn_tables.py, ADR-097)
WITH soils AS (
    SELECT hsg_group, ST_Intersection(geom, ST_GeomFromGeoJSON($1)) AS geom
    FROM soil_hsg
    WHERE ST_Intersects(geom, ST_GeomFromGeoJSON($1))
)
SELECT
    lc.category,
    lc.bdot_class,
    s.hsg_group,
    SUM(ST_Area(ST_Intersection(lc.geom, s.geom))) AS area_m2
FROM soils s
JOIN land_cover lc ON ST_Intersects(lc.geom, s.geom)
GROUP BY lc.category, lc.bdot_class, s.hsg_group;
```

#### Merge Upstream Catchments (ST_Union)
```sql
-- core/watershed_service.py, _merge_direct (up to 100 segments; more: batches on a
-- 10 m grid, then a 50 m grid as the fallback), smoothed by _SMOOTH_SQL
SELECT ST_AsBinary(
    ST_Multi(ST_Buffer(
        ST_ChaikinSmoothing(
            ST_SimplifyPreserveTopology(
                ST_Buffer(ST_Buffer(ST_UnaryUnion(ST_Collect(geom)), :gap_close), -:gap_close),
            5.0),
        3),
    0))
) AS geom
FROM stream_catchments
WHERE threshold_m2 = :threshold
  AND segment_idx = ANY(:idxs);
```

#### MVT Tile Query (ST_AsMVT)
```sql
-- api/endpoints/tiles.py, the catchments; the tile's box in EPSG:3857 comes from z/x/y
WITH mvt_data AS (
    SELECT
        ST_AsMVTGeom(
            ST_Transform(c.geom, 3857),
            ST_MakeEnvelope(:xmin, :ymin, :xmax, :ymax, 3857),
            4096, 64, true
        ) AS geom,
        c.strahler_order,
        c.area_km2,
        c.mean_elevation_m,
        c.segment_idx
    FROM stream_catchments c
    WHERE c.threshold_m2 = :threshold
      AND c.geom IS NOT NULL
      AND ST_Area(c.geom) > :min_geom_area
      AND ST_Intersects(
          c.geom,
          ST_Transform(ST_MakeEnvelope(:xmin, :ymin, :xmax, :ymax, 3857), 2180)
      )
)
SELECT ST_AsMVT(mvt_data, 'catchments', 4096, 'geom') AS tile
FROM mvt_data;
```

---

### 3.3 Database Optimization

#### Indexes
- **GIST indexes** for all geometry columns
- **B-tree indexes** for foreign keys and frequently filtered columns

#### Connection Pooling
```python
# core/database.py
from sqlalchemy import create_engine
from sqlalchemy.pool import QueuePool

engine = create_engine(
    DATABASE_URL,
    poolclass=QueuePool,
    pool_size=10,          # 10 connections
    max_overflow=5,        # +5 burst
    pool_timeout=30,       # 30s wait for connection
    pool_recycle=3600      # recycle after 1h
)
```

#### Query Optimization
- **EXPLAIN ANALYZE** for all slow queries
- **Partial indexes**: the GIST indexes of the geometries per threshold (`idx_stream_geom_t<threshold>`, `idx_catchment_geom_t<threshold>`)
- **Materialized views** for frequently used aggregations (future)

---

## 4. Frontend Architecture

### 4.1 File Structure

```
frontend/
├── index.html               # SPA — Archiwista shell; MapLibre GL JS (vendor/), the kit's charts, no Bootstrap
├── admin/                   # Admin panel at /admin/ (ADR-086): index.html is Nogat's <nogat-admin> shell with the sections
│                            #   „Zasoby”, „Przetwarzanie NMT”, „Czyszczenie”, „Granice i kanalizacja” (admin.css, admin.js shared,
│                            #   resources.js, processing.js with the MapLibre area map over the kit's first raster base map, cleanup.js, boundaries.js; IIFE scripts)
├── img/
│   └── hydrograf.svg         # Hydrograf mark (top bar, favicon)
├── nogat/                    # Copies of Nogat's GUI kit 1.4.2 (design/kit/, ADR-082 to ADR-086, ADR-089) — do NOT edit, copy them again
│   ├── nogat-admin.js        # <nogat-admin> and its views „Zgłoszenia”, „Statystyki” (the days shown saved as hydrograf_stats_<first>_<last>.csv, Nogat DEV-19.21), „Stan” (ES module, ADR-086)
│   ├── nogat-admin.css       # Their styles, in the tokens
│   ├── nogat-app-menu.js     # <nogat-app-menu>: the menu „Aplikacje” of the deployment's GUIs (ES module)
│   ├── nogat-app-menu.css    # Its styles, in the tokens
│   ├── nogat-basemaps.json   # The catalogue of the shared base maps (Nogat DEV-15.15): ids, labels, tiles, origins, bounds, credits, the regulamin's blocks; read by core/basemaps.py (ADR-089)
│   ├── nogat-basemaps.js     # <nogat-basemaps> (the switcher, the choice kept as nogat-basemap), BASEMAP_TEXTS, maplibreBasemap (a base map whose tiles fail with none loaded, once every tile asked has answered, comes off with onFailure) and removeMaplibreBasemap (which empty MapLibre's credit once no source is credited), leafletBasemap (no user since ADR-092), the kit's grey style and its repaint (ES module)
│   ├── nogat-basemaps.css    # The switcher, the credit in the map's attribution control (12 px, folded behind „i” up to 860 px), the grey style's colours
│   ├── nogat-chart.js        # The kit's chart module (Nogat DEV-15.16, ADR-090): every chart of js/charts.js (ES module, through nogat.js)
│   ├── nogat-chart.css       # Its styles, in the tokens (Hydrograf's series classes in css/app.css)
│   ├── nogat-command-form.js # The kit's command form (Nogat DEV-15.17), not used by Hydrograf yet (ES module)
│   ├── nogat-command-form.css # Its styles, in the tokens
│   ├── nogat-sources.js      # <nogat-sources>: the view's strip of provider lines and its dialog, fillSources() for the welcome window (ES module)
│   ├── nogat-sources.css     # Its styles, in the tokens
│   ├── nogat-handoff.js      # The hand-off: labels, hydrograf_handoff_<subject>.json (nameSlug, Nogat DEV-19.21), text, clipboard with its fallback, download (ES module)
│   ├── nogat-terms.html      # The regulamin template 1.1 with its blocks, which core/terms.py fills (ADR-084)
│   ├── nogat-terms.css       # Its styles, in the tokens
│   ├── nogat-terms.md        # The regulamin's text for review
│   ├── nogat-terms-operator.md # The kit's draft regulamin for an operator's instance (Nogat ECO-079), not linked
│   ├── nogat-kit.json        # Kit version and SHA-256 of each file
│   ├── nogat.json            # Nogat's files copied beside the kit (DEV-15.6): og-image.png, from design/social/hydrograf/ at develop 843f8dc, with its SHA-256 (ADR-094)
│   ├── og-image.png          # The social preview image, 1200 × 630, which the start page's og:image names (Nogat DEV-15.18)
│   └── marks/                # The marks of the four GUIs (Nogat design/marks/): archiwista, hydrograf, hydrolog, obserwator
├── guide/
│   ├── index.html            # Scrolling user guide (/guide/; /instrukcja/ answers 308) with TOC and chapters; its anchors are English, the former Polish ones aliases of js/guide.js (ADR-093)
│   ├── guide.css             # Guide layout; chrome and colours come from shared CSS
│   ├── presentation.css      # Separate layout for docs/Hydrograf-prezentacja.html slides
│   └── Hydrograf-*.png       # Shared 256-colour screenshots for guide and presentation
├── vendor/                   # Third-party libraries byte for byte as published (npm), each with its licence files; no CDN
│   ├── maplibre-gl-6.14.0/   # maplibre-gl.mjs, maplibre-gl-worker.mjs, maplibre-gl.css, LICENSE.txt: Obserwator's files byte for byte (ADR-092), the map of the main page and the area map of /admin/
│   └── openmaptiles-fonts-2.0/ # noto-sans-regular/: the glyph ranges 0-255, 256-511, 512-767, 1024-1279, 8192-8447 (.pbf) of openmaptiles/fonts v2.0 with LICENSE (OFL-1.1), the names of the kit's grey style
├── css/
│   ├── tokens.css            # Copy of Nogat's design/tokens.css — do NOT edit, copy it again
│   ├── chrome.css            # Shared shell: top bar, rail, panels, buttons (index, guide)
│   └── app.css               # Main page: map, Warstwy/Zlewnia panels, profile drawer, phone layout
└── js/
    ├── theme-init.js         # Theme from localStorage (`nogat-theme`) before the first paint
    ├── theme-switch.js       # Theme switch Auto/Jasny/Ciemny in /guide/
    ├── guide.js              # The guide's former Polish anchors: an address with one is rewritten to its English id by history.replaceState and that part scrolled into view (Nogat DEV-2.6, ADR-093); only on /guide/
    ├── shell.js              # Main-page shell: panels, width handles, phone layout, theme
    ├── api.js                # API client of /api/v1 (ADR-091): fetch wrappers resolving to the envelopes; runJob starts a job of a long command (POST /api/v1/jobs), polls it after 300 ms and then every second, reads its result and cancels it on an aborted signal
    ├── map.js                # The one owner of MapLibre GL JS (ADR-092): loads its module by import(), Hydrograf.map.ready; the slots, overlays by id, vector tiles of the streams, land cover and sewer, the DEM, the watershed, tooltips, markers, the profile's drawing, legends, describe()
    ├── coords.js             # Cursor coordinates (bottom left): WGS84, PL-1992 or PL-2000 by Gauss–Krüger in the browser; not on touch screens
    ├── charts.js             # The kit's charts (ADR-090): hypsometry, land cover/HSG bars, profile (its readout moves the map marker), hietogram, hydrograph; their „PNG”
    ├── attribution.js        # The providers' lines of a response (ADR-083): their union over the view's surfaces in the strip #view-sources, the trailing CSV columns and the JSON/GeoJSON fields of the exports
    ├── layers.js             # „Warstwy” panel: the flood hazard map overlay (WMS of Wody Polskie) and the kit's <nogat-basemaps> fed by GET /api/v1/basemaps, drawn by js/map.js with the kit's maplibreBasemap, with the failure notice #basemap-notice (ADR-089), overlays, opacity, zoom to extent, the „Przybliż mapę” hints; flow accumulation threshold in ha/km²
    ├── profile.js            # Terrain profile (line drawing) in the drawer at the bottom of the map
    ├── hydrograph.js         # Hietogram form (AMC, rainfall source) and hydrograph form, balance, charts
    ├── custom-rain.js        # Own rainfall series: table of steps, paste, CSV import, copy of the hietogram
    ├── rain-export.js        # Export of the hietogram (CSV, JSON) and of its PMAXTP points with weights (GeoJSON), named by Nogat DEV-19.21: hydrograf_hyetograph_<duration>_p<probability>[_arf<factor>].csv/.json, hydrograf_pmaxtp-points_<…>.geojson; an own series hydrograf_hyetograph_custom.csv/.json
    ├── info.js               # (i) explanations: markers, shared panel, MathML formulas; opened by a click, a tap, Enter or Space, closed by the same (i), Esc or a click outside
    ├── info-texts.js         # 87 explanations (formula, variables, unit, meaning) keyed by an API field, a control id or a kind of the network's elements
    ├── advanced.js           # Advanced mode: editing of the morphometry for hydrograph generate (a job)
    ├── depressions.js        # Depressions (blue spots) overlay
    ├── identify.js           # Mode „Identyfikuj”: marker and point card (point identify, GET /api/v1/point/identify)
    ├── network.js            # „Wybierz zlewnię” → „Sieć zlewni”: the closing section, then the points, each marker labelled by its node's id (J<n>, P<n>) after every preview (network preview, POST /api/v1/network/preview), the characteristics (network delineate as a job), the network on the map, its tree and selection in the panel (ADR-080, ADR-081, ADR-091)
    ├── handoff.js            # „Przekazanie do Hydrologa”: the hand-off of the watershed or of the network through the kit's nogat-handoff.js (ADR-068, ADR-080, ADR-082)
    ├── nogat.js              # ES module (index, guide): imports the kit, sets GET /api/v1/gui as the apps of <nogat-app-menu>, defines <nogat-basemaps>, puts the hand-off module and the kit's base maps (texts, maplibre, remove, repaint) on window.Hydrograf.nogat (ADR-082, ADR-089)
    ├── terms.js              # GET /api/v1/terms: the link „Regulamin” at the bottom of the rail and under the guide's table of contents (`#terms-link`), the `terms` of the menu and of the strip, every line of the service's data (PMAXTP's, G, SG) for the welcome window and the lines of the layers' kinds (`layers`) for the strip, the operator's e-mail under „Zgłoś uwagę” (ADR-084, ADR-085)
    ├── feedback.js           # „Zgłoś uwagę” form (native <dialog>): the text and the view's context, no contact (ADR-084)
    ├── instance.js           # The area of the instance from /data/instance.json (also on /guide/: [data-instance-area])
    ├── welcome.js            # Welcome dialog (native <dialog>): first visit and the main-page top-bar "Instrukcja" button; the full provider lines and terms (fillSources)
    └── app.js                # Orchestrator: init, work modes, click routing, Zlewnia panel
```

`js/` holds 24 IIFE modules on `window.Hydrograf`, all loaded by the main page (`instance.js` and `terms.js` by the guide too), and one ES module, `nogat.js`, which imports Nogat's kit (`nogat/`) and puts it on `window.Hydrograf.nogat` ([ADR-082](decisions/0082-nogat-kit-menu-and-handoff.md)); `theme-init.js`, `theme-switch.js` and the guide's `guide.js` stay outside the namespace. `map.js` loads MapLibre's ES module by `import()` ([ADR-092](decisions/0092-the-map-on-maplibre-gl-js.md)). `admin/` holds the 5 IIFE scripts of the admin panel; `processing.js` imports the kit's `nogat-basemaps.js` and MapLibre's module dynamically for its area map ([ADR-089](decisions/0089-shared-base-maps-from-the-nogat-kit.md), ADR-092). [ADR-065](decisions/0065-nogat-visual-identity-and-archiwista-shell.md) removed `css/glass.css`, `css/style.css` and `js/draggable.js`.

The visual identity comes from Nogat (standard DEV-15.3, ECO-055, [ADR-065](decisions/0065-nogat-visual-identity-and-archiwista-shell.md)): the pattern is in Nogat's `design/`, the mockup in `design/mockups/hydrograf/`. Colours, fonts, radii and shadows only through the variables of `css/tokens.css`; a change of the palette is made in Nogat and ends with copying the file again.

---

### 4.2 UI Components

#### 4.2.0 Shell

The main page uses the Archiwista shell (`chrome.css` + `app.css` + `shell.js`):

- **Top bar** — the mark `img/hydrograf.svg`, the buttons „Zgłoś uwagę” and „Instrukcja” (in that order), the app menu „Aplikacje” and the theme switch Auto/Jasny/Ciemny (`data-theme` on `<html>`, the choice in `localStorage` `nogat-theme`; `theme-init.js` sets it before the first paint, so the light theme does not flash). On the main page the guide button opens the welcome dialog, whose link opens `/guide/` in a new tab; a modified click opens the guide directly. The admin page `/admin/` has the kit's own top bar („Hydrograf · Administracja”, „Wróć do aplikacji”, „Wyloguj”; [ADR-086](decisions/0086-admin-panel-on-the-nogat-kit.md)).
- **App menu „Aplikacje”** ([ADR-082](decisions/0082-nogat-kit-menu-and-handoff.md), Nogat DEV-15.4) — the kit's `<nogat-app-menu current="hydrograf">` left of the theme switch on `/` and `/guide/` (not on the admin page, DEV-15.13): a button with a grid icon (the icon alone on phones) that opens the list of the GUIs of `GET /api/v1/gui` (§2.2.1a), each with its mark (`nogat/marks/`), name and one line; Hydrograf marked „Ta aplikacja” and not a link, every other GUI opening in its tab `nogat-<name>`. Without a table of GUIs (`HYDROGRAF_GUI`, else `[nogat] gui` of NOGAT_CONFIG), or with Hydrograf alone in it, the button is not drawn. After a copy or a download the hand-off's status links „Otwórz Hydrologa” to the same address and tab.
- **Welcome dialog** — `welcome.js`, a native `<dialog>` like „Zgłoś uwagę”: on the first visit two paragraphs (a factual summary of what Hydrograf computes; the area of the data and that the results are estimates for preliminary analyses, not a hydrological forecast) and the buttons „Otwórz instrukcję” (new tab) and „Przejdź do mapy”. The box „Nie pokazuj ponownie” stores the choice in `localStorage` (`hydrograf-welcome-hidden`). The area of the data comes from `/data/instance.json` (`instance.js`; `frontend/data/instance.json`, served by `location ^~ /data/`, written by the bootstrap or `scripts/write_instance_info.py`): „Obszar danych: <area.name> (ok. <area_km2> km²); NMT <nmt.resolution_m> m, zestaw danych „<set.name>” (zamknięty <set.closed_at>)”. Without the file (404) or with another schema the neutral text remains.
- **Navigation rail** — Mapa and Logowanie (`/admin/`, the admin panel on Nogat's kit, [ADR-086](decisions/0086-admin-panel-on-the-nogat-kit.md)); on phones it becomes a bottom bar. The terrain profile is a mode of the map bar; „Instrukcja” belongs only to the top bar.
- **Left panel „Warstwy”** — overlays with an opacity slider, the group „Podkłady kartograficzne” (the overlay „Mapa zagrożenia powodziowego”, then the kit's base-map switcher) and one button that zooms to the extent of the layers that are on.
- **Centre** — the map with the mode bar Przeglądanie / Wybierz zlewnię / Profil terenu / Identyfikuj; the terrain profile opens in a bottom drawer over the map, the point card of „Identyfikuj” (`identify.js`, `point identify`, `GET /api/v1/point/identify`, §2.2.5a) in the top right corner of the map (a sheet at the bottom of the map on phones). The cursor coordinates (`coords.js`) sit in the bottom left corner, under the legends, in the system chosen there (WGS84, PL-1992 or PL-2000, kept in localStorage); screens without a hovering pointer do not show them.
- **„Wybierz zlewnię” and its two options** (`app.js`, `setClickMode`; [ADR-080](decisions/0080-network-delineation-at-control-points.md), note of 2026-11-11) — while the mode is on, the radio group „Co wyznaczyć” sits at the top of the map (`#select-tools`, placed and styled like the drawing tools of „Profil terenu”, `.map-tools`, also on phones): „Jedna zlewnia” (the default; the click mode `select`) or „Sieć zlewni” (the click mode `network`). The button of the mode is on for both; it returns to the option chosen last in the page (`state.selectTarget`, not kept across reloads). Switching the option keeps both the watershed and the network.
- **„Wybierz zlewnię” → „Sieć zlewni”** (`network.js`, [ADR-080](decisions/0080-network-delineation-at-control-points.md), [ADR-081](decisions/0081-network-preview-on-the-catchment-graph.md), §2.2.2b, §2.2.2c) — the first click places the closing section and every later click a point (at most 30), as draggable markers; a marker not yet in a preview shows the first free `P<n>` among the shown ids, which is also its handle in the request, so a problem names it as the map does, and after every preview each marker shows its node's id (`points[].node`: `J<n>` at a confluence, `P<n>` elsewhere). The closing section alone is a network: „Oblicz charakterystyki” needs no other point. 300 ms after every change of the points (added, removed, dropped) or of the threshold of „Linie spływu”, `network preview` (`POST /api/v1/network/preview`; `api.previewNetwork`, an `AbortController` cancels the request on its way and an answer to older points is dropped) moves the markers to their snapped cells and draws the preview: the elements by kind, dashed where the outline is approximate (a point inside its unit has a dashed marker with „≈”), the reaches, the junctions and the legend „Podgląd sieci”; the names are not sent and change no preview. While a preview is on its way, or when it failed, the network drawn before stays, faded; a failed preview shows its error under the buttons (`#network-error`) and marks the points it names, and an error of the composition disables the run. „Oblicz charakterystyki” runs `network delineate` as a job (`POST /api/v1/jobs`, §2.2.0c; cancelled when the characteristics are dropped) with the names and draws the closing section's boundary and the legend „Sieć zlewni”; the characteristics show while they answer the snapped places and the threshold, after any change of these the preview returns with the notice that they are outdated; that notice (with its own text) and a disabled hand-off also follow a renamed point, whose name the hand-off carries, until they are computed again or the points come back. The right panel serves the view of the option (`app.js`: `data-view="network"` on `#results-panel`, each view with its own loading state, error and bin): the closing section first, then the points by their ids, each with its name field and „w węźle sieci” when it was drawn to a node (`at_node`), the check of B5, the notices and the tree from the closing section upward (a node entered without a reach as „J4 → J1”; in the preview the area and the length, „—” for CN and slope); an element chosen in the tree or by its label on the map fills the parameter sections (without the hietogram and the hydrograph), a reach its own table, in the preview a short summary; `handoff.js` hands off the network. The watershed of „Jedna zlewnia” leaves the map in the option (`map.setWatershedShown`) and returns, with its sections, after it.
- **Right panel „Zlewnia”** — key values (tiles) and `<details>` sections: basic parameters, shape indices, relief, river network, land cover, HSG groups, hietogram, hydrograph. A watershed above 250 km² (`hydrograph_available` false) has no hietogram and hydrograph sections; the notice under the sections (`#hydrograph-limit`) gives that limit of SCS-CN and the watershed's area. Under the sections, `#hydrograph-notices` shows the `notices` of the envelope of the hydrograph shown, one notice each (`hydrograph.js`, E5b-06); a new watershed takes them away. The × of its head hides the panel and keeps the result on the map (the button „Zlewnia” of the map bar brings it back); the button with the bin („Wyczyść wynik”, disabled while the panel shows only its instruction) clears the result. Esc hides the panel as the × does and never clears the result.
- **(i) explanations** — `info.js` adds (i) markers in the sections Parametry podstawowe, Wskaźniki kształtu, Rzeźba terenu, Sieć rzeczna, Hietogram and Hydrogram, and in the option „Sieć zlewni” at the kinds of the network's elements and the rows of a reach; one shared panel opens on a click or a tap of the (i), or on Enter or Space when it has the focus, never on hover or focus (`aria-expanded` on the button), and closes with the same (i), Esc, a click or tap outside it or a move of the focus to another control. The 76 entries of `info-texts.js` keyed by an API field, a form control id or a kind of the network's elements (the other 11 belong to the options of the UH model, Tc method and Nash estimation selects) follow Nogat DEV-15.14: a definition of one or two sentences, a formula (built as MathML through the DOM, without libraries) with the list „gdzie:” of the variables and their units and the unit of the result, how to read the value (`reading`) and „Źródła:”, at most about 400 characters without the formula and the sources; 68 of them link their longer explanation, a section `o-<key>` of the guide's part „Objaśnienia wielkości i metod” (`/guide/#quantities-explained`, static MathML), with „Więcej w instrukcji” in a new tab. The applicability notes under Model UH, Metoda Tc and Estymacja Nash follow the choice (`summary`); Hydrolog's warnings of a computed hydrograph, a value outside the applicability range of its method or outside a range that awaits a published source, come as the `notices` of the hydrograph's envelope and stand under the sections (right panel, above).
- **Hietogram: AMC and rainfall source** — the field „Uwilgotnienie początkowe (AMC)” I / II / III (`amc` in the request, II by default); the balance shows the CN used with one decimal place and the AMC class. The switch „Źródło opadu” PMAXTP / Własna seria (`custom-rain.js`): „Czas trwania [min]” and „Krok czasowy [min]” build a table of steps with an editable depth [mm]; a column pasted from a spreadsheet fills the following rows; „Importuj CSV” takes 1 column (depth, at the current step) or 2 columns (time, depth; an even step sets the step and the duration); „Wczytaj z bieżącego hietogramu” copies the PMAXTP series. The series goes to `custom_precipitation`, and the PMAXTP hietogram is then skipped.
- **The providers' lines** (`attribution.js`, [ADR-083](decisions/0083-provider-attribution-in-every-product.md) and its amendment, [ADR-085](decisions/0085-gugik-and-soilgrids-lines-own-files-and-logs.md), Nogat DEV-20.5) — one strip for the view, the kit's `<nogat-sources id="view-sources">` in the foot of the view (`#view-foot`, across the map and both panels): 12 px in `--text-3`, the lines S, P, PS and PP that the shown data carry and the short forms GK and SK of G and SG (for PMAXTP: PS and PP, two rows at 1440 px; up to 860 px one line cut with an ellipsis and „więcej”, which unfolds it in place, Nogat ECO-080), and „Źródła i warunki”, a dialog with every line (PS, PP, M, G, SG), the terms (RK) and „Regulamin serwisu” on a public deployment; without lines it is not drawn. Its lines are the union of those of the hydrograph response while „Hietogram” or „Hydrogram” is laid out, of an own series while its table is (filled by „Wczytaj z bieżącego hietogramu”, it keeps the lines of the PMAXTP result it copied and goes out with `derived_from: "pmaxtp"` through edits, pastes and changes of its size, until „Wyczyść”, an imported CSV or a new watershed), of the delineated watershed and of the network, of the layers of Hydrograf's data that are on (the kinds of `layers` of `GET /api/v1/terms`) and of the point card; the terrain profile puts its lines (G of the NMT) under its PNG only. On phones the sheets stop above the foot of the view (`--view-foot-h`, `shell.js`), so the strip stays in sight. The welcome dialog shows the full lines and terms of `GET /api/v1/terms` under its text (the kit's `fillSources`), ending on a public deployment with „Regulamin serwisu”, the welcome window's link to the regulamin. The exports carry the lines of the response: „Hietogram CSV” the trailing columns `attribution` and `terms_notice` (one line per cell from the first row down; with fewer rows the last row holds the rest, joined by a line feed), „Hietogram JSON” and „Punkty PMAXTP (GeoJSON)” the fields of the same names (in the GeoJSON foreign members); without lines nothing is added. The hand-off file and copy are the API's document with its fields.
- **Hydrograph form** — a grid of two columns: „Model UH” | „Metoda Tc”, for Nash „Model UH” | „Estymacja Nash”; the applicability notes in even rows. Snyder computes its own lag from L and Lc, so for Snyder „Metoda Tc” stays in view, disabled, with the note „Snyder nie używa Tc: …” instead of its applicability note, the request carries no `tc_method`, C or N, and the result table leaves out the Tc that the API still reports. Before a request `hydrograph.js` checks the number fields in use against the limits of the API (α, β in (0, 20]; C (spływ) in (0, 1], required by FAA and never derived from the CN; N (opór) in [0.02, 0.8], required by Kerby and Kerby–Kirpich; Ct > 0; Cp in (0, 1]); an empty or zero field is an error, never replaced by a default. The message stands under the field (also a server `errors[]` message, placed by its JSON Pointer), the sections Hietogram and Hydrogram name the fields to fix, and the charts and tables of the earlier calculation are hidden until the form is valid again (also while the own rainfall series or the advanced mode is invalid).
- **Advanced mode** — `advanced.js` lets the user change the morphometry sent to `hydrograph generate` (a job of `POST /api/v1/jobs`, §2.2.3; the fast path `morphometry`), 16 fields: area, perimeter, length, elevations, mean slope, stream length and slope, the longest flow path, its slope and its equal-area slope (Lutz's Jg, [ADR-088](decisions/0088-lutz-jg-at-request-time-and-the-euler-ii-curve-scaled-by-the-areal-reduction-factor.md)), the overland segment's length and slope, `length_to_centroid_km`, CN. Precision of the fields: area 0.01 km², lengths and Lc 0.01 km (the overland segment 0.001 km), elevations 0.1 m, slopes 0.01 % (the equal-area slope 0.001 %), CN 0.1 (1–100); the area at most `area_limit_km2` of `hydrograph scenarios` (`GET /api/v1/hydrograph/scenarios`; 250 km², the API refuses more as it does for a delineated catchment). Changed fields are marked; one field or all of them can be restored („Przywróć dane z Hydrografa”); validation errors block the request; the result carries the message „Obliczono na zmienionych danych wejściowych”. Rainfall and AMC are set in the Hietogram section. While Snyder is chosen and the mode is off, the field Lc stands with Ct and Cp (`#snyder-lc-col`) and the request takes it, the other fields only in the mode; a catchment without Lc (none or 0) gets „Model Snydera wymaga Lc: podaj wartość.” at the field, and Snyder's request waits for the user's value.
- **CN** — the API returns the CN of the catchment (`morphometry.cn`, `land_cover_stats.weighted_cn`) to 0.1; the panel shows it with one decimal place.
- **Sewer layer** — the entry „Kanalizacja deszczowa” of the „Warstwy” panel appears only when `layers availability` (`GET /api/v1/layers/availability`) returns `sewer: true`; without data no `/api/tiles/sewer` tiles are requested.
- **Panel width** — handles between the panels (left 260–560 px, right 340–720 px), kept in `localStorage`; the panels can be closed.
- **Phone (≤ 860 px)** — a full-screen map, a bottom bar (Mapa, Logowanie and, on a public deployment, the small „Regulamin”) instead of the rail, with the top-bar guide/feedback/theme icons still accessible, and panels as sheets that slide up from the bottom (a handle at the top hides them too). The map bar has two rows: „Warstwy” and „Zlewnia” („Sieć” in the option „Sieć zlewni”), then the four modes across the full width (labels may wrap), so nothing lies off a 375 px screen; the options of „Wybierz zlewnię” span the top of the map.

`/guide/` uses the same shell (`chrome.css`) and the switch `theme-switch.js`; the admin page `/admin/` is Nogat's `<nogat-admin>` alone, which follows the stored theme through `theme-init.js` ([ADR-086](decisions/0086-admin-panel-on-the-nogat-kit.md)) and calls the admin API it names, `api="../api/v1/admin/"` ([ADR-091](decisions/0091-api-v1-command-catalog-envelopes-and-jobs.md)). The form „Zgłoś uwagę” is a native `<dialog>` with the text only: under it „Nie wpisuj danych osobowych.” and, with an operator, „Jeśli chcesz odpowiedzi, napisz na <e-mail>”; `feedback.js` sends the view's context with the text. With `GET /api/v1/terms` giving an address, `terms.js` shows the link „Regulamin” (`#terms-link`, new tab) as a small, muted last item of the rail (on phones the last item of the bottom bar) and under the guide's table of contents, and gives the app menu its `terms` attribute, which ends its list with „Regulamin”; no view has a footer or the statement of the service, which opens § 3 of the regulamin ([ADR-084](decisions/0084-public-service-terms-limit-and-statistics.md), amendment of 2026-11-14).

#### 4.2.1 Map (MapLibre GL JS)

The map is MapLibre GL JS 6.14.0 (`vendor/maplibre-gl-6.14.0/`, [ADR-092](decisions/0092-the-map-on-maplibre-gl-js.md)). `map.js` is the one module of the main page that touches it: it loads the ES module by `import()` from its IIFE, so the map comes after the page's scripts, and `Hydrograf.map.init` returns `Hydrograf.map.ready`, which resolves to true once the map is drawn and to false without one (it never rejects); `layers.js`, `network.js`, `identify.js` and `depressions.js` wait for it and ask `Hydrograf.map` for what they show (overlays by id: shown, opacity, extent, filter, tiles; points, labels, controls, the view). A new threshold of the streams fires `hydrograf:streams` on `window` (`identify.js` and `network.js` ask again).

- **The map** — an empty style whose `background` is `--surface-2`, centre 19.5° E 51.9° N, zoom 6 until the data's extent is known, at most 21; no rotation or pitch (`dragRotate`, `pitchWithRotate`, `touchPitch` off, `maxPitch` 0, rotation off for touch and keys); `NavigationControl` without compass at the bottom right, its buttons „Przybliż” and „Oddal” drawn as `+` and `−` in the theme's colours; MapLibre's credit control, compact (folded behind „i” at the first drag) up to 860 px; `resize` on the shell's `hydrograf:layout`. MapLibre's world is 512 px wide: **a zoom number is one less than Leaflet's for the same scale**. The wheel and a pinch zoom by fractions of a level, with MapLibre's own handler.
- **Without WebGL 2** (6.14.0 asks for `webgl2` only and throws `GPUInitializationError`) the map's area says „Mapa wymaga przeglądarki z WebGL 2.” (`.map-unavailable`), `ready` resolves to false, and the panels work without a map; the admin dialog says „Mapa wymaga przeglądarki z WebGL 2. Wpisz granice obszaru w pola formularza.” in place of its map. Another failure to load the module says „Nie udało się wczytać mapy. Odśwież stronę.”.
- **The order of the layers** — empty `background` layers name the slots of the groups, from the bottom up: `basemap` (the kit's base map), `dem`, `hazard` (MZP), `landcover`, `streams`, `preview` (the delineation's preview), `overlays` (BDOT10k lakes, soil groups, BDOT10k streams, depressions, sewer), `watershed` (boundary, main channel, longest and divide flow paths, outlet), `network`, `drawing` (the profile's line and vertices, the profile's marker, identify's marker). A layer goes in under its group's slot, in the order of `OVERLAY_ORDER` within the group. The network's points and labels are DOM `Marker`s over the canvas, the labels under the points.
- **An overlay** is the sources and style layers shown under one id, shown or hidden as one; its opacity (the layers panel's slider) multiplies the opacities of its paint (`fill-`, `line-`, `circle-`, `circle-stroke-`, `raster-opacity`), and its paint is a function of the tokens, read again after a change of theme. Hydrograf's path styles (colour, weight, opacity, fill, `dashArray` in pixels) stay the description the legends' swatches read; `pathPaint` turns them into paint properties (a dash pattern in line widths).
- **Vector tiles** — the streams, the land cover (from zoom 7) and the sewer (from zoom 9) are `vector` sources of 512 px, so a tile is asked one level lower than a 256-px map asked at the same scale and each layer appears at the scale it did: `scripts/generate_tiles.py` writes the pre-generated streams from level 7 (1000 m² from 13) and `tiles_metadata.json` gives the streams' first zoom and bounds; the sewer's endpoint answers from level 9 (SEC-013). The streams' `line-color` and `line-width` interpolate over `log10` of `upstream_area_km2` from −4 to 1.3 between the ramp's ends of the tokens; the land cover's `fill-color` and the sewer's colours `match` their category or node type. A threshold switch makes the streams' overlay anew with the shown state and opacity it had (MapLibre drops a vector source's new tiles of `setTiles` when a layer of the source changes before they load).
- **Raster and images** — the DEM's tiles a `raster` source of 256 px with the levels of `dem_tiles.json`, its layer from one zoom below the first level; the DEM's single PNG and the depressions' PNG `image` sources over their four corners, whose credit is set on the source once it is added (the style's image source takes no `attribution`). A tile that does not load leaves the map as it is (`map.on('error')` logs only errors of no source or tile).
- **Pointer** — `map.on('click')` routes by `lngLat`; a click that began on a marker's element (`.maplibregl-marker`) stays the marker's. Hover over the streams, the outlet and the junctions: `queryRenderedFeatures` on `mousemove`, one `Popup` without a close button styled as the old tooltips. The network's points are draggable markers that pan the map while dragged within 20 px of its edge. The profile is drawn on a GeoJSON source: a click adds a vertex, a double click or a tap within 20 px of the last vertex ends it, Esc cancels, Backspace undoes, three buttons on a phone, double-click zoom off meanwhile.
- **The credit** of the map's sources is MapLibre's credit control; once no credited source is left the control hides, and the kit's `maplibreBasemap` and `removeMaplibreBasemap` empty its words, so a failed or removed base map's credit does not stay in it.

Base maps (`layers.js`, Nogat DEV-15.15, [ADR-089](decisions/0089-shared-base-maps-from-the-nogat-kit.md)): the kit's `<nogat-basemaps>` at the end of the group „Podkłady kartograficzne” lists the entries of `GET /api/v1/basemaps` (§2.2.1c) and „bez podkładu”: by default **OpenFreeMap szary** (vector, the kit's grey style over the TileJSON `https://tiles.openfreemap.org/planet`, names `name:pl` first, colours from the tokens, repainted at a change of theme through `Hydrograf.map.onThemeChange`; glyphs Noto Sans 2.0 from `vendor/openmaptiles-fonts-2.0/`; nothing else from OpenFreeMap), **OSM GUGiK szary (tylko Polska)** (raster, greyed by the kit) and **Ortofotomapa GUGiK** (`gugik-ortho`: GUGiK's orthophoto WMTS `https://mapy.geoportal.gov.pl/wss/service/PZGIK/ORTO/WMTS/StandardResolution`, KVP, layer `ORTOFOTOMAPA`, JPEG, matrix set `EPSG:3857` levels 0–19), both GUGiK entries bounded by Poland's box 13.8–24.4° E, 48.8–55.0° N so that no tile is asked outside it. `map.js` draws the chosen entry in the `basemap` slot with the kit's `maplibreBasemap` (through `js/nogat.js`) and takes it off with `removeMaplibreBasemap`. The browser keeps the choice (`localStorage` `nogat-basemap`); the map opens on it while it is offered, else on the first default entry of the catalogue. A provider that does not answer (its TileJSON or first tiles) is taken off the map, marked „Podkład nie odpowiada” in the list and said at the top left of the map (`#basemap-notice`: „Podkład nie odpowiada: <label>. Wybierz inny podkład w panelu „Warstwy”.”) until the next choice; nothing switches by itself. The credit is the catalogue's Polish line in MapLibre's credit control (12 px, `--text-3`; up to 860 px folded behind „i” at the first drag, `nogat-basemaps.css`), never in the strip.

**Flood hazard map (MZP)** — an overlay in the group „Podkłady kartograficzne”, above the list of basemaps: a checkbox independent of the basemap choice (off by default), opacity 80 %, and while it is on, the field „Prawdopodobieństwo powodzi” (0,2 % — raz na 500 lat, 1 % — raz na 100 lat (the default), 10 % — raz na 10 lat), a hint about the scale and a legend in the lower left corner of the map. Source: the WMS 1.3.0 services (ArcGIS Server) of Państwowe Gospodarstwo Wodne Wody Polskie (KZGW, ISOK) with the water depth of the MZP of the 2020 update, for river floods:

| Probability | Service (`https://wody.isok.gov.pl/gpservices/KZGW/<service>/MapServer/WMSServer`) | Layer |
|---|---|---|
| 0.2 % (once in 500 years) | `MZP20_Glebokosc_NiskiePrawdopodPowodzi` | `16` |
| 1 % (once in 100 years) | `MZP20_Glebokosc_SredniePrawdopodPowodzi` | `16` |
| 10 % (once in 10 years) | `MZP20_Glebokosc_WysokiePrawdopodPowodzi` | `1` |

- A `raster` source of 512 px whose tiles are the service's GetMap 1.3.0 in EPSG:3857 with `BBOX={bbox-epsg-3857}`, PNG with transparency (three times fewer requests than 256 px at the same resolution); a change of the probability gives the same source the new tiles (`setTiles`), so the on state and the opacity stay. The marine layers of these services (layer `1` for 1 % and 0.2 %) and the other MZP scenarios are not shown. The ArcGIS layer numbers can change when the services are republished; then `MZP_SCENARIOS` in `layers.js` must be corrected.
- The services draw the depths only at the scale 1:50 000 and larger (`MaxScaleDenominator` 47 247 at a pixel of 0.28 mm): the layer is drawn from zoom 13 (1:34 124 at a whole level) and asks nothing farther out, while the panel and the legend show „Przybliż mapę…”; a layer's first zoom never holds the map's zoom. The source takes the whole level at or below the zoom (`roundZoom` off), as a vector source does, so a zoom in asks the slow service only for the view the map ends at, never for the larger ones on the way.
- The slot `hazard`: above the base map and the DEM, below the land cover and the other layers of Hydrograf. The DEM at its default opacity of 70 % does not dim the MZP.
- The legend uses the depth classes of the services (GetLegendGraphic: h ≤ 0.5 · 0.5 < h ≤ 2.0 · 2.0 < h ≤ 4.0 · h > 4.0 m) in the colours the services draw (`#cfe8fa`, `#a7caf7`, `#7face3`, `#7f98b9`, checked with GetFeatureInfo); the GetLegendGraphic image (96 × 72 px on white) is not used because it does not fit the dark theme.
- Attribution: „MZP © Wody Polskie / ISOK (CC BY 4.0)” with links to the Hydroportal and the licence; the CC BY 4.0 licence follows the dataset „Mapa zagrożenia powodziowego (MZP)” on dane.gov.pl (provider: Krajowy Zarząd Gospodarki Wodnej). The ArcGIS REST/WMTS services of these maps return 401; only the WMS is public. Response times vary: usually 0.4–2 s per image, sometimes single images take 10–30 s.

```javascript
// map.js, init (abridged): no base map here; layers.js asks map.js to draw the one the
// kit's <nogat-basemaps> shows, through the kit's maplibreBasemap (ADR-089, ADR-092)
import(absolute(LIBRARY)).then(function (library) {
    maplibregl = library;
    var created;
    try {
        created = create(container);   // new maplibregl.Map: no rotation or pitch
    } catch (error) {
        unavailable(container, error instanceof library.GPUInitializationError ? NO_WEBGL : NO_MAP, error);
        return;                          // ready resolves to false
    }
    created.once('load', function () {
        map = created;
        configure();                     // controls, click routing, the DEM
        resolveReady(true);
    });
});

map.on('click', function (e) {
    if (onMarker(e)) return;             // a marker's click stays the marker's
    if (drawMode) {                      // drawing mode: add vertex
        addDrawVertex(e.lngLat);
        return;
    }
    if (clickCallback) clickCallback(e.lngLat.lat, e.lngLat.lng);
});
```

`app.js` routes the click by `state.clickMode`: `browse`, `select`, `network`, `profile` or `identify`.

**What the map draws, for the browser tests** (`tests/e2e`): `Hydrograf.map.describe()` returns the view (`center` and `bounds` in degrees, `scale`: metres of EPSG:3857 per CSS pixel over the standard pixel of 0.28 mm, as a WMS computes it), the overlays on the map from the bottom up with their opacity as a whole (`dem`, `hazard`, `landcover`, `result:<id>`, `streams`, `preview`, `bdot-lakes`, `hsg`, `bdot-streams`, `depressions`, `sewer`, `watershed`, `main-channel`, `longest-flow-path`, `divide-flow-path`, `outlet`, `network`, `draw`, `profile-line`, `profile-marker`, `identify-marker`; the place of a one-point overlay) and the network's points. An overlay is listed while it is shown and the view's zoom lies within its layers' range; the order is the style's. The tests read the map only through it, the panels and the requests, and a scale, never a zoom number, so the tests held unchanged when the map moved to MapLibre.

#### 4.2.2 API Client
```javascript
// api.js (abridged): same-origin URLs under /api/v1 through nginx; Accept-Language: pl for
// Polish problems; a command resolves to its envelope hydrograf-result/1
function apiFetch(url, options) {
    var opts = Object.assign({}, options);
    var headers = new Headers(opts.headers || {});
    if (!headers.has('Accept-Language')) headers.set('Accept-Language', 'pl');
    opts.headers = headers;
    return fetch(url, opts);
}

async function delineateWatershed(lat, lng, threshold) {
    var key = _cacheKey('dw', lat, lng, threshold || 0);
    var cached = _cacheGet(key);
    if (cached) return cached;

    const params = new URLSearchParams({ latitude: lat, longitude: lng });
    if (threshold) params.set('threshold_m2', threshold);
    params.set('include_hypsometric_curve', 'true');
    const response = await apiFetch('/api/v1/watershed/delineate?' + params.toString());

    if (!response.ok) await handleError(response);
    var envelope = await response.json();
    _cacheSet(key, envelope);
    return envelope;
}

// A long command runs as a job (nogat-job/1): asked for after JOB_FIRST_POLL_MS (300),
// then every JOB_POLL_MS (1000)
async function runJob(command, options, signal) {
    var url = null;
    try {
        if (signal && signal.aborted) throw abortError();
        const started = await apiFetch('/api/v1/jobs', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ command: command, options: options }),
        });
        if (!started.ok) await handleError(started);
        var job = await started.json();
        url = '/api/v1/jobs/' + job.id;
        var wait = JOB_FIRST_POLL_MS;
        while (job.state === 'queued' || job.state === 'running') {
            await pause(wait, signal);
            wait = JOB_POLL_MS;
            const polled = await apiFetch(url, { signal: signal, cache: 'no-store' });
            if (!polled.ok) await handleError(polled);
            job = await polled.json();
        }
        const answer = await apiFetch(url + '/result', { signal: signal });
        if (!answer.ok) await handleError(answer);
        var envelope = await answer.json();
        if (envelope.status === 'cancelled') throw abortError();
        return envelope;
    } catch (err) {
        if (!signal || !signal.aborted) throw err;
        if (url) apiFetch(url + '/cancel', { method: 'POST' }).catch(function () {});
        throw abortError();
    }
}
```

`handleError` throws an `Error` with the problem's Polish text (§2.2), its `status` and the `problem` document. `window.Hydrograf.api` holds `getTerrainProfile`, `generateHydrograph`, `getScenarios`, `getLayers`, `getThresholds`, `getBasemaps`, `delineateWatershed`, `previewWatershed`, `delineateNetwork`, `previewNetwork`, `identifyPoint`, `submitFeedback`, `countDownload` and `saveFile`. The functions of a command resolve to its envelope (§2.2.0), whose `result` and `notices` the caller reads; `getBasemaps`, `submitFeedback` and `countDownload` call routes outside the catalog. `generateHydrograph` and `delineateNetwork` are `runJob('hydrograph generate', …)` and `runJob('network delineate', …)` (§2.2.0c): an aborted signal cancels the job (`POST /api/v1/jobs/<id>/cancel`, best effort) and rejects with an `AbortError`, as a job that ended cancelled does, so that `hydrograph.js` and `network.js` cancel a job whose watershed or points were replaced or cleared and it stops counting against the client's two jobs. The profile, the watershed and the point are cached for 5 minutes.

#### 4.2.3 Hydrograph Chart

All charts (`charts.js`) take their colours, font and font size from the tokens (`getComputedStyle`) and repaint in place when the theme changes (`data-theme` or the system scheme). The hietogram is a line chart like the hydrograph; land cover and HSG groups are horizontal stacked bars. The hydrograph:

```javascript
// charts.js (abridged)
function renderHydrographChart(canvasId, times, discharge) {
    var canvas = document.getElementById(canvasId);
    if (!canvas || typeof Chart === 'undefined' || !times.length) return;

    var chart = charts[canvasId];
    if (chart) {
        chart.data.datasets[0].data = toPoints(times, discharge);
        chart.update();
        return;
    }

    lineLegend(canvas, ['Przepływ Q']);
    createChart(canvas, {
        type: 'line',
        data: { datasets: [
            seriesDataset('Q [m³/s]', toPoints(times, discharge), 1),
        ] },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            animation: { duration: 400, easing: 'easeInOutQuart' },
            interaction: { intersect: false, mode: 'index' },
            plugins: { legend: { display: false } },
            scales: timeScales('Q [m³/s]'),
        },
        plugins: [peakPlugin(0, function (x, y) {
            return 'Qmax ' + y.toFixed(2) + ' m³/s · ' + x + ' min';
        })],
    }, function (target, c) {
        var ds = target.data.datasets[0];
        ds.borderColor = c.info;
        ds.backgroundColor = alpha(c.info, 0.18);
    });
}
```

---

### 4.3 State Management

**The state of the main page in `app.js` (abridged):**
```javascript
var state = {
    currentWatershed: null,
    // A selection that found a stream but no watershed (displayStreamInfo)
    currentStream: null,
    clickLat: null,
    clickLng: null,
    // 'browse', 'profile', 'identify' or one of the two of „Wybierz zlewnię”:
    // 'select' („Jedna zlewnia”) and 'network' („Sieć zlewni”)
    clickMode: 'browse',
    // The option of „Wybierz zlewnię” chosen last in this page ('select' or
    // 'network'); the mode returns to it
    selectTarget: 'select',
    // Number of the latest watershed selection; answers to older ones are dropped
    selection: 0,
    // What the panel and the map serve: 'watershed' or 'network' (js/network.js)
    view: 'watershed',
    // The parameter sections show the watershed (false after a network element)
    sectionsShowWatershed: true,
};
```

Each module keeps its own state in its closure; `js/network.js` that of the network.

---

## 5. Deployment Architecture

### 5.1 Docker Compose Stack

```yaml
# docker-compose.yml
services:
  db:
    image: postgis/postgis:16-3.4
    container_name: ${HYDROGRAF_CONTAINER_PREFIX:-hydro}_db
    environment:
      POSTGRES_DB: ${POSTGRES_DB:-hydro_db}
      POSTGRES_USER: ${POSTGRES_USER:-hydro_user}
      # The password is never in this file (Nogat DEV-13.1): POSTGRES_PASSWORD of .env
      # in development (docker-compose.override.yml), the secret db_password in
      # production (docker-compose.prod.yml)
      POSTGIS_GDAL_ENABLED_DRIVERS: ENABLE_ALL
    volumes:
      - postgres_data:/var/lib/postgresql/data
      - ./docker/init_scripts:/docker-entrypoint-initdb.d:ro
    # What a container prints names no request (Nogat DEV-12.7): a size cap suffices
    logging:
      driver: local
      options:
        max-size: "1m"
        max-file: "3"
    restart: unless-stopped
    deploy:
      resources:
        limits:
          memory: 2G
          cpus: "2.0"
    shm_size: 256m
    security_opt:
      - no-new-privileges:true
    cap_drop:
      - ALL
    cap_add:
      - CHOWN
      - SETUID
      - SETGID
      - FOWNER
      - DAC_READ_SEARCH
    command: >
      postgres
        -c shared_buffers=512MB
        -c work_mem=16MB
        -c maintenance_work_mem=256MB
        -c effective_cache_size=1536MB
        -c random_page_cost=1.1
        -c jit=off
        -c statement_timeout=120000
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U ${POSTGRES_USER:-hydro_user} -d ${POSTGRES_DB:-hydro_db}"]
      interval: 10s
      timeout: 5s
      retries: 5

  api:
    build:
      context: ./backend
      dockerfile: Dockerfile
    container_name: ${HYDROGRAF_CONTAINER_PREFIX:-hydro}_api
    environment:
      # The database of the db service; its password as the db's, from
      # docker-compose.override.yml or docker-compose.prod.yml
      POSTGRES_HOST: db
      POSTGRES_DB: ${POSTGRES_DB:-hydro_db}
      POSTGRES_USER: ${POSTGRES_USER:-hydro_user}
      LOG_LEVEL: ${LOG_LEVEL:-INFO}
      DEM_DIR: ${DEM_DIR:-/data/nmt}
      # The admin key (ADR-086). A deployment keeps it in one host file,
      # ADMIN_API_KEY_HOST_FILE of .env (~/.config/nogat/keys/hydrograf-admin.key, mode
      # 0640, group HYDROGRAF_SECRETS_GID), mounted below; given, the API reads it.
      # ADMIN_API_KEY is for development only and wins over the file when set.
      ADMIN_API_KEY: ${ADMIN_API_KEY:-}
      ADMIN_API_KEY_FILE: ${ADMIN_API_KEY_HOST_FILE:+/run/secrets/admin_api_key}
      # The ecosystem's GUIs for the menu „Aplikacje” (ADR-082); empty, the table
      # `gui` of nogat.toml, and without it no menu
      HYDROGRAF_GUI: ${HYDROGRAF_GUI:-}
      # The deployment's nogat.toml, mounted below: with `[nogat.operator]` Hydrograf
      # is a public service with its regulamin (ADR-084)
      NOGAT_CONFIG: /config/nogat.toml
      # Requests per client address and window [s] (DEV-15.9, ADR-084)
      HYDROGRAF_REQUEST_LIMIT: ${HYDROGRAF_REQUEST_LIMIT:-300}
      HYDROGRAF_REQUEST_WINDOW: ${HYDROGRAF_REQUEST_WINDOW:-60}
      # The API's logs are /state/hydrograf/logs, mounted below (Nogat DEV-12.6)
      NOGAT_STATE_DIR: /state
      NUMBA_CACHE_DIR: /tmp/numba_cache
      # GDAL's block cache [MB]: a network reads up to 1.4 GB of rasters once
      # (ADR-080), which the default cache (5 % of the RAM) would keep a second time
      GDAL_CACHEMAX: "64"
    logging:
      driver: local
      options:
        max-size: "1m"
        max-file: "3"
    depends_on:
      db:
        condition: service_healthy
    dns:
      - 1.1.1.1
      - 9.9.9.9
    restart: unless-stopped
    deploy:
      resources:
        limits:
          memory: 8G
          cpus: "2.0"
    # The container's user (UID 999) joins the group of the admin key file (mode 0640):
    # HYDROGRAF_SECRETS_GID, the file's numeric group on the host; default the user's own
    group_add:
      - "${HYDROGRAF_SECRETS_GID:-999}"
    volumes:
      - ${HYDROGRAF_CACHE_PATH:-./cache}:/cache
      # The daily statistics are <data_dir>/hydrograf/stats.jsonl here (DEV-15.11)
      - ${HYDROGRAF_DATA_PATH:-./data}:/data
      # The front end, read-only: the start page the API fills (api/endpoints/site.py,
      # ADR-094) and the kit's regulamin template (core/terms.py); the instance's data
      # and tiles inside it, at their tracked mountpoints, as nginx's
      - ./frontend:/frontend:ro
      - ${HYDROGRAF_FRONTEND_DATA_PATH:-./frontend/data}:/frontend/data
      - ${HYDROGRAF_FRONTEND_TILES_PATH:-./frontend/tiles}:/frontend/tiles
      # The deployment's nogat.toml (NOGAT_CONFIG of .env; none: an empty file, no
      # regulamin)
      - ${NOGAT_CONFIG:-/dev/null}:/config/nogat.toml:ro
      # The deployment's admin key file (ADMIN_API_KEY_HOST_FILE of .env; none: an empty
      # file, which ADMIN_API_KEY_FILE then does not name)
      - ${ADMIN_API_KEY_HOST_FILE:-/dev/null}:/run/secrets/admin_api_key:ro
      # The access, application and lifecycle logs, deleted by the API after 14 days
      # (Nogat DEV-12.6): <state_dir>/hydrograf of the host, writable by UID 999 like
      # data/ (the default ./state/hydrograf too)
      - ${NOGAT_STATE_DIR:-./state}/hydrograf:/state/hydrograf
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 30s
    security_opt:
      - no-new-privileges:true
    cap_drop:
      - ALL
    read_only: true
    tmpfs:
      - /tmp:size=2G  # BDOT10k downloads need ~1-2G temp space during bootstrap

  nginx:
    image: nginx:alpine
    container_name: ${HYDROGRAF_CONTAINER_PREFIX:-hydro}_nginx
    ports:
      - "127.0.0.1:${HYDROGRAF_PORT:-8080}:80"
    volumes:
      - ./frontend:/usr/share/nginx/html:ro
      # The same directories as the API's, so an instance with its own data paths serves them.
      - ${HYDROGRAF_FRONTEND_DATA_PATH:-./frontend/data}:/usr/share/nginx/html/data:ro
      - ${HYDROGRAF_FRONTEND_TILES_PATH:-./frontend/tiles}:/usr/share/nginx/html/tiles:ro
      - ./docker/nginx.conf:/etc/nginx/nginx.conf:ro
    depends_on:
      api:
        condition: service_healthy
    restart: unless-stopped
    logging:
      driver: local
      options:
        max-size: "1m"
        max-file: "3"
    security_opt:
      - no-new-privileges:true
    cap_drop:
      - ALL
    cap_add:
      - NET_BIND_SERVICE
      - CHOWN           # nginx needs to chown cache dirs
      - SETUID          # master forks workers as nginx user
      - SETGID
    read_only: true
    tmpfs:
      - /tmp:size=10M
      - /var/cache/nginx:size=50M
      - /var/run:size=1M

# The volume and the default network carry the compose project's name (`-p`), never a fixed
# one, so every instance has its own.
volumes:
  postgres_data:
```

---

### 5.1.1 Containerization — Multi-stage and override (ADR-035)

**Multi-stage Dockerfile** (`backend/Dockerfile`):
- **Stage 1 (builder):** installs the dependencies from `uv.lock` (`uv sync --locked --no-dev`; gcc and git for the dependencies from GitHub), then the GDAL binding that matches the system library (outside the lock)
- **Stage 2 (runtime):** copies the installed packages from the builder; the production image has no gcc/git

**`entrypoint.sh`:**
- Only when the container is given a database (`POSTGRES_HOST`, which Docker Compose sets, or `DATABASE_URL`): wait-for-db — `pg_isready` against `${POSTGRES_HOST:-db}:${POSTGRES_PORT:-5432}` every 2 s until the database answers (no limit) — and the Alembic migrations (`alembic upgrade head`, with the URL of `core.config`); a one-off script with plain `docker run` and no database starts at once
- Exec into the main process (uvicorn, or the one-off script)

**Override pattern (dev/prod):**
- `docker-compose.yml` — base file (db + api + nginx), without `--reload`, without a code bind mount
- `docker-compose.override.yml` — loaded automatically in dev: bind mount `./backend:/app`, `--reload`, and the throwaway database password of `.env` (`POSTGRES_PASSWORD`) for the db and the API
- `docker-compose.prod.yml` — production override: one uvicorn process (the request limit and the daily totals live in its memory, [ADR-084](decisions/0084-public-service-terms-limit-and-statistics.md)), `LOG_LEVEL=WARNING`, without `--reload`; the database password only from the secret `db_password` (`SECRETS_DIR/db_password.txt`), which the db and the API read through `POSTGRES_PASSWORD_FILE`, so that no container's environment holds it
- uvicorn always runs with `--no-access-log --log-level warning` (its access log would name the client); `api.main` writes the logs (§7.1)
- Every container logs with Docker's `local` driver, at most 3 files of 1 MiB (Nogat DEV-12.7)

**Healthcheck API:**
- Container `api`: healthcheck `python -c "urllib.request.urlopen('http://localhost:8000/health')"` (30 s interval)
- Container `nginx`: `depends_on: api: condition: service_healthy`

**Running:**
- Dev: `docker compose up` (loads override.yml automatically)
- Prod: `docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d`

---

### 5.2 Nginx Configuration

```nginx
# docker/nginx.conf
events {
    worker_connections 1024;
}

http {
    include /etc/nginx/mime.types;
    # MapLibre's ES module and its worker (frontend/vendor/maplibre-gl-6.14.0/), which
    # mime.types does not name: a module script needs a JavaScript type
    types { application/javascript mjs; }
    default_type application/octet-stream;

    # No log here (Nogat DEV-12.8, ECO-066; ADR-084): the API writes the access log of
    # the pages, the API calls and the failed tiles without the client (api/main.py),
    # and nginx would name the client in every error of a request, at every level,
    # `crit` included. Static files need no log. The client's address reaches the API
    # only in X-Forwarded-For, which nginx appends to and never logs.
    access_log off;
    error_log /dev/null;

    # Gzip
    gzip on;
    gzip_types text/plain text/css application/json application/geo+json application/javascript text/xml application/xml application/x-protobuf;

    # No limit here: the API limits pages and routes per client address and counts them
    # (api/traffic.py, DEV-15.9, DEV-15.11). Every proxied location sends X-Forwarded-For
    # with nginx's peer appended ($proxy_add_x_forwarded_for, Nogat AGI-6.9, ADR-091):
    # behind the Cloudflare Tunnel or Latarnik that peer is the proxy on the host, which
    # put the client's address before it, and the API takes the right-most address that
    # is no loopback or private hop. Run alone, the peer is the client itself.

    # Docker's DNS, asked again every 10 s: a rebuilt api container gets a new
    # address, which `resolve` follows without a reload (open-source nginx >= 1.27.3;
    # `nginx:alpine` is not pinned below it). Without it nginx keeps the address of
    # its start and answers 502 after `docker compose up -d api`.
    resolver 127.0.0.11 valid=10s ipv6=off;

    upstream api_backend {
        zone api_backend 64k;
        server api:8000 resolve;
    }

    server {
        listen 80;
        server_name localhost;

        # nginx w kontenerze nasluchuje na porcie 80 i nie zna zewnetrznego
        # portu z mapowania Dockera (np. 8080:80 w docker-compose.yml). Przy
        # domyslnym absolute_redirect on wszystkie przekierowania (np. redirect
        # katalogowy /data -> /data/) budowalyby bezwzgledny URL z $host
        # i portem nasluchu (80), gubiac faktyczny port klienta — dzialalo to
        # przypadkiem za tunelem Cloudflare, bo tam 443 jest portem domyslnym
        # dla https i znika z adresu, ale psulo sie na LAN z jawnym portem
        # 8080. Wzgledny Location (bez hosta/portu) dziala poprawnie zawsze,
        # bo przegladarka doklei biezacy origin sama.
        absolute_redirect off;

        # Security headers. img-src and connect-src name the origins of the kit's base
        # maps (frontend/nogat/nogat-basemaps.json, Nogat DEV-15.15, ADR-089; compared with
        # it by tests/contract/test_nginx_csp.py) and of the flood hazard map's WMS, whose
        # tiles MapLibre fetches; the setting `basemaps` narrows the switcher, not these
        # lines. A deployment's copy or own base map (`basemap_mirrors`, `basemap_extra`)
        # needs its origin in the deployment's own copy of this file. worker-src 'self' is
        # MapLibre's worker, a file of vendor/ (ADR-092).
        add_header X-Content-Type-Options "nosniff" always;
        add_header X-Frame-Options "DENY" always;
        add_header Referrer-Policy "strict-origin-when-cross-origin" always;
        add_header Content-Security-Policy "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob: https://tiles.openfreemap.org https://mapy.geoportal.gov.pl https://wody.isok.gov.pl; font-src 'self'; connect-src 'self' https://tiles.openfreemap.org https://mapy.geoportal.gov.pl https://wody.isok.gov.pl; worker-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'" always;
        # HSTS only meaningful over HTTPS — see nginx-ssl.conf.template for TLS config

        # Tile proxy, the one path below /api/ outside the API /api/v1 (ADR-091; ^~
        # prevents the regex .pbf match of the data files below)
        location ^~ /api/tiles/ {
            proxy_pass http://api_backend/api/tiles/;
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;

            proxy_read_timeout 15s;
        }

        # Admin panel (Nogat DEV-15.13, ADR-086): the page at /admin/, its own files below
        # it and the admin API under /api/v1/admin/ are the only admin paths, so Cloudflare
        # Access protects exactly /admin, /admin/* and /api/v1/admin/*. Every answer of the
        # panel is no-store; the API sets it on its own answers.
        location = /admin {
            return 308 /admin/;
        }
        # The page passes through the API, which limits it without counting it and names
        # its file (/_site/admin/ below); without the API there is no panel to fall back to
        location = /admin/index.html {
            proxy_pass http://api_backend;
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_read_timeout 30s;
        }
        # The page's file under CSP 'self', but img-src and connect-src admit the area
        # map's base map, the first raster entry of the kit's catalogue (GUGiK's grey
        # OpenStreetMap, Nogat DEV-15.13, DEV-15.15), whose tiles MapLibre fetches, and
        # worker-src 'self' is MapLibre's worker; its Cache-Control: no-store comes with the
        # API's answer. add_header here replaces the server's, so its other security
        # headers are repeated.
        location ^~ /_site/admin/ {
            internal;
            alias /usr/share/nginx/html/admin/;
            add_header X-Content-Type-Options "nosniff" always;
            add_header X-Frame-Options "DENY" always;
            add_header Referrer-Policy "strict-origin-when-cross-origin" always;
            add_header Content-Security-Policy "default-src 'self'; img-src 'self' https://mapy.geoportal.gov.pl; connect-src 'self' https://mapy.geoportal.gov.pl; worker-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'" always;
        }
        # The page's own scripts and styles (before the general rule of the static files)
        location ~ ^/admin/.+\.(css|js)$ {
            root /usr/share/nginx/html;
            add_header Cache-Control "no-store" always;
            add_header X-Content-Type-Options "nosniff" always;
        }

        # The guide's former folder (Nogat DEV-2.6, ADR-093): /instrukcja, every page and
        # file below it, answers 308 with the same path below /guide/ and the same query;
        # the browser keeps the fragment, which js/guide.js maps to the guide's current
        # anchor. The path is captured without white space, so no line break reaches the
        # header. Before the other regular expressions, which would take its .html and
        # .css first.
        location ~ ^/instrukcja(?:/(\S*))?$ {
            return 308 /guide/$1$is_args$args;
        }

        # Own code and styles. Pages reference them as `?v=<content hash>`
        # (scripts/bump_asset_versions.py), so a changed file gets a new URL
        # and bypasses browser and Cloudflare caches regardless of this TTL; MapLibre's
        # module and worker (.mjs) carry its version in their directory.
        location ~* \.(css|js|mjs|ico|svg)$ {
            root /usr/share/nginx/html;
            expires 1h;
            add_header Cache-Control "public, must-revalidate";
            add_header X-Content-Type-Options "nosniff" always;
        }

        # HTML pages (/ and /guide/ reach this via `index` of the static files below)
        # pass through the API, which limits and counts them (ADR-084): it answers with
        # X-Accel-Redirect to the page's file under /_site/, with the filled regulamin,
        # or with 429; a page it does not know is 404. While the API is down or
        # starting, nginx sends the page's file itself.
        location ~* \.html$ {
            proxy_pass http://api_backend;
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_read_timeout 30s;
            error_page 502 504 = @page_file;
        }

        # The page files the API names (X-Accel-Redirect), always revalidated (ETag),
        # so a deploy's new asset URLs reach the browser on the next load. `expires`
        # instead of add_header keeps the server-level security headers (CSP) inherited.
        location ^~ /_site/ {
            internal;
            alias /usr/share/nginx/html/;
            expires -1;
        }
        location @page_file {
            root /usr/share/nginx/html;
            expires -1;
        }

        # Pipeline-generated data (tiles, overlays, geojson) — no browser cache
        # to avoid stale data after pipeline re-run
        location ~* \.(pbf|geojson|mbtiles|pmtiles)$ {
            root /usr/share/nginx/html;
            expires -1;
            add_header Cache-Control "no-store, no-cache, must-revalidate";
            add_header X-Content-Type-Options "nosniff" always;
        }
        location ^~ /data/ {
            root /usr/share/nginx/html;
            expires -1;
            add_header Cache-Control "no-store, no-cache, must-revalidate";
            add_header X-Content-Type-Options "nosniff" always;
        }
        location ^~ /tiles/ {
            root /usr/share/nginx/html;
            expires -1;
            add_header Cache-Control "no-store, no-cache, must-revalidate";
            add_header X-Content-Type-Options "nosniff" always;
        }

        # Admin API
        location ^~ /api/v1/admin/ {
            client_max_body_size 50m;

            proxy_pass http://api_backend/api/v1/admin/;
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_read_timeout 30s;
        }
        # Its bare base is an admin route of the API, which checks the key first (Nogat
        # DEV-15.20); without this exact location nginx answers it with a 301 to the
        # folder, as it does for /api and /api/v1, whose folders answer not_found
        location = /api/v1/admin {
            proxy_pass http://api_backend;
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
        }

        # Frontend - static files. An unknown path is 404, never the start page (Nogat
        # DEV-15.20): the front end has no routes of its own, only its pages and files.
        location / {
            root /usr/share/nginx/html;
            index index.html;
            try_files $uri $uri/ =404;
        }

        # Admin SSE stream (longer timeout for bootstrap)
        location = /api/v1/admin/bootstrap/stream {
            proxy_pass http://api_backend/api/v1/admin/bootstrap/stream;
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Admin-Key $http_x_admin_key;
            proxy_read_timeout 3600s;
            proxy_buffering off;
        }

        # The API (ADR-091). ^~, as every location below /api/, so that no regular
        # expression of the static files takes a path of the API. A long command runs
        # as a job, which no proxy timeout cuts.
        location ^~ /api/v1/ {
            proxy_pass http://api_backend/api/v1/;
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            # Timeouts
            proxy_connect_timeout 30s;
            proxy_send_timeout 30s;
            proxy_read_timeout 120s;
        }

        # Every other path below /api/, the routes before ADR-091 and /api/admin/
        # included, is the API's: it answers the problem not_found (Nogat DEV-15.20,
        # AGI-6.3), never a page
        location ^~ /api/ {
            proxy_pass http://api_backend;
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
        }

        # Health check endpoint
        location = /health {
            proxy_pass http://api_backend/health;
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        }
    }
}
```

nginx sends `X-Forwarded-For` with its own peer appended (`$proxy_add_x_forwarded_for`) on every proxied location and no `X-Real-IP`: behind the Cloudflare Tunnel or Latarnik that peer is the proxy on the host, which put the client's address before it, and the API takes the right-most address that is no loopback or private hop (§2.2.1b, Nogat AGI-6.9, [ADR-091](decisions/0091-api-v1-command-catalog-envelopes-and-jobs.md)). nginx neither reads the header nor keeps a log (`access_log off`, `error_log /dev/null`): it would name the client in every error of a request, at every level, `crit` included. The API is `location ^~ /api/v1/` (120 s), its admin routes `^~ /api/v1/admin/` (bodies up to 50 MB, 30 s), the bare `= /api/v1/admin` (without nginx's 301 to the folder) and `= /api/v1/admin/bootstrap/stream` (the SSE, 3600 s, unbuffered), the map tiles `^~ /api/tiles/` (15 s). Every other path below `/api/` (the routes before ADR-091, `/api/admin/`) goes to the API through `^~ /api/`, which answers the problem `not_found`; every location below `/api/` is `^~` or `=`, so no regular expression of the static files takes a path of the API, and an unknown path elsewhere is nginx's 404 (`try_files $uri $uri/ =404`), never the start page (Nogat DEV-15.20; `tests/contract/test_nginx_locations.py` matches paths to both files' locations as nginx does). A hydrograph or a network runs as a job (§2.2.0c), which no proxy timeout cuts. `docker/nginx-ssl.conf.template` has the same locations and no log either, with the redirect of port 80 to HTTPS, TLS on port 443 and HSTS.

**CSP — allowed external hosts** (`docker/nginx.conf` and `docker/nginx-ssl.conf.template`, identical):
- `script-src 'self'`, `style-src 'self' 'unsafe-inline'`, `font-src 'self'`: no other origin. The libraries are vendored in `frontend/vendor/` (§4.1) and keep their `integrity`, which the browser checks for same-origin files too and `tests/contract/test_frontend_vendor.py` checks against the files, with no page referencing a remote script, stylesheet or font; MapLibre's module and worker, loaded by `import()`, carry none, and the test checks their SHA-256 instead ([ADR-092](decisions/0092-the-map-on-maplibre-gl-js.md)).
- `img-src`: `data:`, `blob:`, the origins of the kit's base maps, `https://tiles.openfreemap.org` and `https://mapy.geoportal.gov.pl` (OSM GUGiK and the GUGiK orthophoto), and `https://wody.isok.gov.pl` (flood hazard map, WMS of Wody Polskie). The admin page has a CSP of its own (`location ^~ /_site/admin/`): `default-src 'self'` with `img-src` and `connect-src` `'self' https://mapy.geoportal.gov.pl` and `worker-src 'self'` for the MapLibre area map of „Przetwarzanie NMT” ([ADR-086](decisions/0086-admin-panel-on-the-nogat-kit.md), [ADR-089](decisions/0089-shared-base-maps-from-the-nogat-kit.md), [ADR-092](decisions/0092-the-map-on-maplibre-gl-js.md); Nogat DEV-15.13).
- `connect-src`: the same origins, since MapLibre fetches every tile it draws: `https://tiles.openfreemap.org` (OpenFreeMap's TileJSON and vector tiles; no style, sprites or glyphs, which are the kit's and `vendor/openmaptiles-fonts-2.0/`), `https://mapy.geoportal.gov.pl` and `https://wody.isok.gov.pl` (Nogat DEV-15.15). Each provider must answer with CORS (all four send `Access-Control-Allow-Origin: *`).
- `worker-src 'self'` — MapLibre's worker, `vendor/maplibre-gl-6.14.0/maplibre-gl-worker.mjs`; no `blob:` worker and no `child-src`. nginx serves `.mjs` as `application/javascript` (`types`), and `.mjs` is a static code file with the `.js` files' cache rule.

The base maps' origins are the catalogue's (`frontend/nogat/nogat-basemaps.json`, [ADR-089](decisions/0089-shared-base-maps-from-the-nogat-kit.md)), whatever the setting `basemaps` allows: nginx serves the pages and sets their headers, while the settings reach only the API. `tests/contract/test_nginx_csp.py` checks that both nginx files name exactly the catalogue's origins in the page's `img-src` and `connect-src` (each with the MZP's WMS), no scheme source but `data:` and `blob:` in `img-src` and none in `connect-src`, the page's `worker-src 'self'` without `child-src`, and the admin page's `img-src` and `connect-src` with only `'self'` and the first raster entry's origin and its `worker-src 'self'`. A deployment that serves a copy of a base map (`basemap_mirrors`) or an own base map (`basemap_extra`) names its origin in its own copy of the nginx file.

**Front-end asset cache.** Cloudflare (a tunnel) stands in front of nginx; it caches the `.js`/`.css` files at the edge (`cf-cache-status: HIT`) and extends the browsers' `max-age` to 4 h (the Browser Cache TTL of the zone). Therefore:
- the HTML pages (`/`, `/guide/`) are sent with `Cache-Control: no-cache` and an ETag: the browser and Cloudflare ask nginx at every visit (usually 304), and Cloudflare does not cache them (`DYNAMIC`); the admin page `/admin/` and its scripts with `Cache-Control: no-store` (Nogat DEV-15.13);
- the pages reference their own JS/CSS by a URL with the version `?v=<10 characters of the SHA-256 of the content>`; a changed file gets a new URL (a new cache key of Cloudflare and of the browser), so a deployment is visible from the first reload without clearing a cache. Unchanged files keep their URL and their cache;
- the versions are set by `python3 scripts/bump_asset_versions.py` (no build step): run it after a change of JS/CSS; `scripts/gate.sh` and the CI job `frontend-assets` check them with `--check`. The relative imports, static or dynamic, of the own scripts in `js/` and `admin/` (`js/nogat.js` imports the kit of `nogat/`, `admin/processing.js` the kit's `nogat-basemaps.js`) get the same `?v=`, written before the pages, so a new copy of the kit changes the URLs of the kit and of the scripts that import it ([ADR-082](decisions/0082-nogat-kit-menu-and-handoff.md), [ADR-089](decisions/0089-shared-base-maps-from-the-nogat-kit.md)). The vendored libraries get a `?v=` too; their directory names carry the package version.

---

### 5.3 Environments

- **Development:** `backend/.venv` (`uv sync --locked`) with `docker compose up -d db` (PostGIS only; the compose files do not publish its port, so the host does not reach it) and `uv run uvicorn api.main:app --reload`, or the whole stack with `docker compose up -d` (the override: `--reload`, `./backend:/app`); the logs in `<state_dir>/hydrograf/logs` (`~/.local/state/nogat/hydrograf/logs` by default, §7.1); `LOG_LEVEL=DEBUG` only adds SQLAlchemy's echo of the SQL.
- **Staging:** a green stack beside production: `scripts/staging-compose.sh` on any branch (project `hydrograf-staging` and env file `.env.staging`, or those of `HYDROGRAF_STAGING_PROJECT` and `HYDROGRAF_STAGING_ENV_FILE`, then with containers, a volume and a network named after that project, which the script refuses when they would be those of production or of `hydrograf-staging`; `docker-compose.yml` with `docker-compose.staging.yml`), the data of `HYDROGRAF_STAGING_ROOT`, the shared Kartograf store read-only, the database password only from the secret `db_password` (`HYDROGRAF_STAGING_SECRETS_DIR/db_password.txt`, mode 0640 with the group `HYDROGRAF_SECRETS_GID`, as in production), nginx on `127.0.0.1:${HYDROGRAF_STAGING_PORT:-8081}`.
- **Production:** `docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d`: the full preprocessing data, one uvicorn process, `LOG_LEVEL=WARNING`, the admin key and the database password from Docker secrets, nginx on `127.0.0.1:${HYDROGRAF_PORT:-8080}` behind the Cloudflare Tunnel, which serves HTTPS (TLS in nginx itself: `docker/nginx-ssl.conf.template`, commented out in `docker-compose.prod.yml`); backups as in §9.

---

## 6. Security Architecture

### 6.1 Threat Model

**Assets:**
- Database (the NMT graph, precipitation data)
- API endpoints
- User data (minimal: the reports of „Zgłoś uwagę”, their text and the view's context; no account, no client address; [ADR-084](decisions/0084-public-service-terms-limit-and-statistics.md))

**Threats:**
- SQL Injection
- XSS (Cross-Site Scripting)
- CSRF (Cross-Site Request Forgery)
- DDoS
- Unauthorized access

**Mitigations:**
- ✅ Parameterised SQL queries (SQLAlchemy `text()` with bound parameters)
- ✅ Input validation (Pydantic)
- ✅ Request limit per client address in the API (300 in 60 s, tiles 3,000, the form 5 in 5 min; [ADR-084](decisions/0084-public-service-terms-limit-and-statistics.md)), at most 2 active jobs per client ([ADR-091](decisions/0091-api-v1-command-catalog-envelopes-and-jobs.md))
- ✅ CORS with restrictive origins (env var `CORS_ORIGINS`), `allow_credentials=False`
- ✅ GZip middleware (FastAPI)
- ✅ Security headers of nginx (CSP, X-Frame-Options, X-Content-Type-Options, Referrer-Policy; HSTS with TLS in nginx)
- ✅ Resource limits Docker (memory: 2G db, 8G api)
- ✅ Admin API key auth (X-Admin-Key against ADMIN_API_KEY or the file of ADMIN_API_KEY_FILE, read per request; no key, no access: `admin_key_not_configured`; [ADR-086](decisions/0086-admin-panel-on-the-nogat-kit.md))
- ✅ No user authentication needed: a public service under its regulamin ([ADR-084](decisions/0084-public-service-terms-limit-and-statistics.md)); Cloudflare Access in front of `/admin`, `/admin/*` and `/api/v1/admin/*`, the only admin paths ([ADR-086](decisions/0086-admin-panel-on-the-nogat-kit.md), [ADR-091](decisions/0091-api-v1-command-catalog-envelopes-and-jobs.md))

---

### 6.2 Security Layers

```
┌─────────────────────────────────────────────────────────┐
│                      NETWORK LAYER                      │
│  - nginx on 127.0.0.1 only (HYDROGRAF_PORT, 8080)       │
│  - Outside access through the Cloudflare Tunnel         │
│  - Cloudflare Access in front of the admin paths        │
└─────────────────────────────────────────────────────────┘
                           │
┌──────────────────────────▼──────────────────────────────┐
│                    APPLICATION LAYER                    │
│  - Input validation (Pydantic)                          │
│  - Request limit per client address (api/traffic.py)    │
│  - CORS (restrictive origins, no credentials)           │
│  - Admin key (X-Admin-Key) on /api/v1/admin/*           │
│  - GZip compression, the access log without the client  │
│  - Security headers of nginx (CSP, X-Frame-Options)     │
└─────────────────────────────────────────────────────────┘
                           │
┌──────────────────────────▼──────────────────────────────┐
│                      DATABASE LAYER                     │
│  - Parameterised queries (SQLAlchemy text())            │
│  - One user (POSTGRES_USER), statement_timeout 120 s    │
│  - Password from a Docker secret in production          │
└─────────────────────────────────────────────────────────┘
```

---

## 7. Monitoring & Observability

### 7.1 Logging

**The logs of Nogat DEV-12.4 to DEV-12.9 (ECO-066).** `core/nogat_logging.py` is a byte-for-byte copy of Nogat's reference module (`standards/reference/nogat_logging.py`, source commit and SHA-256 in `schemas/nogat/README.md`), never edited here:

```python
# api/main.py
log = ServerLog("hydrograf", get_version(), state_dir(settings) / "hydrograf" / "logs")
app.middleware("http")(limit_and_count)
app.add_middleware(AccessLog, log=log, quiet=r"^/api/tiles/")   # added last: outermost

async def lifespan(app):
    log.start({...})   # a summary of the settings: scalars, no secret, key, URL or operator
    ...
    log.stop()
```

Records of the format `nogat-log/1` (`schemas/nogat/record-1.schema.json`) go to `<state_dir>/hydrograf/logs/<kind>-YYYY-MM-DD.jsonl` by the UTC date: `access`, one per HTTP request (method, the path with its query, a parameter that may carry personal data or a credential keeping its name only, status, bytes, `duration_ms`, the class of the User-Agent), the map tiles only when answered with 400 or more; `app`, the warnings and errors that the process logs through `logging` (the root logger's only handler from `log.start`, uvicorn's loggers sent to it); `lifecycle`, the start with the settings, the stop and the deletions. The API deletes a file once its date is 14 days old, at start and at each 00:00 UTC. `request_id` is 16 random hexadecimal digits made by `AccessLog`, never taken from a header and never sent: there is no `X-Request-ID`. No record holds the client's address (an address in a path, message or traceback is written `[ip]`), a cookie, another header or a body (DEV-12.5, [ADR-084](decisions/0084-public-service-terms-limit-and-statistics.md)). Standard error, and with it `docker logs hydro_api`, gets only the lifecycle records and the errors reduced to their type. `state_dir()` of `core/config.py` takes `HYDROGRAF_STATE_DIR`, `NOGAT_STATE_DIR`, `state_dir` of `[hydrograf]` or `[nogat]` in the file of `NOGAT_CONFIG`, else `platformdirs.user_state_path("nogat")`; in Docker `NOGAT_STATE_DIR=/state` with the host's `<state_dir>/hydrograf` mounted at `/state/hydrograf`. nginx keeps no log and uvicorn no access log (§5.1.1, §5.2). The reading command is in the README („Service logs”); use is counted only from `stats.jsonl` (§2.2.1b, DEV-15.11).

---

### 7.2 Metrics

No metrics are collected: the access log (§7.1) and the daily totals of `stats.jsonl` (§2.2.1b) are the records of the use, and the admin panel's „Stan” (`GET /api/v1/admin/status`) and „Zasoby” (`GET /api/v1/admin/resources`) show the state of the server (§2.2.8).

---

### 7.3 Health Checks

```python
# api/endpoints/health.py
class HealthResponse(BaseModel):
    status: Literal["ok", "failed"]
    app: str
    version: str
    reason: str | None = None


@router.api_route("/health", methods=["GET", "HEAD"], response_model=HealthResponse,
                  response_model_exclude_none=True)
def health_check(response: Response, db: Session = Depends(get_db)) -> HealthResponse:
    response.headers["Cache-Control"] = "no-store"
    try:
        db.execute(text("SELECT 1"))
    except Exception as error:
        cause = (str(error).splitlines() or [type(error).__name__])[0]
        logger.error("The database does not answer the health check: %s", cause)
        response.status_code = 503
        return HealthResponse(status="failed", app=TOOL, version=get_version(),
                              reason="database_unavailable")
    return HealthResponse(status="ok", app=TOOL, version=get_version())
```

The healthcheck of the `api` container calls it, and in production that of nginx through nginx (`wget -q --spider http://127.0.0.1/health`, `docker-compose.prod.yml`: nginx listens on IPv4 only, and busybox wget takes `localhost` for `::1`), so both fail while the database does not answer (§2.2.1); the request limit and the daily totals leave it out (§2.2.1b).

---

## 8. Scalability

### 8.1 Vertical Scaling (MVP Approach)

**Current specs (MVP):**
- CPU: 4 cores
- RAM: 8 GB
- Disk: 100 GB SSD
- Network: 100 Mbps

**Scale-up path:**
- CPU: 8 cores
- RAM: 16 GB
- Disk: 200 GB SSD
- Network: 1 Gbps

**Bottlenecks:**
- Database queries (resolve with indexing, query optimization)
- Hydrograph generation (CPU-bound, consider caching)

---

### 8.2 Horizontal Scaling (Future)

**When needed:** > 50 concurrent users

**Architecture changes required:**
```
┌─────────────────────────────────────────────────────────┐
│                    Load Balancer                        │
│                      (Nginx)                            │
└────────┬─────────────────────────────┬──────────────────┘
         │                             │
┌────────▼──────────┐        ┌─────────▼─────────┐
│   API Instance 1  │        │  API Instance 2   │
│    (FastAPI)      │        │    (FastAPI)      │
└────────┬──────────┘        └─────────┬─────────┘
         │                             │
         └──────────┬──────────────────┘
                    │
         ┌──────────▼──────────┐
         │   PostgreSQL        │
         │  (Primary/Replica)  │
         └─────────────────────┘
```

**Additional components:**
- A store shared by the API processes for the request limit, the daily totals ([ADR-084](decisions/0084-public-service-terms-limit-and-statistics.md)) and the lock of the network delineation, which now live in the memory of the one API process (§2.2.1b, §2.2.2b)
- Message queue (Celery + RabbitMQ) for long tasks

---

## 9. Disaster Recovery

### 9.1 Backup Strategy

The database (a dump every day) and the statistics `<data_dir>/hydrograf/stats.jsonl` hold what cannot be computed again: the reports of „Zgłoś uwagę”, the uploaded sewer network and the daily totals. The preprocessing data is computed again by a bootstrap, in hours for a large area, unless it is copied too. The code is the tagged release of the Git repository. What to copy and how to restore it: [USAGE „Backups”](USAGE.md#backups).

---

### 9.2 Recovery

A database is restored with the API and nginx stopped and the database container running; a new server needs Docker, the checkout of the release tag, `.env`, the secret files and the last copy of the database.

**RTO (Recovery Time Objective):** < 4 hours  
**RPO (Recovery Point Objective):** < 24 hours (daily backups)

---

## 10. Performance Optimization

### 10.0 Performance Approach

**Preprocessing (one-off):**
- Bulk INSERT via PostgreSQL COPY ([ADR-006](DECISIONS.md#adr-006-copy-zamiast-insert-dla-importu-dem)) instead of individual INSERTs
- Numba `@njit` for raster operations ([ADR-017](DECISIONS.md#adr-017-podzial-process_dempy-na-moduly-core-i-optymalizacja-pipeline))
- `pyflwdir.basins()` instead of Python loops ([ADR-016](DECISIONS.md#adr-016-przepisanie-delineate_subcatchments-na-pyflwdirbasins))

**Runtime API:**
- CatchmentGraph BFS in memory (milliseconds) instead of a recursive CTE on flow_network (seconds) — [ADR-021](DECISIONS.md#adr-021-graf-zlewni-czastkowych-zamiast-rastrowych-operacji-runtime), [ADR-022](DECISIONS.md#adr-022-eliminacja-flowgraph-z-runtime-api)
- Pre-computed stats in `stream_catchments` (zero raster operations at runtime)
- Cascaded merge threshold for large watersheds (>300 segments) — [ADR-042](DECISIONS.md#adr-042-optymalizacja-wydajnosci-select-stream-dla-duzych-zlewni)

**Benchmark results:** see [`docs/BENCHMARK_QUERIES.md`](BENCHMARK_QUERIES.md) (the PostGIS queries, [ADR-039](DECISIONS.md#adr-039-uproszczenie-selekcji-zlewni-do-czystego-st_contains)) and the timings in the [CHANGELOG](CHANGELOG.md) entries.

---

### 10.1 Backend Optimizations

**Database:**
- Connection pooling (10 connections + 5 overflow)
- Partial GiST indexes of the geometries per threshold (`idx_stream_geom_t<threshold>`, `idx_catchment_geom_t<threshold>`; migrations 001 and 004)
- Materialized views (future)

**Python:**
- Use NumPy vectorization instead of Python loops
- Lazy loading of data (generator expressions)
- The routes are plain functions (`def`) that FastAPI runs in its thread pool; the request limit's middleware, the admin statistics, the two uploads and the SSE stream of the bootstrap are `async`

**Example - Vectorized calculations:**
```python
# GOOD - vectorized
import numpy as np

def effective_rainfall(intensities, cn):
    P_cum = np.cumsum(intensities)
    S = 25400 / cn - 254
    Pe_cum = np.where(P_cum > 0.2 * S, 
                      (P_cum - 0.2 * S)**2 / (P_cum + 0.8 * S), 
                      0)
    return np.diff(Pe_cum, prepend=0)

# BAD - Python loop (10-100x slower)
def effective_rainfall_slow(intensities, cn):
    P_cum = []
    total = 0
    for i in intensities:
        total += i
        P_cum.append(total)
    
    Pe = []
    for P in P_cum:
        if P > 0.2 * S:
            Pe.append((P - 0.2 * S)**2 / (P + 0.8 * S))
        else:
            Pe.append(0)
    return Pe
```

---

### 10.2 Frontend Optimizations

**Map:**
- Tiles load per view: the streams, catchments, land cover and storm sewer as vector tiles (MVT, MapLibre `vector` sources of 512 px, one level lower than 256-px tiles at the same scale, [ADR-092](decisions/0092-the-map-on-maplibre-gl-js.md)); the streams and catchments of a threshold from the tiles that `scripts/generate_tiles.py` pre-generated under `/tiles/` (`tiles_metadata.json`), else from `/api/tiles/`
- The server simplifies what it sends: the boundary by `ST_SimplifyPreserveTopology(5.0)` ([ADR-032](DECISIONS.md#adr-032-wygladzanie-granic-zlewni-chaikin-smoothing)), the preview's polygons by `ST_Simplify` with √A / 500 m (§2.2.2a), the tiles quantized to 4096 units by `ST_AsMVTGeom`

**Network:**
- Gzip compression (nginx, and the API's `GZipMiddleware` above 500 bytes)
- Own JS/CSS with the version `?v=<content hash>` in the URL (see 5.2, „Front-end asset cache”)
- No build step: the files are served as written, not minified

---

## 11. Testing Strategy

### 11.1 Test Suite

`backend/tests/` (pytest, configured in `backend/pyproject.toml`):
- `unit/` — offline tests of the modules, with fixtures and mocked dependencies
- `integration/` — the routes through FastAPI's `TestClient`, and the database code against PostGIS (marker `db`)
- `contract/` — the error registry, the message catalogue, the command catalog, its list, the envelopes and the server and job documents against Nogat's schemas (`test_catalog.py`), the OpenAPI document, the problem documents, the README examples, `.env.example`, the kit's copies, the vendored files and the base maps' origins in the CSP of the nginx files (`test_nginx_csp.py`)
- `performance/` — timing tests of the PostGIS queries (marker `benchmark`, with the database), among them `test_tile_load.py`, the dynamic tile endpoints at each tiled layer's first level and at 1:10 000 against the level above ([ADR-092](decisions/0092-the-map-on-maplibre-gl-js.md))
- `e2e/` — the map and the panels in Chromium through Playwright (marker `e2e`): a session fixture runs the synthetic DEM of `tests/fixtures/pipeline_run.py` through the pipeline into a private database and a temporary data root (the DEM's tiles, the streams' tiles of `generate_tiles.py` where tippecanoe is present, the depressions, the sewer, an analysis result of two levels), the API under uvicorn, and `frontend/` by a server of the tests' own that routes as `docker/nginx.conf` and sends its two CSP values; the outside base maps and the WMS are answered from recorded files (`tests/e2e/recorded/`). Without PostGIS or Chromium the tests are skipped, under `CI` they fail
- `fixtures/` — test data

The markers are `live` (real network services), `db` (PostGIS), `slow`, `benchmark` and `e2e` (PostGIS and Chromium); the default run and `scripts/gate.sh` leave out `live`, `db`, `benchmark` and `e2e`. The gate runs `ruff format --check`, `ruff check`, `mypy`, one pytest call with coverage (`fail_under = 80`), `scripts/bump_asset_versions.py --check` and the commit checks. The preprocessing pipeline (`scripts/`) is run by hand on real data and is not measured by the coverage.

---

### 11.2 CI/CD Pipeline

`.github/workflows/ci.yml` (Nogat DEV-7.7) runs on pushes and pull requests to `main` and `develop`, every Monday at 05:00 UTC (the audit only) and by hand:
- `frontend-assets` — `python3 scripts/bump_asset_versions.py --check`
- `gate` — `scripts/gate.sh` on `ubuntu-latest` with Python 3.12 (required) and 3.15 (reported, not blocking; it installs `libgdal-dev` first, so that Fiona builds); the commit checks run only on pull requests into `develop` and of `hotfix/*` into `main`
- `db` — the tests marked `db` (not `benchmark`) against the service `postgis/postgis:16-3.4` after `alembic upgrade head`
- `e2e` — the tests of `tests/e2e` against the same service, with `gdal-bin`, `python3-gdal` and `tippecanoe` from apt and Playwright's Chromium (`playwright install --with-deps chromium`)
- `audit` — `pip-audit --strict` over the locked PyPI dependencies (`uv export --locked`), the ecosystem's own packages left out

The actions are pinned by commit SHA and updated by Dependabot (`.github/dependabot.yml`); the required checks are `gate` of Python 3.12 and `db`. No job builds or deploys an image.

---

## 12. Architecture Documentation

### 12.1 C4 Model

**Level 1: System Context**
```
┌──────────────┐         ┌────────────────────────┐
│              │         │                        │
│  User        ├────────►│  Hydrological          │
│  (Planner)   │  Uses   │  Analysis System       │
│              │         │                        │
└──────────────┘         └───────┬────────────────┘
                                 │
                                 │ Fetches data
                                 │
                    ┌────────────▼────────────┐
                    │                         │
                    │  GUGiK / IMGW / ISRIC   │
                    │  (Data sources)         │
                    │                         │
                    └─────────────────────────┘
```

**Level 2: Container Diagram** - see section 1.1

**Level 3: Component Diagram** - see section 2.1

**Level 4: Code** - see the [Nogat standard](https://github.com/Daldek/Nogat/tree/main/standards) (DEV-7 to DEV-9) and the inline documentation

---

## 13. Summary of Architectural Decisions

| Aspect | Decision | Rationale |
|--------|---------|--------------|
| **Backend Framework** | FastAPI | Fast, async, auto docs (OpenAPI) |
| **Database** | PostgreSQL + PostGIS | Standard for GIS, powerful spatial queries |
| **Frontend** | Vanilla JS + MapLibre GL JS | Simplicity, no build step for the MVP; one map library with the ecosystem's other GUIs ([ADR-092](decisions/0092-the-map-on-maplibre-gl-js.md)) |
| **Deployment** | Docker Compose | Repeatability, isolation |
| **Preprocessing** | One-off (graph) | Runtime speed > preprocessing time |
| **Hydrological model** | SCS CN + UH / Nash IUH / Snyder UH | Proven, suitable for small watersheds |
| **Hyetograph** | Block / Euler II / Beta | 3 methods to choose from, depending on the use |

---

**Document version:** 2.47
**Date of the last update:** 2026-12-24
**Status:** Approved for implementation

**Change history:**
- 2.47 (2026-12-24): §2.2.0, §2.2.0a and §2.2.0b the example `version` 0.10.0; §2.4.7 Hydrolog's tag `v0.16.0`; the limit of a sewer upload through nginx, 50 MB; §5.3 the port of `db` not published; the header and the footer 2.47
- 2.46 (2026-12-24): one rule of soil group and CN ([ADR-097](decisions/0097-one-rule-of-soil-group-and-curve-number.md)): §1.2 ADR-097; §2.1 `core/cn_tables.py`, `core/cn_calculator.py`, `utils/soil_groups.py` and migration 008; the header 2.46
- 2.45 (2026-12-24): §9 says what a backup holds and what a recovery needs; the cron line and the step-by-step procedures are gone
- 2.44 (2026-12-15): the results of external analyses withdrawn ([ADR-096](decisions/0096-external-analysis-results-withdrawn.md)): §1.2 ADR-096 ([ADR-083](decisions/0083-provider-attribution-in-every-product.md) superseded in part); §2.1 the module of the results manifest removed; §2.2.5 and §2.2.5a without the request's result ids and the water of the results, the lines G (and SG) of the data alone; §4.1 the front end's module of the results removed; §4.2.0 the results manifest removed, the strip without the profile's lines; §4.2.1 without the slot and the event of the results; the header and the footer 2.44
- 2.43 (2026-12-13): the release of Hydrograf 0.8.4: §2.2.0, §2.2.0a and §2.2.0b the example `version` 0.8.4; §2.4.7 Hydrolog's tag `v0.14.2` kept in Nogat's release set v0.9.0 (candidate-24); the header and the footer 2.43
- 2.42 (2026-12-12): a project's Kartograf store without `root` is this host's store ([ADR-095](decisions/0095-a-project-store-without-root-is-this-hosts-store.md), Nogat DEV-18.7): §1.2 ADR-095 ([ADR-066](decisions/0066-kartograf-store-shared-with-archiwista.md) and [ADR-067](decisions/0067-archiwista-sets-as-the-only-kartograf-input.md) amended); §2.1 `utils/archiwista_project.py` and `utils/kartograf_store.py` (`host_store_root()`); the header and the footer 2.42
- 2.41 (2026-12-11): the release of Hydrograf 0.8.3: §2.2.0, §2.2.0a and §2.2.0b the example `version` 0.8.3; §2.4.7 Hydrolog pinned by its tag `v0.14.2` (0.14.2) of Nogat's release set v0.8.0 (candidate-23), within the unchanged range `>=0.11.0,<0.15` (was `v0.14.1`); the header and the footer 2.41
- 2.40 (2026-12-11): the release of Hydrograf 0.8.2: §2.2.0, §2.2.0a and §2.2.0b the example `version` 0.8.2; §2.4.7 Hydrolog pinned by its tag `v0.14.1` (0.14.1) of Nogat's release set v0.8.0 (candidate-22), range `>=0.11.0,<0.15` (was `v0.11.1` within `>=0.11.0,<0.12`); the header and the footer 2.40
- 2.39 (2026-12-03): the release of Hydrograf 0.8.1: §2.2.0, §2.2.0a and §2.2.0b the example `version` 0.8.1; §2.4.7 Hydrolog pinned by its tag `v0.11.1` (0.11.1) of Nogat's release set candidate-20, range `>=0.11.0,<0.12` (was the commit `20b3f67` of its `hotfix/english-identifiers`); the header and the footer 2.39
- 2.38 (2026-12-02): the start page's social preview ([ADR-094](decisions/0094-social-preview-of-the-start-page.md), Nogat DEV-15.18 and ECO-102 of the standard 1.7, for the patch 0.8.1): §1.2 ADR-094 ([ADR-082](decisions/0082-nogat-kit-menu-and-handoff.md) and [ADR-084](decisions/0084-public-service-terms-limit-and-statistics.md) amended); §2.1 `site.py`; §2.2.1b `GET /index.html` and the tags; §4.1 `nogat/nogat.json` and `nogat/og-image.png`; §5 the API's mount of `./frontend` at `/frontend`. Hydrolog pinned by the commit `20b3f67` of its `hotfix/english-identifiers`, its green head (§2.4.7).
- 2.37 (2026-12-02): English identifiers ([ADR-093](decisions/0093-english-identifiers.md), for the patch 0.8.1): §1.2 ADR-093 ([ADR-065](decisions/0065-nogat-visual-identity-and-archiwista-shell.md), [ADR-067](decisions/0067-archiwista-sets-as-the-only-kartograf-input.md), [ADR-068](decisions/0068-handoff-to-hydrolog-built-by-the-api.md), [ADR-082](decisions/0082-nogat-kit-menu-and-handoff.md) and [ADR-084](decisions/0084-public-service-terms-limit-and-statistics.md) amended); the guide at `/guide/` (`frontend/guide/`, `js/guide.js` with the 50 old anchors as aliases), `/instrukcja` answering `308` in nginx's configuration and the terms at `/terms.html` with `/regulamin.html` answering `308`; `utils/archiwista_project.py` reading the area under `areas/` or `obszary/`; the request fields `hyetograph_type`, `hyetograph_alpha` and `hyetograph_beta` of `hydrograph generate`, the old `hietogram_*` deprecated with the notice `deprecated` until 0.9.0, the outputs `metadata.hyetograph_type`, `hyetograph_types` and `unknown_hyetograph_type`, and the page's element ids `…hyetograph…`; §2.4.7 Hydrolog 0.11.1's names (`BetaHyetograph`, `BlockHyetograph`, `EulerIIHyetograph`, `Hyetograph`, `HyetographResult`, `hydrolog.precipitation.hyetograph`), pinned by the commit of its branch `hotfix/english-identifiers` until its tag `v0.11.1`, and the hand-off's `hyetograph_type`; the header and the footer 2.37
- 2.36 (2026-12-01): the release of Hydrograf 0.8.0: §2.2.0, §2.2.0a and §2.2.0b the example `version` 0.8.0; §2.4.7 Hydrolog pinned by its tag `v0.11.0` (0.11.0) of Nogat's release set candidate-19, range `>=0.11.0,<0.12` (was `>=0.10.0,<0.11`); the header and the footer 2.36
- 2.35 (2026-11-30): the map on MapLibre GL JS 6.14.0 ([ADR-092](decisions/0092-the-map-on-maplibre-gl-js.md), for 0.8.0): §1 the frontend's box, §1.2 ADR-092 ([ADR-003](DECISIONS.md#adr-003-leafletjs-zamiast-google-maps) superseded, [ADR-065](decisions/0065-nogat-visual-identity-and-archiwista-shell.md) and [ADR-089](decisions/0089-shared-base-maps-from-the-nogat-kit.md) amended); §2.3 the frontend's step of the delineation; §4.1 `vendor/maplibre-gl-6.14.0/` instead of Leaflet, VectorGrid, `maplibre-gl-leaflet` and MapLibre 4.7.1, `map.js`, `layers.js`, `nogat.js`, the kit's `nogat-basemaps.js` of Nogat `1a68cc7`, `sewer.js` removed (24 IIFE modules), `admin/processing.js`; §4.2.0 the results' rows and their hint; §4.2.1 „Map (MapLibre GL JS)”: the one owner, `ready`, the map without WebGL 2, the slots, overlays, vector tiles, raster and images, pointer, credit, the base maps, the MZP's raster source and its zoom, the excerpt of `map.js`, `describe()`; §5.2 the nginx file with `.mjs` and the CSP of MapLibre (`connect-src` with the MZP, `worker-src 'self'`, the admin page without `data:`); §10.2 the vector tiles; §13 the frontend; then §2.1 `core/_errors.py` of the standard 1.5 and §4.1 the kit 1.4.1 (`nogat-basemaps.js` and its watch of the first tiles); the header and the footer 2.35
- 2.34 (2026-11-29): the release of Hydrograf 0.7.3: §2.4.7 Hydrolog pinned by its tag `v0.10.2` (0.10.2) of Nogat's release set candidate-18, range `>=0.10.0,<0.11`; the header and the footer 2.34
- 2.33 (2026-11-28): the release of Hydrograf 0.7.2: §2.4.7 Hydrolog pinned by its tag `v0.10.1` (0.10.1) of Nogat's release set candidate-17, range `>=0.10.0,<0.11`; the header and the footer 2.33
- 2.32 (2026-11-25): the release of Hydrograf 0.7.0: §2.2.0, §2.2.0a and §2.2.0b the example `version` 0.7.0; §2.4.7 Hydrolog pinned by its tag `v0.10.0` (0.10.0) of Nogat's release set candidate-16, range `>=0.10.0,<0.11`; the header and the footer 2.32
- 2.31 (2026-11-25): the API at /api/v1 ([ADR-091](decisions/0091-api-v1-command-catalog-envelopes-and-jobs.md)): §1.1 `/api/v1/*` and `/api/tiles/*` through nginx; §1.2 ADR-091 and the routes of [ADR-034](DECISIONS.md#adr-034-panel-administracyjno-diagnostyczny), [ADR-050](DECISIONS.md#adr-050-unified-delineate-watershed-endpoint), [ADR-082](decisions/0082-nogat-kit-menu-and-handoff.md), [ADR-086](decisions/0086-admin-panel-on-the-nogat-kit.md) and [ADR-089](decisions/0089-shared-base-maps-from-the-nogat-kit.md); §2.1 `api/__init__.py`, `api/catalog.py`, `api/envelope.py`, `api/jobs.py`, `api/endpoints/commands.py`, `jobs.py`, `server.py`, `layers.py` and `precipitation.py`, the operation ids of the catalog and the relative OpenAPI document of `api/errors.py`, `X-Forwarded-For` and `JobSlots` of `api/traffic.py`, the commands of the endpoint modules, `tiles.py` the MVT tiles only, the contract tests of the catalog; §2.2 the base `/api/v1`, the commands and their routes, the envelope `hydrograf-result/1`, `/api/v1/openapi.json` and `command` in the problems (§2.2.0), the catalog (§2.2.0a), `GET /api/v1/server` (§2.2.0b), the jobs (§2.2.0c), `precipitation depth` (§2.2.4a), the delineation and its preview as GET with query parameters, the network and the hydrograph as jobs, the notices of the delineation and of the hydrograph in the envelope, the network's lock 600 s; §2.2.1b the client's address from `X-Forwarded-For`, the analyses counted; §2.2.7 the thresholds as `layers thresholds`; §2.2.8 the prefix `/api/v1/admin`; §2.3 the delineation's GET and envelope, the hydrograph as a job; §2.4.1 and §2.5 the routes; §4.1 `runJob` and the polling of `api.js`, the routes of the modules; §4.2.0 the routes and the envelope's notices; §4.2.2 the client's `delineateWatershed` and `runJob`; §5.2 the nginx file with `/api/v1/` and `X-Forwarded-For`; §6 the admin paths `/api/v1/admin/*` and the job limit; §7.2 the admin routes; §11.1 `test_catalog.py`; the header and the footer 2.31
- 2.30 (2026-11-25): the charts on Nogat's kit ([ADR-090](decisions/0090-charts-on-the-nogat-kit.md)): §1 the frontend's box; §4.1 `nogat-chart.*` used by `charts.js` through `nogat.js`, `vendor/chart.js-4.4.7/` removed
- 2.29 (2026-11-25): the base maps from Nogat's kit 1.3.0 ([ADR-089](decisions/0089-shared-base-maps-from-the-nogat-kit.md)): §1.2 ADR-089 ([ADR-065](decisions/0065-nogat-visual-identity-and-archiwista-shell.md) amended); §2.1 `api/endpoints/basemaps.py`, `core/basemaps.py`, `KIT_DIR` and the base maps' variables of `core/config.py`, the start refused in `api/main.py`, `kept_blocks` of `core/terms.py`, `tests/contract/test_nginx_csp.py`; §2.2.1b the regulamin's blocks; §2.2.1c `GET /api/basemaps` and the settings `basemaps`, `basemap_mirrors`, `basemap_extra`; §4.1 kit 1.3.0 (`nogat-basemaps`, `nogat-chart`, `nogat-command-form`), `vendor/openmaptiles-fonts-2.0/`, `layers.js`, `nogat.js`, `admin/processing.js`; §4.2.0 the panel „Warstwy”; §4.2.1 the base maps, the excerpt of `map.js`; §5.2 the CSP of nginx with the catalogue's origins and the admin page's `data:`, the versions of a dynamic import; §11.1 the contract tests; the header and the footer 2.29
- 2.28 (2026-11-25): the browser tests: §2.1 `tests/e2e`; §4.2.1 `Hydrograf.map.describe()` and `nameOverlay()`; §11.1 the marker `e2e`; §11.2 the job `e2e`; the header and the footer 2.28
- 2.27 (2026-11-25): §2.4.7 Hydrolog pinned by its tag `v0.9.1` (Hydrograf 0.6.1); the header and the footer 2.27
- 2.26 (2026-11-24): §2.4.7 Hydrolog pinned by its commit `1b25a91` (0.9.1) of Nogat's release set candidate-13; the header and the footer 2.26
- 2.25 (2026-11-22): the release audit of 0.6.0 against the code: §2.1 `core/_errors.py` the registry of the Nogat standard 1.1; §2.2.1 the example `version` 0.6.0; §2.2.3 the message IDs of Hydrolog's refusals, and no code fence left open after the block; §2.4.7 Hydrolog pinned by its tag `v0.9.0`, the equal-area slope among its tasks; §4.1 the names of the downloads of `rain-export.js` and of the statistics of `nogat-admin.js` (Nogat DEV-19.21); §4.2.0 76 entries keyed by a field, a control or a kind, 68 with a section of the guide, the notices of a value outside the applicability range; the header and the footer 2.25 like this history (the footer said 2.23)
- 2.24 (2026-11-21): the sources strip folded on a phone (Nogat ECO-080): §4.1 `nogat-terms-operator.md` among the kit's copies; §4.2.0 the strip is one line up to 860 px, „więcej” unfolds it; the header 2.24 like this history
- 2.23 (2026-11-21): Hydrolog 0.9.0 ([ADR-088](decisions/0088-lutz-jg-at-request-time-and-the-euler-ii-curve-scaled-by-the-areal-reduction-factor.md)): §2.1 `core/formula_versions.py`, `core/hydrolog_refusals.py` and the equal-area slope of `core/divide_flow_path.py`; §2.2.3 the notice `outside_applicability`, `hydrolog_version` and `formula_versions`, the whole-step refusals, Hydrolog's refusals by the standard's reasons, Lutz and Snyder on the longest flow path, Euler II from the PMAXTP curve; §2.5 the equal-area slope on the filled DEM beside the flow path lines; §4.1 87 info texts; §4.2.0 the advanced mode's 16 fields with the equal-area slope; the header 2.23 like this history
- 2.22 (2026-11-17): the defect fixes of 0.5.1: §2.2.1b PMAXTP's lines in `GET /api/terms` only with PMAXTP data (E5b-09); §5 the entrypoint waits and migrates only with a database (E4-03); §7.3 the healthcheck of nginx asks 127.0.0.1 (HG-E2E-02); §2.1 `core/hydrolog_notices.py`, §2.2.3 `notices` of the hydrograph and §4.2.0 `#hydrograph-notices` under the sections: Hydrolog's warnings in Polish (E5b-06)
- 2.21 (2026-11-14): no footer (decided 2026-11-14, [ADR-084](decisions/0084-public-service-terms-limit-and-statistics.md) amended): §4.1 `terms.js` shows `#terms-link`; §4.2.0 „Regulamin” at the bottom of the rail and of the bottom bar, under the guide's table of contents, and the welcome window's „Regulamin serwisu”
- 2.20 (2026-11-14): audit against the code of 2026-11-14: the header 2.20 like this history; §1 the PMAXTP grid, [ADR-065](decisions/0065-nogat-visual-identity-and-archiwista-shell.md) without Bootstrap, [ADR-084](decisions/0084-public-service-terms-limit-and-statistics.md) without the journal, [ADR-085](decisions/0085-gugik-and-soilgrids-lines-own-files-and-logs.md) and [ADR-086](decisions/0086-admin-panel-on-the-nogat-kit.md); §2.1 the module map of the code (`api/errors.py`; `core` `_errors`, `active_run`, `data_sources`, `divide_flow_path`, `errors`, `messages`, `point_info`, `unit_*`, `version`; `utils/archiwista_project.py`, `utils/kartograf_set.py`; the scripts of the units, the backfills and the errors; `download_sewer.py` reads files only, `generate_tiles.py` streams and catchments only, `raster_utils.py` without polygonize; `tests/contract`); §2.2 G and SG in the responses and `layers` of `GET /api/terms`, the watershed request without `display_threshold_m2` and `boundary_geojson` in `watershed`, `GET /api/gui` from NOGAT_CONFIG, `?threshold=` of the tiles, the parameters of `/api/depressions`, the cleanup targets, one API process for the networks; §2.3 `find_catchment_at_point`, the tc and UH of the hydrograph; §2.4.6 `zonal_summary`; §2.5 Kartograf finds the counties, the DEM chain, the streams smoothed in `core/db_bulk.py`, the sewer upload without SSRF; §3 the index names, the columns of migrations 003 and 004, `IMGW_PMAXTP`, `DEM_DERIVED`, `sewer_network.source` VARCHAR(255), no `flow_network`, the examples as the code queries; §4 25 IIFE modules and 5 in `admin/`, `terms.js`, the welcome text, the app menu from NOGAT_CONFIG, the strip's GK and SK, the excerpts of `map.js`, `api.js`, `charts.js` and `app.js`; §5 `docker-compose.yml` and `docker/nginx.conf` as they are, the entrypoint's wait, the environments; §6 no read-only database user; §7 no metrics, `health.py`; §8–§10 one API process, no CDN, the partial indexes, no build step; §11 the test tree and the jobs of `ci.yml`; §12 ISRIC
- 2.19 (2026-11-13): the providers' terms linked, not restated (Nogat ECO-065; [ADR-083](decisions/0083-provider-attribution-in-every-product.md) and [ADR-084](decisions/0084-public-service-terms-limit-and-statistics.md) amended): §2.1 `core/attribution.py` without N, `is_terms`; §2.2.1b and §2.2.3 `terms_notice` [RK] with RK „Regulamin danych PMAXTP: …”, `core/terms.py` without the block `imgw-terms`; §2.2.5, §2.2.5a the manifest's example; §4.1 kit 0.6.0; §4.2.0 the dialog's terms and the manifest's lines
- 2.18 (2026-11-13): one strip of the providers' lines ([ADR-083](decisions/0083-provider-attribution-in-every-product.md) amended): §2.2.1b `attribution` and `terms_notice` of `GET /api/terms`; §4.1 kit 0.5.1 (`nogat-sources`), `attribution.js`, `terms.js`, `welcome.js`; §4.2.0 the strip, the welcome dialog, the sheets above the foot of the view; the manifest's lines in the strip
- 2.17 (2026-11-13): the public service ([ADR-084](decisions/0084-public-service-terms-limit-and-statistics.md)): §1.1 the pages through the API, the request limit and the totals in it; §1.2 ADR-084; §2.1 `api/traffic.py`, `api/endpoints/site.py`, `feedback.py`, `core/terms.py`, `core/request_limit.py`, `core/usage.py`, migration 007; §2.2.1b `GET /api/terms`, `/regulamin.html`, `POST /api/downloads`, `POST /api/feedback`, the 429; §2.2.8 `context` and `legacy` of the admin list; §4.1 kit 0.4.0, `js/terms.js`, without `js/diagnostics.js`; §4.2.0 the footer and the form; §5.1 NOGAT_CONFIG, journald, one process, `--no-access-log`; §5.2 nginx without `limit_req`, its logs without addresses, the pages through the API; §6 the limit in the API; §7.1 the logs and their 14 days
- 2.16 (2026-11-13): the providers' lines ([ADR-083](decisions/0083-provider-attribution-in-every-product.md)): §1.2 ADR-083; §2.1 `core/attribution.py`, `provider_lines` of `core/analysis_results.py`; §2.2.3 `derived_from`, `attribution` and `terms_notice` of the hydrograph and its hand-off; §2.2.5 and §2.2.5a the lines of the results' water; §4.1 `js/attribution.js`; §4.2.0 the lines in the panel, the own series and the exports, and the manifest's `attribution` and `terms_notice`
- 2.15 (2026-11-12): Nogat's GUI kit ([ADR-082](decisions/0082-nogat-kit-menu-and-handoff.md)): §1.2 ADR-082; §2.1 `api/endpoints/gui.py` and `gui_table()` of `core/config.py`; §2.2.1a `GET /api/gui`; §4.1 `nogat/` (the kit and the marks), `js/nogat.js`, `js/handoff.js`, `tokens.css` of Nogat `7786271`; §4.2.0 the app menu „Aplikacje”; §5.1 `HYDROGRAF_GUI` in the environment of the API; §5.2 the versions of the imports of an ES module
- 2.14 (2026-11-11): §4 „Sieć zlewni” is an option of the mode „Wybierz zlewnię” ([ADR-080](decisions/0080-network-delineation-at-control-points.md) note): four modes on the mode bar, the radio group „Co wyznaczyć” over the map, the module map and the phone layout
- 2.13 (2026-11-11): every control point a node of the network ([ADR-080](decisions/0080-network-delineation-at-control-points.md) amended): §2.1 `core/network_tree.py` draws the points to the nodes; §2.2.2b and §2.2.2c `outlet.id` required without the default `A`, `points` 0 to 30, `at_node` instead of `at_mouth`, `points[].node` and the junctions as nodes `J<n>` and `P<n>` numbered from the closing section upward, `junctions[].name`, the kinds `headwater` and `intermediate`, the outlet `O`, the new text of `network_points_coincide`; §2.4.10 the nodes and the ids of `core/network_tree.py`, the outlet `O` of `build_network_handoff`; §4 the mode „Sieć zlewni” without A, the markers labelled by their nodes' ids
- 2.12 (2026-11-11): the network preview ([ADR-081](decisions/0081-network-preview-on-the-catchment-graph.md)): §2.1 `core/network_preview.py` and the second route of `api/endpoints/network.py`; §2.2.2c `POST /api/delineate-network/preview`; §2.2.2b the 422 is the route's, 404 and 503 the router's; §2.4.10 `core/network_preview.py`; §4 the mode „Sieć zlewni” in two stages, the preview after every change of the points and „Oblicz charakterystyki”
- 2.11 (2026-11-10): network delineation at control points ([ADR-080](decisions/0080-network-delineation-at-control-points.md)): §2.1 `api/endpoints/network.py` and `core/handoff.py` in the module map; §2.2.2b `POST /api/delineate-network` (request, response, errors, one network at a time per worker); §2.4.10 `core/network_tree.py`, `core/network_delineation.py` and `build_network_handoff` of `core/handoff.py`; §5.1 `GDAL_CACHEMAX: "64"` in the environment of the API
- 2.10 (2026-11-03): §2.2.1 and §7.3 — `/health` reports Hydrograf's version from `core/version.py` (it was a constant `1.0.0`), as does the admin dashboard
- 2.9 (2026-11-02): §2.2.8 — the admin endpoints address resources: `DELETE /api/admin/sewer` (was `DELETE /api/admin/sewer/delete`), `PUT /api/admin/sewer/config` (was `POST`), `PATCH /api/admin/feedback/{id}` with `{"is_read": bool}` (was `POST /api/admin/feedback/{id}/read`); the feedback endpoints are listed; CORS allows `PUT` and `PATCH`
- 2.8 (2026-11-02): fixes from the testers' feedback (`feature/store-ui`): §4.1 and §4.2 — wheel zoom without the tail of a gesture or late input, (i) explanations open on a click only, the flow accumulation threshold in ha/km², the rail Mapa · Instrukcja · Logowanie on every page, the service status only in `/admin`
- 2.7 (2026-11-02): merge of `feature/visual-identity` (its version 2.3 of 2026-11-01): GUI in the Nogat visual identity ([ADR-065](decisions/0065-nogat-visual-identity-and-archiwista-shell.md)) — §4.1 new structure of `frontend/` (`tokens.css`, `chrome.css`, `app.css`, `shell.js`, `theme-init.js`, `theme-switch.js`, `welcome.js`, `img/hydrograf.svg`, `instrukcja/`; removed `glass.css`, `style.css`, `draggable.js`), §4.2 the Archiwista shell and basemaps (OpenFreeMap through MapLibre GL), charts in tokens, (i) explanations, AMC and your own rainfall series, advanced mode, analysis results (`hydrograf-results/1` with `water_level`), the MZP overlay; §2.2 `POST /api/delineate-watershed/preview`, `amc` and `custom_precipitation`, `GET /api/layers`, `result_ids` and `water_levels` of the terrain profile (`core/analysis_results.py`); §5.1 nginx on the loopback; §5.2 CSP hosts and the front-end asset cache (`?v=`, HTML `no-cache`); §7.1 request correlation and log rotation; ADR-065 in the table
- 2.6 (2026-10-25): `core/watershed.py` (`FlowCell`, `build_boundary`, `build_boundary_polygonize`, `calculate_watershed_area_km2`) and the cell functions of `core/morphometry.py` are removed, nothing called them; `core/morphometry.py` keeps `calculate_shape_indices`; the sections 2.4.1 to 2.4.9 are renumbered (section 2.4.7 is the Hydrolog library, 2.4.8 in version 2.4)
- 2.5 (2026-10-25): Kartograf 0.8.0 ([ADR-061](decisions/0061-kartograf-data-output.md)): the downloads are versions of the Kartograf store `cache/kartograf/` (a hard-linked standard path, `versions/`, a sidecar per file), not the `cache/nmt/pl_<system>_<res>_evrf2007/` + `kampanie/` layout; `utils/kartograf_store.py`; `download_dem.py` writes into the store; the ADR table names [ADR-060](decisions/0060-pin-producer-heads-by-commit.md) and ADR-061 (details: [`docs/integrations/KARTOGRAF.md`](integrations/KARTOGRAF.md) §3 and §7)
- 2.4 (2026-10-25): Hydrolog and IMGWTools are pinned by commit ([ADR-060](decisions/0060-pin-producer-heads-by-commit.md)): section 2.4.8 names no version
- 2.3 (2026-10-25): translated to English (DEV-2.1); the content is unchanged
- 2.2 (2026-10-08): Kartograf 0.7.0 (stage K) — `download_dem.py`: `download_sheets()` returns `NmtDownloadReport` or raises `NmtDownloadError`; `MetadataCache` in `<cache_dir>/kartograf_meta.db` (local disk, never a network share); layout `cache/nmt/pl_<system>_<res>_evrf2007/` + `kampanie/`; mosaic from the file list of step 2 (details: §6 of [`docs/integrations/KARTOGRAF.md`](integrations/KARTOGRAF.md) version 6.0)
- 2.1 (2026-09-28): `utils/sheet_finder.py` → `utils/sheet_lookup.py` — data acquisition only through Kartograf ([ADR-057](DECISIONS.md#adr-057-pozyskiwanie-danych-wylacznie-przez-kartograf)), a thin wrapper around `kartograf.find_sheets_for_bbox()` instead of our own reimplementation of the sheet-code arithmetic
- 2.0 (2026-03-28): Rebuilt sewer topology ([ADR-052](DECISIONS.md#adr-052-jawna-topologia-sieci-kanalizacyjnej-przebudowa)) — new module sewer_topology.py (parser + validator), explicit topology instead of heuristics, 4 node roles (inlet/outlet/junction/storage), 2 input formats (A/B), two-phase pipeline, download_sewer.py returns a tuple, migration 027 (isolated->storage), admin sewer/config endpoint
- 1.9 (2026-03-27): Storm-sewer network integration ([ADR-051](DECISIONS.md#adr-051-integracja-kanalizacji-deszczowej-2026-03-27)) — sewer_service.py, download_sewer.py, the tables sewer_nodes/sewer_network, 3 admin sewer endpoints, MVT sewer tiles, pipeline steps 3b/4a-4c, is_sewer_augmented in stream_network
- 1.8 (2026-03-25): Update after CP4+ — ADR 035-049 in the table, boundary.py and clean.py, conceptual descriptions of CatchmentGraph/watershed_service (without signatures), bdot_streams + new columns in the schema, section 2.5 (new concepts), updated counters (24+ migrations, 45+ unit tests, 8+ integration), hydrological models (Nash IUH, Snyder UH) and hyetographs (Block/Euler II/Beta)
- 1.7 (2026-03-01): Update against the actual state of the code — added: admin panel ([ADR-034](DECISIONS.md#adr-034-panel-administracyjno-diagnostyczny), 8 endpoints, admin.html, 3 admin/ JS modules), landcover MVT tiles, api/dependencies/, scripts/ section (16 scripts), 17 migrations, [ADR-026](DECISIONS.md#adr-026-selekcja-oparta-o-poligon-zlewni-2026-02-16)..034; updated: Docker (API memory 4G, ADMIN_API_KEY, volumes), Nginx (admin, SSE, health, static cache), config.py YAML description, security (admin auth)
- 1.6 (2026-02-16): Full update — new tables (stream_catchments, depressions), [ADR-008](DECISIONS.md#adr-008-bezposrednia-zaleznosc-imgwtools)..025, confluence segmentation, Docker/Nginx matching the actual state, structlog, security headers, removal of numeric benchmarks
- 1.5 (2026-02-14): Removal of FlowGraph from the runtime ([ADR-022](DECISIONS.md#adr-022-eliminacja-flowgraph-z-runtime-api)) — diagram, modules and data flow updated; +watershed_service.py, flow_graph.py DEPRECATED
- 1.4 (2026-02-13): Added catchment_graph.py and constants.py to core, updated the signatures of morphometry.py, alphabetical order of the core modules
- 1.3 (2026-02-07): Update of the module structure (morphometry, cn_tables, cn_calculator, raster_utils, sheet_finder), removal of core/hydrograph.py (moved to Hydrolog)
- 1.2 (2026-01-20): Added the results of the optimization tests (COPY 21x, reverse trace 257x)
- 1.1 (2026-01-20): Added section 10.0 with the benchmark results of the end-to-end test
- 1.0 (2026-01-14): Initial version

---

*This document defines the technical architecture of the system. Every significant change requires an update of this document and a review by the Tech Lead.*
