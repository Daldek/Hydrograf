# Decisions: Hydrograf

A decision with alternatives is an ADR (DOC-8, DEV-17.2). ADR-001 to ADR-057 are in this
file, below the index; their text is still Polish and is translated with the other
documents. New ADRs are separate files `docs/decisions/NNNN-slug.md`. An ADR has an ID,
title, date, status (`proposed`, `accepted`, `amended by ...`, `superseded by ...`),
context, options considered, decision and consequences; errata are appended with a date
and never rewrite the decision. An amendment is noted at the top of the amended ADR.

## Index

| ID | Title | Status | Date |
|---|---|---|---|
| [ADR-001](#adr-001-graf-w-bazie-zamiast-rastrow-runtime) | Graph in the database instead of runtime rasters | amended by ADR-021 and ADR-028 | 2026-01-14 |
| [ADR-002](#adr-002-monolityczna-aplikacja-fastapi) | Monolithic FastAPI application | accepted | 2026-01-14 |
| [ADR-003](#adr-003-leafletjs-zamiast-google-maps) | Leaflet.js instead of Google Maps | superseded by [ADR-092](decisions/0092-the-map-on-maplibre-gl-js.md) | 2026-01-14 |
| [ADR-004](#adr-004-hietogram-beta-zamiast-blokowego) | Beta hyetograph instead of block hyetograph | accepted | 2026-01-14 |
| [ADR-005](#adr-005-docker-compose-dla-deployment) | Docker Compose for deployment | accepted | 2026-01-14 |
| [ADR-006](#adr-006-copy-zamiast-insert-dla-importu-dem) | COPY instead of INSERT for the DEM import | superseded by ADR-028 | 2026-01-20 |
| [ADR-007](#adr-007-reverse-trace-zamiast-iteracji-po-head-cells) | Reverse trace instead of iterating over head cells | accepted | 2026-01-20 |
| [ADR-008](#adr-008-bezposrednia-zaleznosc-imgwtools) | Direct dependency on IMGWTools | amended by [ADR-060](decisions/0060-pin-producer-heads-by-commit.md) | 2026-01-21 |
| [ADR-009](#adr-009-migracja-blackflake8-na-ruff) | Migration from black and flake8 to Ruff | amended by [ADR-058](decisions/0058-adopt-nogat-standard-2-1.md) | 2026-02-07 |
| [ADR-010](#adr-010-kondensacja-progressmd-z-975-do-75-linii) | Condensing PROGRESS.md from 975 to about 75 lines | accepted | 2026-02-07 |
| [ADR-011](#adr-011-venv-jako-podstawowe-srodowisko-deweloperskie) | .venv as the primary development environment | amended by [ADR-058](decisions/0058-adopt-nogat-standard-2-1.md) | 2026-02-07 |
| [ADR-012](#adr-012-migracja-z-pysheds-na-pyflwdir-deltares) | Migration from pysheds to pyflwdir (Deltares) | accepted | 2026-02-07 |
| [ADR-013](#adr-013-wypalanie-ciekow-w-dem-stream-burning) | Stream burning in the DEM | amended by ADR-041 | 2026-02-07 |
| [ADR-014](#adr-014-rozszerzenie-parametrow-morfometrycznych-i-analiz-rastrowych) | Extended morphometric parameters and raster analyses | accepted | 2026-02-07 |
| [ADR-015](#adr-015-ochrona-przed-resource-exhaustion-oom) | Protection against resource exhaustion (OOM) | amended by ADR-022 and ADR-028 | 2026-02-09 |
| [ADR-016](#adr-016-przepisanie-delineate_subcatchments-na-pyflwdirbasins) | Rewriting delineate_subcatchments with pyflwdir.basins() | accepted | 2026-02-12 |
| [ADR-017](#adr-017-podzial-process_dempy-na-moduly-core-i-optymalizacja-pipeline) | Splitting process_dem.py into core/ modules and optimising the pipeline | accepted | 2026-02-12 |
| [ADR-018](#adr-018-optymalizacja-postgis-w-workflow--in-memory-flow-graph--pre-gen-tiles) | PostGIS optimisation in the workflow: in-memory flow graph and pre-generated tiles | amended by ADR-022 and ADR-028 | 2026-02-12 |
| [ADR-019](#adr-019-naprawa-deduplikacji-ciekow-multi-threshold) | Fix of the multi-threshold stream deduplication | accepted | 2026-02-12 |
| [ADR-020](#adr-020-punkty-drenazu-w-zbiornikach-bezodplywowych-bdot10k) | Drain points in endorheic water bodies (BDOT10k) | accepted | 2026-02-12 |
| [ADR-021](#adr-021-graf-zlewni-czastkowych-zamiast-rastrowych-operacji-runtime) | Sub-catchment graph instead of runtime raster operations | accepted | 2026-02-13 |
| [ADR-022](#adr-022-eliminacja-flowgraph-z-runtime-api) | Removing FlowGraph from the runtime API | accepted | 2026-02-14 |
| [ADR-023](#adr-023-hierarchiczne-zlewnie--merge-zamiast-redundancyjnej-ekstrakcji) | Hierarchical catchments: merge instead of redundant extraction | superseded by ADR-026 | 2026-02-15 |
| [ADR-024](#adr-024-precyzyjna-selekcja-cieku--segmentacja-konfluencyjna--fine-threshold-bfs) | Precise stream selection: confluence segmentation and fine-threshold BFS | superseded by ADR-026 | 2026-02-15 |
| [ADR-025](#adr-025-warunkowy-prog-selekcji-cieku--fine-bfs-tylko-dla-display_threshold100) | Conditional selection threshold: fine BFS only for display_threshold == 100 | superseded by ADR-026 | 2026-02-16 |
| [ADR-026](#adr-026-selekcja-oparta-o-poligon-zlewni-2026-02-16) | Selection based on the catchment polygon | amended by ADR-027 and ADR-030 | 2026-02-16 |
| [ADR-027](#adr-027-snap-to-stream-zamiast-st_contains-w-selekcji-cieku-2026-02-17) | Snap-to-stream instead of ST_Contains in stream selection | superseded by ADR-039 | 2026-02-17 |
| [ADR-028](#adr-028-eliminacja-tabeli-flow_network-2026-02-17) | Removing the flow_network table | accepted | 2026-02-17 |
| [ADR-029](#adr-029-wyznaczanie-glownego-cieku-w-catchmentgraph-trace_main_channel) | Main stream tracing in CatchmentGraph (trace_main_channel) | amended by ADR-046 | 2026-02-22 |
| [ADR-030](#adr-030-usuniecie-progu-fa-100-m²-z-systemu) | Removing the 100 m² flow accumulation threshold | accepted | 2026-02-24 |
| [ADR-031](#adr-031-flaga---waterbody-mode-do-sterowania-obsługa-zbiornikow-wodnych) | The --waterbody-mode flag for handling water bodies | accepted | 2026-02-24 |
| [ADR-032](#adr-032-wygladzanie-granic-zlewni-chaikin-smoothing) | Smoothing of catchment boundaries (Chaikin) | accepted | 2026-03-01 |
| [ADR-033](#adr-033-podniesienie-budynkow-w-nmt-building-raising) | Raising buildings in the DEM | accepted | 2026-03-01 |
| [ADR-034](#adr-034-panel-administracyjno-diagnostyczny) | Administration and diagnostics panel | amended by [ADR-086](decisions/0086-admin-panel-on-the-nogat-kit.md) | 2026-03-01 |
| [ADR-035](#adr-035-uzupelnienie-konteneryzacji-multi-stage-entrypoint-prod-override) | Completing the containerisation (multi-stage build, entrypoint, production override) | amended by [ADR-084](decisions/0084-public-service-terms-limit-and-statistics.md) | 2026-03-02 |
| [ADR-036](#adr-036-hardening-kontenerow-docker) | Docker container hardening | amended by [ADR-084](decisions/0084-public-service-terms-limit-and-statistics.md) | 2026-03-02 |
| [ADR-037](#adr-037-separacja-cachedata--kartograf-v050) | Separating cache from data; Kartograf v0.5.0 | amended by [ADR-061](decisions/0061-kartograf-data-output.md) | 2026-03-02 |
| [ADR-038](#adr-038-hsg-poland-wide-cache--cleanup-extension) | Poland-wide HSG cache and the cleanup extension | amended by [ADR-061](decisions/0061-kartograf-data-output.md) | 2026-03-02 |
| [ADR-039](#adr-039-uproszczenie-selekcji-zlewni-do-czystego-st_contains) | Simplifying catchment selection to plain ST_Contains | accepted | 2026-03-05 |
| [ADR-040](#adr-040-vector-boundary-file-support) | Vector boundary file support | accepted | 2026-03-09 |
| [ADR-041](#adr-041-monotoniczne-wygładzanie-cieków) | Monotonic stream smoothing | amended by [ADR-072](decisions/0072-stream-smoothing-follows-the-digitized-direction.md) | 2026-03-18 |
| [ADR-042](#adr-042-optymalizacja-wydajnosci-select-stream-dla-duzych-zlewni) | Performance of select-stream for large catchments | accepted | 2026-03-17 |
| [ADR-044](#adr-044-bdot10k-stream-matching-w-preprocessingu) | BDOT10k stream matching in the preprocessing | accepted | 2026-03-23 |
| [ADR-045](#adr-045-wfs-prg-zamiast-grid-sampling-wms-dla-teryt-discovery) | WFS PRG instead of WMS grid sampling for TERYT discovery | superseded by [ADR-061](decisions/0061-kartograf-data-output.md) | 2026-03-24 |
| [ADR-046](#adr-046-upstream_area_km2-jako-kryterium-wyboru-galezi-w-trace_main_channel) | upstream_area_km2 as the branch criterion in trace_main_channel | accepted | 2026-03-24 |
| [ADR-047](#adr-047-wygładzanie-chaikin-cieków-w-preprocessingu) | Chaikin smoothing of streams in the preprocessing | accepted | 2026-03-24 |
| [ADR-048](#adr-048-droga-spływu-z-działu-wód-jako-osobna-geometria) | Flow path from the divide as a separate geometry | accepted | 2026-03-24 |
| [ADR-049](#adr-049-dem-auto-discovery-z-lancuchem-fallback) | DEM auto-discovery with a fallback chain | accepted | 2026-03-25 |
| [ADR-050](#adr-050-unified-delineate-watershed-endpoint) | Unified delineate-watershed endpoint | accepted, erratum 2026-11-14; amended by [ADR-091](decisions/0091-api-v1-command-catalog-envelopes-and-jobs.md) (the command `watershed delineate`, `GET /api/v1/watershed/delineate`) | 2026-03-25 |
| [ADR-051](#adr-051-integracja-kanalizacji-deszczowej-2026-03-27) | Storm-sewer integration | amended by ADR-052 | 2026-03-27 |
| [ADR-052](#adr-052-jawna-topologia-sieci-kanalizacyjnej-przebudowa) | Explicit storm-sewer topology (rebuild) | accepted | 2026-03-28 |
| [ADR-053](#adr-053-feedback-testerow-z-opt-in-diagnostyka-po-stronie-klienta) | Tester feedback with opt-in client-side diagnostics | superseded by [ADR-084](decisions/0084-public-service-terms-limit-and-statistics.md) | 2026-08-02 |
| [ADR-054](#adr-054-baza-odniesienia-dla-hydraulic_length_km--outlet_flow_dist_m) | Reference base of hydraulic_length_km: outlet_flow_dist_m | accepted | 2026-08-02 |
| [ADR-057](#adr-057-pozyskiwanie-danych-wylacznie-przez-kartograf) | Spatial data only through Kartograf | amended by [ADR-061](decisions/0061-kartograf-data-output.md) | 2026-09-28 |
| [ADR-058](decisions/0058-adopt-nogat-standard-2-1.md) | Adopt the Nogat standard 1.0 (numbered 2.1 when adopted) | accepted | 2026-10-25 |
| [ADR-059](decisions/0059-rest-errors-as-problem-json.md) | REST errors as problem+json with registry codes | amended by [ADR-084](decisions/0084-public-service-terms-limit-and-statistics.md) and [ADR-091](decisions/0091-api-v1-command-catalog-envelopes-and-jobs.md) (the catalog's operationIds, OpenAPI at /api/v1) | 2026-10-25 |
| [ADR-060](decisions/0060-pin-producer-heads-by-commit.md) | Pin the Hydrolog and IMGWTools heads by commit | accepted | 2026-10-25 |
| [ADR-061](decisions/0061-kartograf-data-output.md) | Kartograf data output: the store for the cache, plain files for single-use rasters | amended by [ADR-066](decisions/0066-kartograf-store-shared-with-archiwista.md), [ADR-067](decisions/0067-archiwista-sets-as-the-only-kartograf-input.md) and [ADR-079](decisions/0079-soil-groups-from-the-least-permeable-layer.md) | 2026-10-25 |
| [ADR-062](decisions/0062-keep-affine-below-3-until-pyflwdir-release.md) | Keep affine below 3 until pyflwdir releases its fix | closed 2026-12-24: affine 3 with pyflwdir 0.6 | 2026-10-25 |
| [ADR-065](decisions/0065-nogat-visual-identity-and-archiwista-shell.md) | Nogat visual identity and Archiwista's shell instead of glassmorphism panels | superseded in part by [ADR-104](decisions/0104-the-front-end-moves-to-the-front.md) (the front end); amended by [ADR-085](decisions/0085-gugik-and-soilgrids-lines-own-files-and-logs.md), [ADR-086](decisions/0086-admin-panel-on-the-nogat-kit.md), [ADR-089](decisions/0089-shared-base-maps-from-the-nogat-kit.md), [ADR-090](decisions/0090-charts-on-the-nogat-kit.md), [ADR-092](decisions/0092-the-map-on-maplibre-gl-js.md) and [ADR-093](decisions/0093-english-identifiers.md) (the guide at /guide/) | 2026-11-01 |
| [ADR-066](decisions/0066-kartograf-store-shared-with-archiwista.md) | The Kartograf store shared with Archiwista | superseded in part by [ADR-067](decisions/0067-archiwista-sets-as-the-only-kartograf-input.md); amended by [ADR-095](decisions/0095-a-project-store-without-root-is-this-hosts-store.md) (`KARTOGRAF_ROOT` for a project store without `root`) | 2026-11-02 |
| [ADR-067](decisions/0067-archiwista-sets-as-the-only-kartograf-input.md) | Archiwista's sets as the only Kartograf input of the shared store | amended by [ADR-079](decisions/0079-soil-groups-from-the-least-permeable-layer.md), [ADR-087](decisions/0087-a-sheet-missing-at-the-run-resolution-from-a-finer-nmt-of-the-set.md), [ADR-093](decisions/0093-english-identifiers.md) (the area under `areas/` or `obszary/`) and [ADR-095](decisions/0095-a-project-store-without-root-is-this-hosts-store.md) (a store without `root` is this host's) | 2026-11-02 |
| [ADR-068](decisions/0068-handoff-to-hydrolog-built-by-the-api.md) | The hand-off to Hydrolog is built by the API | amended by [ADR-069](decisions/0069-pmaxtp-watershed-mean-by-thiessen-polygons.md) and [ADR-093](decisions/0093-english-identifiers.md) (`hyetograph_type`, Hydrolog 0.11.1) | 2026-11-04 |
| [ADR-069](decisions/0069-pmaxtp-watershed-mean-by-thiessen-polygons.md) | The PMAXTP design depth is the watershed mean by Thiessen polygons; an optional areal reduction factor of the user | superseded by [ADR-099](decisions/0099-the-users-design-depth-replaces-pmaxtp.md) (the areal reduction factor stays) | 2026-11-05 |
| [ADR-070](decisions/0070-flow-path-heads-measured-in-preprocessing.md) | Flow path heads, overland segments and channel sources measured in preprocessing | accepted | 2026-11-05 |
| [ADR-071](decisions/0071-pgw-units-and-boundary-event-routing.md) | PGW ownership with cell-level boundary-event routing, not cycle merging | accepted, amended 2026-11-07 | 2026-11-06 |
| [ADR-072](decisions/0072-stream-smoothing-follows-the-digitized-direction.md) | The stream smoothing follows the digitized direction and descends strictly | amended by [ADR-077](decisions/0077-burned-lines-flow-the-way-of-their-watercourse.md) | 2026-11-07 |
| [ADR-073](decisions/0073-fill-enclosed-nodata.md) | Nodata that the DEM encloses is interpolated before the fill, on request | accepted | 2026-11-07 |
| [ADR-074](decisions/0074-land-cover-from-the-bdot10k-partition-and-its-attributes.md) | The land cover is the BDOT10k partition split by its attributes, with the industrial complexes cut out of it | amended by [ADR-078](decisions/0078-wetlands-are-soil-group-d-and-lawns-are-open-space.md) | 2026-11-08 |
| [ADR-075](decisions/0075-cn-of-soil-cover-complexes.md) | The CN is that of the soil-cover complexes, from Hydrolog's TR-55 table | amended 2026-11-09, amended by [ADR-078](decisions/0078-wetlands-are-soil-group-d-and-lawns-are-open-space.md), [ADR-079](decisions/0079-soil-groups-from-the-least-permeable-layer.md) and [ADR-097](decisions/0097-one-rule-of-soil-group-and-curve-number.md) | 2026-11-08 |
| [ADR-076](decisions/0076-bootstrap-refuses-nmt-sheets-that-leave-the-area-uncovered.md) | The bootstrap refuses NMT sheets that leave the area, or a hole of their mosaic, uncovered | accepted | 2026-11-09 |
| [ADR-077](decisions/0077-burned-lines-flow-the-way-of-their-watercourse.md) | A burned line flows the way of its watercourse: to its mouth, else down the DEM of the whole watercourse | accepted | 2026-11-09 |
| [ADR-078](decisions/0078-wetlands-are-soil-group-d-and-lawns-are-open-space.md) | Wetlands are hydrologic soil group D; the grass of sports and recreation complexes and airports is open space | accepted | 2026-11-10 |
| [ADR-079](decisions/0079-soil-groups-from-the-least-permeable-layer.md) | The soil groups are those of the least permeable SoilGrids layer of 0–100 cm | accepted | 2026-11-10 |
| [ADR-080](decisions/0080-network-delineation-at-control-points.md) | A network of subcatchments, reaches and junctions delineated at control points | accepted, amended 2026-11-11 (seven times), noted 2026-11-11 (an option of „Wybierz zlewnię”); amended by [ADR-091](decisions/0091-api-v1-command-catalog-envelopes-and-jobs.md) (a job of `network delineate`) | 2026-11-10 |
| [ADR-081](decisions/0081-network-preview-on-the-catchment-graph.md) | The network composed on the catchment graph, its characteristics on confirmation | accepted, amended 2026-11-11; amended by [ADR-091](decisions/0091-api-v1-command-catalog-envelopes-and-jobs.md) (`POST /api/v1/network/preview`) | 2026-11-11 |
| [ADR-082](decisions/0082-nogat-kit-menu-and-handoff.md) | Nogat's app menu and hand-off: the GUIs from HYDROGRAF_GUI, the kit through one module | superseded by [ADR-104](decisions/0104-the-front-end-moves-to-the-front.md) (its menu); amended by [ADR-084](decisions/0084-public-service-terms-limit-and-statistics.md), [ADR-086](decisions/0086-admin-panel-on-the-nogat-kit.md), [ADR-093](decisions/0093-english-identifiers.md) (the guide at /guide/) and [ADR-094](decisions/0094-social-preview-of-the-start-page.md) (`nogat/nogat.json`, the social preview image); amended 2026-11-21 (the files named by Nogat's rule) | 2026-11-12 |
| [ADR-083](decisions/0083-provider-attribution-in-every-product.md) | The providers' lines in every product: one module, the responses, the hand-off and the exports | accepted, amended 2026-11-13 (one strip on screen; the terms linked, not restated) and 2026-11-25 (an own series from Obserwator's series export carries IMGW-PIB's or ČHMÚ's lines); amended by [ADR-085](decisions/0085-gugik-and-soilgrids-lines-own-files-and-logs.md); superseded in part by [ADR-096](decisions/0096-external-analysis-results-withdrawn.md) (decision 4, the lines of the results manifest); amended by [ADR-099](decisions/0099-the-users-design-depth-replaces-pmaxtp.md) (no PMAXTP lines) | 2026-11-13 |
| [ADR-084](decisions/0084-public-service-terms-limit-and-statistics.md) | Hydrograf as a public service: the regulamin, the request limit in the app, logs without addresses, daily totals and a form without contact | superseded in part by [ADR-104](decisions/0104-the-front-end-moves-to-the-front.md) (the regulamin, the pages); accepted, amended 2026-11-13 (kit 0.6.0) and 2026-11-14 (no footer); amended by [ADR-085](decisions/0085-gugik-and-soilgrids-lines-own-files-and-logs.md) (logs, blocks), [ADR-086](decisions/0086-admin-panel-on-the-nogat-kit.md) (admin paths), [ADR-091](decisions/0091-api-v1-command-catalog-envelopes-and-jobs.md) (the client's address from X-Forwarded-For, the job limit), [ADR-093](decisions/0093-english-identifiers.md) (the regulamin at /terms.html) and [ADR-094](decisions/0094-social-preview-of-the-start-page.md) (the start page answered by the API with its Open Graph tags); amended by [ADR-099](decisions/0099-the-users-design-depth-replaces-pmaxtp.md) (no block `pmaxtp`) | 2026-11-13 |
| [ADR-085](decisions/0085-gugik-and-soilgrids-lines-own-files-and-logs.md) | GUGiK's and ISRIC's lines on every product, the orthophoto of GUGiK, no remote scripts, the logs of ECO-066 | accepted; amended by [ADR-089](decisions/0089-shared-base-maps-from-the-nogat-kit.md) (the orthophoto from Nogat's catalogue, the blocks) and [ADR-092](decisions/0092-the-map-on-maplibre-gl-js.md) (MapLibre GL JS the map's one library) | 2026-11-13 |
| [ADR-086](decisions/0086-admin-panel-on-the-nogat-kit.md) | The admin panel on Nogat's kit: /admin/, the core API and Hydrograf's sections | superseded in part by [ADR-104](decisions/0104-the-front-end-moves-to-the-front.md) (the kit's panel); accepted, erratum 2026-12-14 (an unknown admin address checks the key first, Nogat DEV-15.20); amended by [ADR-089](decisions/0089-shared-base-maps-from-the-nogat-kit.md) (the area map's base map and `img-src`), [ADR-091](decisions/0091-api-v1-command-catalog-envelopes-and-jobs.md) (the admin API at /api/v1/admin/) and [ADR-092](decisions/0092-the-map-on-maplibre-gl-js.md) (the area map on MapLibre, its page's CSP) | 2026-11-14 |
| [ADR-087](decisions/0087-a-sheet-missing-at-the-run-resolution-from-a-finer-nmt-of-the-set.md) | A sheet the source lacks at the run's resolution comes from a finer NMT of the set | accepted | 2026-11-15 |
| [ADR-088](decisions/0088-lutz-jg-at-request-time-and-the-euler-ii-curve-scaled-by-the-areal-reduction-factor.md) | Lutz's Jg measured at request time on the traced flow path; Euler II's PMAXTP curve scaled by the areal reduction factor | accepted 2026-12-24; point 3 superseded by [ADR-099](decisions/0099-the-users-design-depth-replaces-pmaxtp.md) | 2026-11-21 |
| [ADR-089](decisions/0089-shared-base-maps-from-the-nogat-kit.md) | The base maps from Nogat's kit: its catalogue, its switcher, the settings and a static CSP | superseded by [ADR-104](decisions/0104-the-front-end-moves-to-the-front.md); accepted; amended by [ADR-092](decisions/0092-the-map-on-maplibre-gl-js.md) (drawn by the kit's `maplibreBasemap`, the CSP) | 2026-11-25 |
| [ADR-090](decisions/0090-charts-on-the-nogat-kit.md) | The charts on Nogat's kit: nogat-chart.js instead of Chart.js | superseded by [ADR-104](decisions/0104-the-front-end-moves-to-the-front.md); accepted | 2026-11-25 |
| [ADR-091](decisions/0091-api-v1-command-catalog-envelopes-and-jobs.md) | The API at /api/v1: a command catalog, result envelopes and jobs | accepted, erratum 2026-12-14 (an unknown path is 404, never the start page, Nogat DEV-15.20); amended by [ADR-099](decisions/0099-the-users-design-depth-replaces-pmaxtp.md) (`precipitation depth` removed, the depth in `hydrograph generate`) | 2026-11-25 |
| [ADR-092](decisions/0092-the-map-on-maplibre-gl-js.md) | The map on MapLibre GL JS 6.14.0 instead of Leaflet | superseded in part by [ADR-104](decisions/0104-the-front-end-moves-to-the-front.md) (the map); accepted | 2026-11-25 |
| [ADR-093](decisions/0093-english-identifiers.md) | English identifiers: the guide at /guide/, the terms at /terms.html, Archiwista's `areas/`, the public names with `hyetograph` | superseded in part by [ADR-104](decisions/0104-the-front-end-moves-to-the-front.md) (the pages' addresses); accepted | 2026-12-02 |
| [ADR-094](decisions/0094-social-preview-of-the-start-page.md) | The start page's social preview: Open Graph tags, their address from `[nogat] gui` | superseded by [ADR-104](decisions/0104-the-front-end-moves-to-the-front.md); accepted, erratum 2026-12-14 (no fallback to the start page) | 2026-12-02 |
| [ADR-095](decisions/0095-a-project-store-without-root-is-this-hosts-store.md) | A project's Kartograf store without `root` is this host's store | accepted | 2026-12-12 |
| [ADR-096](decisions/0096-external-analysis-results-withdrawn.md) | The results of external analyses are withdrawn until they return with their own plan | accepted | 2026-12-15 |
| [ADR-097](decisions/0097-one-rule-of-soil-group-and-curve-number.md) | One rule of soil group and curve number: Hydrolog's table, the nearest group in a gap, no CN without soil data | accepted | 2026-12-24 |
| [ADR-098](decisions/0098-the-api-is-no-administrator-of-the-database.md) | Containers without root, and an API that is no administrator of the database | accepted | 2026-12-24 |
| [ADR-099](decisions/0099-the-users-design-depth-replaces-pmaxtp.md) | The user's design depth replaces PMAXTP | accepted | 2026-12-24 |
| [ADR-100](decisions/0100-the-maps-layers-as-ogc-api-tiles.md) | The map's layers as collections of OGC API – Tiles: a collection per threshold, the land cover, the terrain | proposed | 2026-12-24 |
| [ADR-101](decisions/0101-the-server-behind-a-front-and-its-keys.md) | The server behind a front: its clients' keys, the trusted proxy, the hosts, no CORS, every credential from a file | accepted | 2026-12-24 |
| [ADR-102](decisions/0102-the-operators-routes-under-api-admin.md) | The operator's routes (resources, cleanup, DEM processing, sewer network) under `/api/admin/` | accepted | 2026-12-24 |
| [ADR-103](decisions/0103-the-maps-layers-for-another-page.md) | The map's layers for a page of another server: commands and collections; the sewer network only at the operator's word | accepted | 2026-12-24 |
| [ADR-104](decisions/0104-the-front-end-moves-to-the-front.md) | The front end moves to the front; Hydrograf computes and keeps the operator's page | accepted | 2026-12-24 |
| [ADR-105](decisions/0105-the-origin-of-the-loaded-data.md) | The origin of the loaded data: a row for each file, written with the rows, and `provenance list` | accepted | 2026-12-24 |

ADR-043 was never written (the number was skipped). ADR-055 and ADR-056 (the traffic
dashboard behind Basic Auth, then limited to the local network, both 2026-08-07) were
withdrawn with the dashboard on 2026-08-08; their text is in git (`git show
b7605de:docs/DECISIONS.md`). ADR-063 and ADR-064 are not used: they were reserved for the
Kartograf work when [ADR-065](decisions/0065-nogat-visual-identity-and-archiwista-shell.md) was numbered.

---

## ADR-001: Graf w bazie zamiast rastrow runtime

> **Amended by ADR-021 (2026-02-13) and ADR-028 (2026-02-17):** the graph of runtime is the
> graph of the sub-catchments of `stream_catchments`, which the API holds in memory (ADR-021,
> ADR-022); the graph of DEM cells in PostGIS (`flow_network`) is gone (ADR-028).

**Data:** 2026-01-14
**Status:** Przyjeta

**Kontekst:** Operacje rastrowe sa zbyt wolne (> 30s) i wymagaja przesylania duzych plikow. Potrzebna byla architektura pozwalajaca na szybkie obliczenia runtime.

**Opcje:**
- A) Rastry w runtime — kazde zapytanie przetwarza NMT od nowa
- B) Preprocessing NMT raz → graf punktow w PostGIS, runtime: tylko SQL queries

**Decyzja:** Opcja B. Jednorazowy preprocessing NMT do grafu punktow w PostGIS. Runtime wykonuje tylko zapytania SQL.

**Konsekwencje:**
- Szybkie obliczenia (< 10s)
- Male przesyly sieciowe (GeoJSON ~ 100KB)
- Jednorazowy preprocessing (kilka godzin)
- Wymaga PostgreSQL z PostGIS

---

## ADR-002: Monolityczna aplikacja FastAPI

**Data:** 2026-01-14
**Status:** Przyjeta

**Kontekst:** MVP dla 10 uzytkownikow, deployment na pojedynczym serwerze. Trzeba bylo zdecydowac miedzy monolitem a microservices.

**Opcje:**
- A) Microservices — osobne serwisy dla watershed, hydrograph, preprocessing
- B) Jedna aplikacja FastAPI + jedna baza danych

**Decyzja:** Opcja B. Jedna aplikacja FastAPI z modulowa struktura wewnetrzna.

**Konsekwencje:** Prostsze deployment i debugging. Nizsza latencja (brak network calls). Trudniejsze skalowanie w przyszlosci (ale wystarczajace dla MVP).

---

## ADR-003: Leaflet.js zamiast Google Maps

> **Superseded by [ADR-092](decisions/0092-the-map-on-maplibre-gl-js.md) (2026-11-25):** the map is MapLibre GL JS 6.14.0's (vendored, the
> same version as Obserwator's and Archiwista's); Leaflet and its plugins are gone.

**Data:** 2026-01-14
**Status:** Przyjeta

**Kontekst:** Potrzeba interaktywnej mapy z mozliwoscia wyboru punktu i wyswietlania granic zlewni.

**Opcje:**
- A) Google Maps API — potezne, ale platne i zamkniete
- B) Leaflet.js z podkladem OpenStreetMap — open-source, darmowy

**Decyzja:** Opcja B. Leaflet.js z OSM tiles.

**Konsekwencje:** Open-source, darmowy, lekki (40KB gzipped). Bogaty ekosystem pluginow. Wymaga samodzielnego hostingu tiles lub uzycie OSM.

---

## ADR-004: Hietogram Beta zamiast blokowego

**Data:** 2026-01-14
**Status:** Przyjeta

**Kontekst:** Hietogram blokowy jest zbyt uproszczony — zaklada rownomierne rozlozenie opadu w czasie, co daje nierealistyczne wyniki dla dlugich zdarzen.

**Opcje:**
- A) Hietogram blokowy — prosty, ale nierealistyczny
- B) Rozklad Beta (alpha=2, beta=5) — asymetryczny, realistyczny rozklad opadu

**Decyzja:** Opcja B. Rozklad Beta z parametrami (2, 5) dla realistycznego rozkladu opadu.

**Konsekwencje:** Bardziej realistyczny hydrogram. Sprawdzony w literaturze. Wymaga SciPy (dodatkowa zaleznosc).

---

## ADR-005: Docker Compose dla deployment

**Data:** 2026-01-14
**Status:** Przyjeta

**Kontekst:** Potrzeba powtarzalnego i izolowanego srodowiska (PostgreSQL + PostGIS + FastAPI + Nginx).

**Opcje:**
- A) Natywna instalacja — szybka, ale trudna do odtworzenia
- B) Docker Compose — konteneryzacja calego stacku

**Decyzja:** Opcja B. Konteneryzacja z Docker Compose (db + api + nginx).

**Konsekwencje:** Environment parity (dev = production). Latwe deployment na nowym serwerze. Izolacja zaleznosci. Wymaga Docker na serwerze.

---

## ADR-006: COPY zamiast INSERT dla importu DEM

> **Superseded by ADR-028 (2026-02-17):** the table `flow_network` that this import filled is
> gone, and the import with it. COPY stays the bulk load of the stream tables
> (`core/db_bulk.py`).

**Data:** 2026-01-20
**Status:** Przyjeta

**Kontekst:** Import 5M rekordow NMT do flow_network trwal ~102 min (INSERT + UPDATE). Wazne gardlo calego preprocessingu.

**Opcje:**
- A) Individual INSERT — 2,644 rec/s
- B) executemany — 3,196 rec/s (1.2x)
- C) COPY FROM — 55,063 rec/s (21x)

**Decyzja:** Opcja C. PostgreSQL COPY FROM z plikiem CSV.

**Konsekwencje:** Import przyspieszony 27x (z ~102 min do ~3.8 min). Wymaga tymczasowego pliku CSV. Mniejsze zuzycie RAM niz executemany.

---

## ADR-007: Reverse trace zamiast iteracji po head cells

**Data:** 2026-01-20
**Status:** Przyjeta

**Kontekst:** Funkcja find_main_stream iterowala po wszystkich head cells (835k dla zlewni 2.24 km²) — trwalo ~246s.

**Opcje:**
- A) Iteracja po head cells — kompletna, ale O(n) po wszystkich headach
- B) Reverse trace — od ujscia podazaj za max flow_accumulation do zrodla

**Decyzja:** Opcja B. Reverse trace — od outlet podazaj w gore po max accumulation.

**Konsekwencje:** Przyspieszenie 330x (z ~246s do ~0.74s). Rezultat identyczny — glowny ciek ma zawsze max accumulation. Prostsza implementacja.

---

## ADR-008: Bezposrednia zaleznosc IMGWTools

> **Amended by [ADR-060](decisions/0060-pin-producer-heads-by-commit.md) (2026-10-25):** the producer is pinned by commit, not by a branch or a
> tag; it is now Obserwator (package `obserwator`, `backend/pyproject.toml`).

**Data:** 2026-01-21
**Status:** Przyjeta

**Kontekst:** Poczatkowo dane opadowe IMGW byly pobierane reczne. IMGWTools v2.1.0 oferuje programowy dostep.

**Opcje:**
- A) Reczne pobieranie + import CSV — dziala, ale wymaga interwencji czlowieka
- B) Bezposrednia zaleznosc od IMGWTools — automatyczne pobieranie w pipeline

**Decyzja:** Opcja B. IMGWTools jako bezposrednia zaleznosc (GitHub, branch develop).

**Konsekwencje:** Automatyczny dostep do danych opadowych. Zaleznosc na branchu develop moze powodowac niestabilnosc — pin do tagu po stabilizacji.

---

## ADR-009: Migracja black+flake8 na Ruff

> **Amended by [ADR-058](decisions/0058-adopt-nogat-standard-2-1.md) (2026-10-25):** the rule set is `E F W I UP B SIM C4 D` with NumPy
> docstrings (DEV-7.2) and `ruff format` sets the style (DEV-7.1).

**Data:** 2026-02-07
**Status:** Przyjeta

**Kontekst:** Workspace ma zunifikowane standardy, ktore wymagaja ruff. Hydrograf uzywal black (formatter) + flake8 (linter) — dwa osobne narzedzia.

**Opcje:**
- A) Zostawic black + flake8 — dziala, ale niezgodne ze standardem workspace
- B) Migrowac na ruff — jedno narzedzie (linter + formatter), konfiguracja w pyproject.toml

**Decyzja:** Opcja B. Migracja na ruff. Usunieto `[tool.black]` i `[tool.flake8]` z pyproject.toml. Dodano `[tool.ruff]` z regulami `E, F, I, UP, B, SIM`.

**Konsekwencje:** Jedno narzedzie zamiast dwoch. Konfiguracja w jednym pliku. Zgodnosc ze standardem workspace.

---

## ADR-010: Kondensacja PROGRESS.md z 975 do ~75 linii

**Data:** 2026-02-07
**Status:** Przyjeta

**Kontekst:** PROGRESS.md narastal kumulatywnie. Wiekszosc tresci byla nieaktualna. Plik nie pelnil roli "gdzie jestem teraz".

**Opcje:**
- A) Zostawic — pelna historia, ale trudna do nawigacji (975 linii)
- B) Skondensowac do 4 sekcji (status, checkpointy, ostatnia sesja, backlog)
- C) Jak B, ale historia sesji zachowana w git

**Decyzja:** Opcja C. PROGRESS.md = biezacy stan (~75 linii). Historia pozostaje w git history. [CHANGELOG.md](CHANGELOG.md) pokrywa zmiany per-release.

**Konsekwencje:** Agent AI czyta PROGRESS.md i od razu wie co robic. Szczegoly historyczne dostepne przez `git log` i `git show`.

**Update 2026-12-14 (Nogat ECO-116):** the progress note is kept outside the repository.

---

## ADR-011: .venv jako podstawowe srodowisko deweloperskie

> **Amended by [ADR-058](decisions/0058-adopt-nogat-standard-2-1.md) (2026-10-25):** uv manages the environment from `backend/uv.lock`
> (`uv sync --locked`); the development tools are the `dev` dependency group and
> `backend/requirements.txt` is gone.

**Data:** 2026-02-07
**Status:** Przyjeta

**Kontekst:** Docker Compose prezentowany jako glowne srodowisko dev, ale w praktyce testy, linting i skrypty CLI juz dzialaly przez .venv. Jedyny potrzebny serwis Docker = PostGIS. Dodatkowo requirements.txt zawieralo przestarzale dev deps (black, flake8) mimo migracji na ruff (ADR-009).

**Opcje:**
- A) Zostawic Docker Compose jako primary — wymaga budowania obrazu po kazdej zmianie
- B) .venv + docker compose up -d db — szybki cykl dev, Docker dla pelnego stacku

**Decyzja:** Opcja B. .venv = development, Docker = testowanie pelnego stacku i produkcja. Dev deps przeniesione do pyproject.toml [project.optional-dependencies]. requirements.txt zawiera tylko runtime deps (Dockerfile instaluje lekki obraz).

**Konsekwencje:** Szybszy cykl dev (brak rebuild obrazu). Wymaga Python 3.12+ na hoscie. Zgodnosc z wzorcem Kartograf. Czysty podzial runtime/dev dependencies.

---

## ADR-012: Migracja z pysheds na pyflwdir (Deltares)

**Data:** 2026-02-07
**Status:** Przyjeta

**Kontekst:** pysheds zwraca nieudokumentowane wartosci fdir (-1, -2) dla pitow i nierozwiazanych platow, co powoduje broken stream chains w flow_network (233 przy E2E). Fix wymaga dodatkowych krokow (fill_internal_sinks). Ponadto pysheds ma 10 zaleznosci i wymaga tymczasowego pliku GeoTIFF na dysku.

**Opcje:**
- A) Zostawic pysheds z fix_internal_sinks — dziala, ale 233 broken streams i duzo workaroundow
- B) pyflwdir (Deltares, MIT) — 3 zaleznosci (numpy, numba, scipy — juz w projekcie), praca na numpy arrays, Wang & Liu 2006

**Decyzja:** Opcja B. Nowa funkcja `process_hydrology_pyflwdir()` zastepuje `process_hydrology_pysheds()`. Jedno wywolanie `fill_depressions()` zastepuje 5 krokow pysheds. `fix_internal_sinks()` zachowane jako safety net.

**Konsekwencje:**
- Broken streams: 233 → 1 (jedyny to efekt brzegowy)
- Max accumulation: 1,067,456 → 1,823,073 (+71% — lepsza ciaglosc sieci)
- Pipeline 17% szybciej (173s vs 208s)
- Brak temp file (pysheds wymaga GeoTIFF na dysku)
- Mniej zaleznosci (3 vs 10)

---

## ADR-013: Wypalanie ciekow w DEM (stream burning)

> **Amended by ADR-041 (2026-03-18):** the streams are burned 2 m deep and then smoothed to
> descend monotonically (since [ADR-072](decisions/0072-stream-smoothing-follows-the-digitized-direction.md) and [ADR-077](decisions/0077-burned-lines-flow-the-way-of-their-watercourse.md) in the direction of their watercourse).

**Data:** 2026-02-07
**Status:** Przyjeta

**Kontekst:** Cieki wyznaczone wylacznie z akumulacji przeplywu (threshold na flow accumulation) moga odchodzic od rzeczywistych w obszarach plaskich lub z niskiej jakosci NMT. Dostepna jest warstwa BDOT10k z rzeczywista siecia rzeczna.

**Opcje:**
- A) Tylko DEM-derived — cieki wyznaczane wylacznie z akumulacji, brak korekty
- B) Stream burning AGREE — zaawansowany algorytm (Hellweger 1997), wymaga bufora i wygładzania
- C) Stream burning proste — obnizenie DEM o stala wartosc wzdluz znanych ciekow

**Decyzja:** Opcja C. Proste obnizenie DEM o stala wartosc (domyslnie 5m) wzdluz ciekow z GeoPackage. Rasteryzacja ciekow na siatke DEM za pomoca `rasterio.features.rasterize(all_touched=True)`, nastepnie `dem[stream_mask] -= burn_depth`.

**Konsekwencje:**
- Lepsza zgodnosc wyznaczonych ciekow z BDOT10k w obszarach plaskich
- Narzut obliczeniowy ~2-3s (rasteryzacja + odejmowanie)
- Opcjonalne — aktywowane flaga `--burn-streams <path.gpkg>`
- Domyslna glebokosc 5m (konfigurowalna `--burn-depth`)
- Wypalanie przed depression filling (pyflwdir) — depresje po wypalaniu sa wypelniane normalnie
- Usuniecie warstwy `02b_inflated` (zbedna po migracji na pyflwdir)

---

## ADR-014: Rozszerzenie parametrow morfometrycznych i analiz rastrowych

**Data:** 2026-02-07
**Status:** Przyjeta

**Kontekst:** Hydrograf (v0.3.0) obliczal podstawowe parametry morfometryczne (area, perimeter, length, elevation, slope, CN). Brakowalo wskaznikow ksztaltu zlewni (Kc, Rc, Re, Ff), wskaznikow rzezbowych (Rh, HI, krzywa hipsometryczna), wskaznikow sieci rzecznej (Dd, Fs, Rn, max Strahler) oraz dodatkowych warstw rastrowych (aspect, TWI, Strahler stream order). Brak wektoryzacji ciekow jako LineString w bazie.

**Opcje:**
- A) Minimalna rozbudowa — tylko wskazniki ksztaltu (obliczane z istniejacych danych)
- B) Pelna rozbudowa — nowe rastery (aspect, TWI, Strahler), wektoryzacja ciekow, 15 nowych parametrow morfometrycznych, krzywa hipsometryczna
- C) Rozbudowa z zewnetrzna biblioteka (SAGA GIS / WhiteboxTools) — wiecej wskaznikow, ale nowa zaleznosc

**Decyzja:** Opcja B. Pelna rozbudowa z wykorzystaniem istniejacych narzedzi (pyflwdir, scipy, numpy). Implementacja w 4 etapach: (1) nowe rastery, (2) wektoryzacja ciekow, (3) parametry morfometryczne, (4) rozszerzenie API.

**Konsekwencje:**
- 3 nowe warstwy rastrowe: `07_stream_order.tif` (Strahler), `08_twi.tif` (TWI), `09_aspect.tif`
- Wektoryzacja ciekow z DEM jako LineString w `stream_network` (source='DEM_DERIVED')
- Kolumna `strahler_order` w `flow_network` (migracja 003)
- 11 nowych pol Optional w `MorphometricParameters` (backward compatible)
- Krzywa hipsometryczna dostepna opcjonalnie (`include_hypsometric_curve=true`)
- Nowe wskazniki obliczane z istniejacych danych — brak dodatkowych zaleznosci
- Wskazniki sieci (Dd, Fs, Rn) wymagaja wektoryzacji ciekow w bazie

---

## ADR-015: Ochrona przed resource exhaustion (OOM)

> **Amended by ADR-022 (2026-02-14) and ADR-028 (2026-02-17):** layers 1 and 2 guarded the
> traversal of `flow_network`, which the API no longer queries (ADR-022) and the database no
> longer has (ADR-028); the API traverses the in-memory catchment graph.

**Data:** 2026-02-09
**Status:** Przyjeta

**Kontekst:** Podczas E2E testu (2026-02-08) `traverse_upstream()` zostal wywolany na ujaciu z `flow_accumulation=1,760,000`. Brak jakichkolwiek limitow spowodowal OOM crash (~800-1000 MB peak), co zabilo sesje. Python `.fetchall()` ladowal 1.76M wierszy bez limitu, PostgreSQL mial `statement_timeout=0` (nieograniczony), brak LIMIT w CTE, brak limitow zasobow Docker. Kontener PostGIS nie byl problemem (172 MB, 1.08% RAM) — winny byl proces Python.

**Opcje:**
- A) Tylko LIMIT w CTE — chroni przed duzymi wynikami, ale nie zapobiega dlugim zapytaniom
- B) Wielowarstwowa ochrona: pre-flight check + CTE LIMIT + statement_timeout + Docker limits
- C) Jak B, ale z przetwarzaniem strumieniowym (server-side cursor) — bardziej skomplikowane

**Decyzja:** Opcja B. Cztery warstwy ochrony:
1. Pre-flight check (`check_watershed_size()`) — sprawdzenie `flow_accumulation` ujscia przed CTE (<1ms, PK lookup)
2. LIMIT w rekurencyjnym CTE — ograniczenie wynikow SQL
3. `statement_timeout=30s` w polaczeniu z baza — timeout na poziomie sesji PostgreSQL
4. Docker resource limits — `memory: 2G` (db), `memory: 1G` (api), PostgreSQL tuning

**Konsekwencje:**
- Zlewnie >2M komorek odrzucane natychmiast z czytelnym komunikatem
- Dlugie zapytania przerywane po 30s (API) lub 600s (skrypty CLI)
- Kontenery Docker nie moga wyczerpac calego RAM hosta
- PostgreSQL optymalnie skonfigurowany dla 2 GB kontenera (shared_buffers=512MB, work_mem=16MB)

---

## ADR-016: Przepisanie delineate_subcatchments na pyflwdir.basins()

**Data:** 2026-02-12
**Status:** Przyjeta

**Kontekst:** Pipeline `process_dem.py --thresholds "100,1000,10000,100000"` zostal zabity po ~20 minutach pracy (exit code 144, sygnal 16) podczas delimitacji zlewni czastkowych dla progu 100 m² (najgestszego, 76 596 segmentow).

Przyczyna: funkcja `delineate_subcatchments()` (linie 1687-1770) uzywala podwojnej petli w czystym Pythonie (`for i in range(nrows): for j in range(ncols)`) iterujacej po ~4.9M aktywnych komorkach rastra 20.6M (4737×4358). Dla kazdej nielabelowanej komorki wykonywala sledzenie w dol (trace downstream) tworzac dynamiczna liste `path`. Szacowany czas: 30-60+ minut na jeden prog FA.

Dowody awarii:
- Exit code 144 (128+16) — sygnal od srodowiska hostingowego
- Brak OOM killera w `dmesg` — limit na poziomie sesji, nie kernela
- 1.5 GB swap zajete po awarii — system pod presja pamieciowa
- Transkrypt sesji konczy sie bez odpowiedzi po otrzymaniu bledu — cala sesja przerwana
- Stan bazy: `flow_network` 4.9M rekordow (OK), `stream_network` 397 seg. (tylko prog 100), `stream_catchments` 0, `depressions` 0

**Opcje:**
- A) `scipy.ndimage.watershed_ift` — rozlewanie etykiet strumieniowych po rasterze
- B) `pyflwdir.FlwdirRaster.basins()` — juz zaimportowany w skrypcie, dedykowany do D8
- C) Numba `@njit` — kompilacja istniejacego algorytmu do C

**Decyzja:** Opcja B. `pyflwdir.FlwdirRaster.basins(idxs=stream_idxs, ids=segment_ids)` — propagacja etykiet upstream po grafie D8 w C/Numba (O(n), jedno przejscie). Obiekt `FlwdirRaster` tworzony raz w `process_dem()` i reuzywany. Identyczny algorytm co petla Pythonowa, ale skompilowany.

**Konsekwencje:**
- Pipeline z 4 progami FA ukonczy sie w minutach zamiast godzin
- Brak nowych zaleznosci (pyflwdir juz w requirements.txt)
- Etykiety zgodne z `vectorize_streams()` label raster (ten sam 1-based segment_id)
- `FlwdirRaster` tworzony raz w `process_dem()` (~0.5s) zamiast wielokrotnie w funkcjach

---

## ADR-017: Podzial process_dem.py na moduly core/ i optymalizacja pipeline

**Data:** 2026-02-12
**Status:** Przyjeta

**Kontekst:** Skrypt `process_dem.py` (2843 linii) realizowal caly pipeline przetwarzania DEM jako monolith. Glowne problemy: (1) trudnosc utrzymania i testowania, (2) dwa bottlenecki wydajnosciowe — `vectorize_streams()` ~300s (czyste petle Python po 20M komorkach) i `create_flow_network_records()` ~120s (budowanie 20M dictow, ~490MB RAM), (3) zduplikowane obliczenia gradientow Sobel (slope i aspect niezaleznie). Calkowity czas pipeline: ~22 min.

**Opcje:**
- A) Refaktoryzacja in-place — optymalizacja bez zmiany struktury pliku
- B) Podzial na moduly `core/` + optymalizacja (Numba, NumPy) — lepsze SoC, testowalnosc
- C) Przepisanie na Cython/Rust — maksymalna wydajnosc, ale duzy naklad pracy

**Decyzja:** Opcja B. Podzial `process_dem.py` na 6 modulow w `core/`: `raster_io`, `hydrology`, `morphometry_raster`, `stream_extraction`, `db_bulk`, `zonal_stats`. Orchestrator z re-eksportami dla backward compat. Optymalizacje: (1) wspolne gradienty Sobel, (2) Numba `@njit` dla upstream counting i headwater detection, (3) NumPy wektoryzacja `create_flow_network_tsv()` z bezposrednim TSV do COPY.

**Konsekwencje:**
- `process_dem.py` z 2843 do ~700 linii (orchestrator + re-eksporty)
- 6 nowych modulow `core/` z 85 nowymi testami jednostkowymi
- Numba 0.63.1 — transitive dep od pyflwdir, bez nowej zaleznosci
- Szacowane przyspieszenie: ~22 min → ~6-8 min (vectorize_streams 300s→10s, flow_network 120s→5s)
- Backward compat: re-eksporty w `scripts/process_dem.py`, stare `create_flow_network_records()` zachowane

---

## ADR-018: Optymalizacja PostGIS w workflow — in-memory flow graph + pre-gen tiles

> **Amended by ADR-022 (2026-02-14) and ADR-028 (2026-02-17):** the in-memory flow graph of
> decision 1 left the API (ADR-022), and `core/flow_graph.py` was deleted with `flow_network`
> (ADR-028).

**Data:** 2026-02-12
**Status:** Przyjeta

**Kontekst:** Analiza roli PostGIS w workflow Hydrograf wykazala, ze preprocessing juz pracuje w natywnych formatach rastrowych (numpy/pyflwdir), a DB jest tylko magazynem wynikow. W runtime kluczowe operacje to: (1) `traverse_upstream()` — recursive CTE na 19.7M wierszach (2-5s), (2) MVT tile serving — `ST_AsMVT` per-request (50-200ms), (3) martwy kod DEM tiles (`dem_raster`). PostGIS nie ma kluczowych algorytmow hydrologicznych (fill, fdir, acc, strahler), wiec przeniesienie calego pipeline do PostGIS jest niewykonalne.

**Opcje:**
- A) DB na sam koniec — juz zaimplementowane (preprocessing jest 100% numpy)
- B) Wszystko w PostGIS — niewykonalne (brak 4/5 kluczowych algorytmow)
- C) Optymalizacje hybrydowe:
  - C1: Pre-generacja kafelkow MVT (tippecanoe) — tile serving z ~50-200ms → ~1ms
  - C2: Graf przeplywow in-memory (scipy.sparse) — traverse_upstream z 2-5s → 50-200ms
  - C3: Usunac martwy kod dem_raster — klarownosc kodu
  - C4: Partial index na stream_network dla DEM_DERIVED

**Decyzja:** Opcja C. Cztery optymalizacje hybrydowe:
1. **In-memory flow graph** (`core/flow_graph.py`): ladowanie 19.7M komorek do numpy arrays + scipy sparse CSR matrix przy starcie API. BFS traversal via `scipy.sparse.csgraph.breadth_first_order` (~50-200ms). SQL fallback gdy graf nie zaladowany. API memory limit: 1G → 3G.
2. **Pre-generacja MVT tiles** (`scripts/generate_tiles.py`): eksport GeoJSON + tippecanoe → .mbtiles → .pmtiles. Frontend: auto-detekcja statycznych tiles z fallback na API.
3. **Usuniety martwy kod**: DEM tile endpoint (lines 1-238 z tiles.py), `import_dem_raster.py`, colormap/elevation helpers.
4. **Migracja 009**: partial GIST index na `stream_network WHERE source = 'DEM_DERIVED'`.

**Konsekwencje:**
- `traverse_upstream`: 2-5s → 50-200ms (10-100x przyspieszenie)
- Tile serving: 50-200ms → ~1ms (z pre-gen tiles, wymaga tippecanoe)
- API memory: 1G → 3G (numpy arrays + sparse matrix ~1 GB)
- tiles.py: z 427 do ~200 linii (usuniety DEM raster endpoint)
- Fallback: SQL CTE dziala nadal gdy graf nie zaladowany

---

## ADR-019: Naprawa deduplikacji ciekow multi-threshold

**Data:** 2026-02-12
**Status:** Przyjeta

**Kontekst:** Siec ciekow (`stream_network`) byla pofragmentowana przy wyzszych progach akumulacji (FA). Analiza wykazala, ze `idx_stream_unique` (migracja 002) nie zawieral `threshold_m2` — wszystkie cieki DEM-derived maja `name=NULL` (COALESCE=''), wiec cieki z roznych progow w tym samym miejscu (ten sam geohash) byly traktowane jako duplikaty. `ON CONFLICT DO NOTHING` w `insert_stream_segments()` cicho pomijal "duplikaty". Utrata: 2257 segmentow (26-42% przy wyzszych progach).

**Opcje:**
- A) Dodac `threshold_m2` do unique index — najprostsza zmiana, cieki z roznych progow nie koliduja
- B) Usunac unique index calkowicie — ryzyko prawdziwych duplikatow przy reimporcie
- C) Zmieniac INSERT na upsert — komplikuje logike, nie rozwiazuje problemu indexu

**Decyzja:** Opcja A. Migracja 010: DROP + CREATE idx_stream_unique z `threshold_m2`. Dodano diagnostyke (warning w `insert_stream_segments()` gdy segmenty pominiete) i walidacje (stream vs catchment count per threshold w `process_dem.py`).

**Konsekwencje:**
- Po re-runie pipeline: 82624 → 84872 ciekow (z 84881 catchments)
- Progi 1000/10000/100000 m²: stream == catchment count (idealnie sparowane)
- Prog 100 m²: 9 segmentow odrzuconych przez geohash collision (0.012%) — rozne segmenty o identycznym 12-znakowym geohash (precyzja ~3.7cm przy 1m DEM)
- Przyszle cieki MPHP (z name != NULL) nadal deduplikowane poprawnie
- Zrealizowano 2026-02-12: `alembic upgrade head` (migracje 008-010) + pipeline re-run z `--clear-existing` (17.5 min)

---

## ADR-020: Punkty drenazu w zbiornikach bezodplywowych (BDOT10k)

**Data:** 2026-02-12
**Status:** Przyjeta

**Kontekst:** `pyflwdir_fill_depressions(outlets="edge", max_depth=-1.0)` wypelnia WSZYSTKIE zaglebienia i kieruje wode do krawedzi DEM. Dla jezior bezodplywowych (endorheic) jest to niepoprawne — woda wplywaja do zbiornika, ale nie wyplywa. Zbiornik powinien byc sinkiem w grafie przeplywu.

**Opcje:**
- A) Ignorowac — akceptacja bledu routingu (woda z jeziora plynie do krawedzi rastra)
- B) Post-processing fdir — reczna korekta flow direction po pyflwdir (skomplikowane, podatne na bledy)
- C) Pre-processing DEM — wstrzykniecie NoData w punkcie drenazu przed pyflwdir, aby pyflwdir traktowal go jako lokalny outlet

**Decyzja:** Opcja C. Dwuetapowy algorytm:
1. **Klasyfikacja** (`classify_endorheic_lakes()`): analiza topologii ciekow BDOT10k (OT_PTWP_A + OT_SWRS_L/SWKN_L/SWRM_L) + porownanie elewacji DEM (far_end vs near_end). Brak ciekow lub tylko doplywy → bezodplywowy. Przynajmniej 1 odplyw → przeplywowy.
2. **Wstrzykniecie NoData** po `fill_internal_nodata_holes()`, przed `pyflwdir_fill_depressions()` — pyflwdir traktuje NoData jako outlet, routuje wode do drain point.

**Konsekwencje:**
- Zbiorniki bezodplywowe staja sie poprawnymi sinkami w grafie przeplywu
- Wymaga BDOT10k GPKG z warstwami OT_PTWP_A + OT_SWRS_L/SWKN_L/SWRM_L (pobierane przez Kartograf)
- Opcjonalne — aktywowane automatycznie gdy `--burn-streams` wskazuje na GPKG z warstwami wodnymi
- Drain points wstrzykiwane PO fill_holes (inaczej zostana wypelnione) i PRZED pyflwdir
- Komórki wskazujace na drain point dostaja `downstream_id = NULL` w flow_network (sink)
- Diagnostyka w logach: `endorheic: N, exorheic: M, drain_points: N`

---

## ADR-021: Graf zlewni czastkowych zamiast rastrowych operacji runtime

**Data:** 2026-02-13
**Status:** Przyjeta

**Kontekst:** Endpoint `select-stream` dzialal na poziomie rastra (19.7M komorek): BFS po `flow_network` → budowanie granicy z pikseli → szukanie zlewni czastkowych wewnatrz granicy → obliczanie statystyk z komorek. Zlewnie czastkowe (~87k) juz istnialy jako gotowe poligony — operacje rastrowe w runtime byly niepotrzebne.

**Opcje:**
- A) Zostawic raster-based flow — dziala, ale wolne (200ms-5s) i zlozne architektonicznie
- B) Graf zlewni czastkowych in-memory (~87k wezlow) z pre-computed stats — zero operacji rastrowych w runtime

**Decyzja:** Opcja B. Nowy modul `core/catchment_graph.py` — in-memory graf (~8 MB) zaladowany przy starcie API. Flow: klik → `ST_Contains` na `stream_catchments` → BFS po grafie → agregacja pre-computed stats z numpy arrays → `ST_Union` poligonow dla granicy.

Nowe kolumny w `stream_catchments` (migracja 012): `downstream_segment_idx`, `elevation_min_m`, `elevation_max_m`, `perimeter_km`, `stream_length_km`, `elev_histogram` (JSONB — histogram wysokosci ze stalym interwalem 1m, mergowalny).

Pipeline: `compute_downstream_links()` wyznacza graf connectivity (follow fdir 1 komorke z outlet kazdego segmentu), `zonal_min`/`zonal_max`/`zonal_elevation_histogram` obliczaja pre-computed stats.

**Konsekwencje:**
- `select-stream`: ~200ms-5s → ~5-50ms (10-100x przyspieszenie)
- API memory: +8 MB (vs 1 GB flow graph — marginalny narzut)
- Krzywa hipsometryczna z mergowania histogramow (O(k) per catchment, k≈20 bins)
- Wymaga re-runu pipeline (nowe kolumny w `stream_catchments`)
- Endpoint `select-stream` calkowicie przepisany — brak zaleznosci od flow graph i operacji rastrowych
- 19 nowych testow jednostkowych (`test_catchment_graph.py`), 8 testow integracyjnych zaktualizowanych

---

## ADR-022: Eliminacja FlowGraph z runtime API

**Data:** 2026-02-14
**Status:** Przyjeta

**Kontekst:** API ladowalo FlowGraph (~19.7M komorek, ~1 GB RAM, ~90s startup) do pamieci przy starcie serwera, mimo ze CatchmentGraph (~87k wezlow, ~8 MB, ~3s) juz dostarczal te same dane w formie zagregowanej (ADR-021). FlowGraph byl redundantny — endpointy `delineate-watershed`, `generate-hydrograph` i `select-stream` wszystkie mogly korzystac z CatchmentGraph. Dodatkowo `find_main_stream()` w sciezce FlowGraph zwracal `channel_length=0` (bug — downstream_id=None w pamieci). Endpoint `terrain-profile` wykonywal LATERAL JOIN na 19.67M wierszach `flow_network` — jedyne pozostale runtime-query do tej tabeli.

**Opcje:**
- A) Zostawic FlowGraph obok CatchmentGraph — 1.1 GB RAM, redundantne dane, wolny startup
- B) Usunac FlowGraph z runtime, zastapic CatchmentGraph + rasterio DEM sampling — 40 MB RAM, 3s startup

**Decyzja:** Opcja B. Nowy modul `core/watershed_service.py` z reuzywalnymi funkcjami (wzorzec z `select_stream.py`). Endpointy `watershed.py` i `hydrograph.py` przepisane na CatchmentGraph. Endpoint `profile.py` zmieniony z SQL LATERAL JOIN na bezposredni odczyt z pliku DEM przez rasterio. FlowGraph usuniety z `api/main.py` lifespan — zachowany w `core/flow_graph.py` dla skryptow CLI.

**Konsekwencje:**
- RAM API: ~1.1 GB → ~40 MB (-96%)
- Startup: ~93s → ~3s (-97%)
- Docker memory limit: 3 GB → 512 MB (-83%)
- flow_network runtime queries: 3 endpointy → 0 (-100%)
- Boundary quality: raster polygonize / convex hull → ST_Union pre-computed (lepsza)
- main_stream_geojson: broken (None) → z stream_network (naprawione)
- Profile endpoint: LATERAL JOIN 19.7M → rasterio plik DEM (szybsze, dokladniejsze)
- Legacy functions (find_nearest_stream, traverse_upstream) zachowane w `core/watershed.py` dla skryptow CLI
- Nowy modul `core/watershed_service.py` (~400 linii) — wspolna logika dla 3 endpointow
- 29 nowych testow (25 unit + 4 integracyjne), 548 testow lacznie

---

## ADR-023: Hierarchiczne zlewnie — merge zamiast redundancyjnej ekstrakcji

**Data:** 2026-02-15
**Status:** Zastapiona przez ADR-026

**Kontekst:** Klikniecie na ciek rzedu 5 zawsze zaznaczalo cala zlewnio — niezaleznie od punktu klikniecia. `find_catchment_at_point()` szukalo w progu aktywnym (np. 100000 m², 88 poligonow), wiec klikniecie gdziekolwiek na tym samym cieku trafialo w te sama duza zlewnio. Brak rozdzielczosci miedzy doplywami. Dodatkowy problem: bezposredni `ST_Contains` na punkt klikniecia trafial w hillslope (headwater bez cieku) zamiast w zlewnio cieku.

**Opcje:**
- A) Re-extract streams/catchments z rastra per prog — redundancyjne, wolne, brak hierarchii
- B) Merge fine catchments (prog 100) do wyzszych progow (1000, 10000, 100000) — buduje hierarchie parent->child, traversal na progu 100 daje rozdzielczosc miedzy doplywami

**Decyzja:** Opcja B — hierarchical merge. Nowy modul `core/catchment_merge.py` z algorytmem survivor/absorption/chaining + `simplify()` po `unary_union`. Pipeline buduje prog 100 z rastra, wyzsze progi przez scalanie. Nowa kolumna `parent_segment_idx` w `stream_catchments`. Runtime flow: `find_stream_catchment_at_point()` (snap do cieku, nie hillslope) -> BFS na fine -> `map_to_threshold()` (parent chain) -> `merge_catchment_boundaries()` (single-threshold, pre-computed).

**Konsekwencje:**
- Rozdzielczosc miedzy doplywami — rozne klikniecia na tym samym cieku daja rozne zlewnie
- Szybszy pipeline — 3 mniej iteracji rastrowych (1000, 10000, 100000)
- Single-threshold ST_Union — pre-computed, uproszczone poligony (simplify)
- Dodatkowy koszt: ~8 KB RAM na hierarchie w CatchmentGraph
- Migracja 015: nowa kolumna + indeks (wymaga re-run pipeline)

---

## ADR-024: Precyzyjna selekcja cieku — segmentacja konfluencyjna + fine-threshold BFS

**Data:** 2026-02-15
**Status:** Zastapiona przez ADR-026

**Kontekst:** Klikniecie na ciek zaznaczalo cala zlewnię tego cieku, niezaleznie od miejsca klikniecia. Dwa powody: (1) grube progi (100000 m²) — caly ciek to 1 segment, (2) segmentacja Strahlerem — segmenty lamia sie TYLKO przy zmianie rzedu, wiec ciek rzedu 2 z 5 doplywami rzedu 1 to wciaz 1 segment. Poprzednia proba (branch `feature/f1-fix-hierarchical`) — hierarchiczne scalanie z catchment_merge.py — niepowodzenie z powodu ryzyk kaskadowych bledow danych i kruchej topologii.

**Opcje:**
- A) Hierarchiczne scalanie (catchment_merge.py, migracja 015) — kaskadowe ryzyko, artefakty geometrii
- B) Segmentacja konfluencyjna (preprocessing) + fine-threshold BFS (query) — proste, lokalne zmiany

**Decyzja:** Opcja B. Dwa niezalezne kroki:

1. **Preprocessing — segmentacja konfluencyjna:** Dodanie warunku `upstream_count[nr, nc] > 1` w `vectorize_streams()` obok istniejacego warunku Strahlera. Segmenty lamia sie przy KAZDEJ konfluencji (dwoch lub wiecej doplywow), nie tylko przy zmianie rzedu. Istniejacy mechanizm (junction point, label raster, downstream links) obsluguje to bez zmian.

2. **Query — fine-threshold BFS:** Nowa funkcja `find_stream_catchment_at_point()` snap-to-stream na progu 100 m² (najdrobniejszym). BFS po CatchmentGraph na progu 100 m². Granica z `ST_UnaryUnion(ST_Collect(ST_SnapToGrid(geom, 0.01)))`. Mapowanie na display threshold dla MVT via `map_boundary_to_display_segments()`. Fallback do display threshold gdy brak danych na progu 100.

**Konsekwencje:**
- Segmenty: ~78k → ~120-160k na progu 100 m² (po re-run pipeline)
- CatchmentGraph: ~8 MB → ~16 MB RAM (miesci sie w limicie 512 MB)
- Czas odpowiedzi: ~200-600ms → ~600ms-3s (wiecej segmentow do ST_Union)
- Pipeline runtime: ~15-20 min (bez zmian)
- Schemat DB: bez zmian (zero migracji)
- Wymaga re-run pipeline po zmianach preprocessing
- Backward compatible: fallback do display threshold gdy brak fine danych

---

## ADR-025: Warunkowy prog selekcji cieku — fine BFS tylko dla display_threshold==100

**Data:** 2026-02-16
**Status:** Zastapiona przez ADR-026

**Kontekst:** Po ADR-024 endpoint `select_stream` zawsze wykonywal snap-to-stream i BFS na progu 100 m² (najdrobniejszym), niezaleznie od progu wyswietlanego na mapie. Powodowalo to snap do drobnych doplywow niewidocznych przy grubszych progach (1000, 10000, 100000), koniecznosc ekstremalnego przyblizenia do cieku oraz zwracanie zlewni niezgodnej z widokiem uzytkownika.

**Opcje:**
- A) Zawsze fine BFS (100) — precyzyjne, ale niespojne z widokiem mapy przy grubszych progach
- B) Warunkowe rozgalezienie: fine BFS dla display_threshold==100, snap+BFS na progu wyswietlanym dla pozostalych

**Decyzja:** Opcja B. Warunkowe rozgalezienie w `select_stream.py`:
- `display_threshold == 100`: obecna logika ADR-024 (fine BFS, precyzyjna selekcja miedzykonfluencyjna) bez zmian
- `display_threshold != 100` (1000, 10000, 100000): snap-to-stream i BFS na progu wyswietlanym — spojne z widokiem mapy

**Konsekwencje:**
- Klikniecie na ciek przy progu 10000 snap-uje do cieku widocznego na mapie (nie do drobnego doplywu)
- Brak potrzeby ekstremalnego przyblizenia przy grubszych progach
- Logika cascade merge dziala poprawnie niezaleznie od progu startowego
- Display mapping (`map_boundary_to_display_segments`) dalej aktywne gdy merge_threshold != display_threshold
- Zero zmian w `watershed_service.py`, `catchment_graph.py`, schemacie DB i frontendzie

---

## ADR-026: Selekcja oparta o poligon zlewni (2026-02-16)

> **Amended by ADR-027 (2026-02-17) and ADR-030 (2026-02-24):** ADR-027 put snap-to-stream
> before `ST_Contains` (ADR-039 returned to `ST_Contains` alone); ADR-030 removed the streams
> of the 100 m² threshold that decision 2 kept in `stream_network`.

**Status:** Przyjeta

**Kontekst:** Snap-to-stream (`ST_ClosestPoint`) powodował błędne przypisanie kliknięcia do sąsiedniej zlewni, gdy jej ciek płynął blisko granicy. Próg 100 m² generował 105k zlewni cząstkowych bez praktycznego zastosowania. Geometria poligonów była pikselowa (schodkowe krawędzie z rastra).

**Decyzja:**
1. Selekcja oparta o poligon (`ST_Contains` na `stream_catchments`) zamiast snap-to-stream
2. Usunięcie progu 100 m² ze zlewni cząstkowych (cieki w `stream_network` zostają)
3. Zwiększenie tolerancji simplify geometrii z `cellsize/2` do `cellsize` (1m)
4. Dodanie kolumny `segment_idx` do `stream_network` (migracja 014)
5. `DEFAULT_THRESHOLD_M2 = 1000` (było 100)

**Konsekwencje:**
- ADR-024 (fine-threshold BFS) i ADR-025 (warunkowy próg) stają się nieaktualne
- `stream_catchments`: 117k → ~12k rekordów (po re-run pipeline)
- CatchmentGraph: ~5 MB → <1 MB RAM
- Eliminacja `find_nearest_stream_segment()` i `find_stream_catchment_at_point()` z flow selekcji
- `map_boundary_to_display_segments()` nie jest potrzebna (ten sam próg dla BFS i display)
- Wymaga re-run pipeline

---

## ADR-027: Snap-to-stream zamiast ST_Contains w selekcji cieku (2026-02-17)

> **Superseded by ADR-039 (2026-03-05):** the selection is again the single
> `find_catchment_at_point()` (`ST_Contains`), without snap-to-stream and its fallback chain.

**Status:** Przyjeta (zastepuje mechanizm selekcji z ADR-026)

**Kontekst:** ADR-026 wprowadzil selekcje oparta wylacznie o `ST_Contains(geom, ST_Point(click))` na tabeli `stream_catchments`. Trzy problemy:

1. **Bledna selekcja przy konfluencjach:** Klikniecie blisko granicy zlewni czastkowej moglo trafic w SASIEDNIA zlewnie zamiast tej zawierajacej widoczny ciek. BFS od zlego startu → calkowicie zly wynik.
2. **Bug `id` vs `segment_idx`:** Funkcja `find_nearest_stream_segment()` uzywala kolumny `id` (auto-increment PK) zamiast `segment_idx` (1-based per threshold, migracja 014). Wartosci `id` i `segment_idx` sa ROZNE — lookup w grafie po blednym indeksie zawisze zwracal None.
3. **Martwy kod:** `find_stream_catchment_at_point()` w `watershed_service.py` nigdzie nie uzywany (przywleczony z ADR-024/025).

**Przyczyna glowna problemu #2:** Migracja 014 dodala kolumne `segment_idx` do `stream_network`, ale nie zaktualizowano wszystkich zapytan SQL odwolujacych sie do tej tabeli. Funkcja `find_nearest_stream_segment()` nadal pobierala `id` i zwracala go jako `segment_idx`.

**Opcje:**
- A) Naprawa ST_Contains — uzycie centroidu cieku zamiast punktu klikniecia → nie rozwiazuje problemu bliskosci granicy
- B) Snap-to-stream + graph lookup — ST_Distance na stream_network → segment_idx → O(1) lookup w grafie → BFS. ST_Contains jako fallback

**Decyzja:** Opcja B. Nowy flow selekcji:
1. `find_nearest_stream_segment()` → `ST_DWithin(1000m)` + `ORDER BY ST_Distance` na `stream_network` → zwraca `segment_idx`
2. `cg.lookup_by_segment_idx(threshold, segment_idx)` → O(1) dict lookup → internal graph index
3. Jesli lookup fail → fallback: `cg.find_catchment_at_point()` (ST_Contains)
4. BFS upstream + agregacja stats — bez zmian

Dodatkowo: `verify_graph()` w `CatchmentGraph` — diagnostyka spojnosci grafu przy starcie (per-threshold: nodes, outlets, unique segment_idx).

**Konsekwencje:**
- Eliminacja blednej selekcji przy konfluencjach — uzytkownik klika na WIDOCZNY ciek, system identyfikuje TEN ciek
- Fix bugu `id` vs `segment_idx` — poprawny lookup w grafie
- `verify_graph()` raportuje niespojnosci przy starcie API — wczesne wykrywanie problemow danych
- Usuniety martwy kod `find_stream_catchment_at_point()`
- ST_Contains zachowany jako fallback (klikniecia z dala od ciekow)
- `watershed.py` (delineate) i `hydrograph.py` — BEZ ZMIAN (uzyja ST_Contains poprawnie — uzytkownik klika dowolnie na mape)

**Lekcje na przyszlosc (zapobieganie):**
1. Po kazdej migracji DB (nowa kolumna) — audyt WSZYSTKICH zapytan SQL do tej tabeli
2. Nigdy nie aliasowac nazw kolumn w dict-ach — uzywac nazwy z bazy (`result.segment_idx`, nie `result.id` jako `"segment_idx"`)
3. Testy integracyjne selekcji musza testowac edge cases: klikniecia blisko konfluencji, blisko granicy zlewni
4. Weryfikacja spojnosci danych miedzy tabelami (`stream_network ↔ stream_catchments`) przy starcie
5. Regularne czyszczenie martwego kodu — nieuzywane funkcje maskuja problemy

---

## ADR-028: Eliminacja tabeli flow_network (2026-02-17)

**Status:** Przyjeta
**Kontekst:** Tabela `flow_network` przechowywala dane kazdego piksela DEM (~39.4M wierszy dla 8 arkuszy). Ladowanie trwalo ~17 min (58% pipeline). Zadne API endpoint nie czyta z niej w runtime — wszystkie endpointy korzystaja z `stream_network`, `stream_catchments` i CatchmentGraph.
**Decyzja:** Eliminacja tabeli flow_network z pipeline i bazy. Migracja 015 (DROP TABLE). Usuniecie ~1000 linii martwego kodu (db_bulk flow_network functions, flow_graph.py, watershed.py legacy CLI).
**Konsekwencje:**
- Pipeline 8 arkuszy: ~29 min → ~12 min (-58%)
- Pipeline 25 arkuszy (powiat): ~3h → ~50 min (-60%)
- Rozmiar DB: -2 GB (-80%)
- Legacy CLI (watershed.py traverse_upstream_sql) usuniete
- Nadpisa: ADR-006 (COPY vs INSERT) — COPY nie jest juz potrzebne dla flow_network

**Implementacja:** migracja Alembic 015 (DROP TABLE flow_network), process_dem.py bez INSERT flow_network

---

## ADR-029: Wyznaczanie glownego cieku w CatchmentGraph (trace_main_channel)

> **Amended by ADR-046 (2026-03-24):** at a confluence the branch with the larger
> `upstream_area_km2` is taken first, then a BDOT10k stream (`is_real_stream`), then the
> Strahler order, then the local area.

**Data:** 2026-02-22
**Status:** Przyjeta

**Kontekst:** `channel_slope_m_per_m` byl obliczany z calkowitej dlugosci sieci rzecznej (suma WSZYSTKICH segmentow upstream) zamiast z dlugosci glownego cieku. Dla rozgalezionej zlewni calkowita siec jest 2-10x dluzsza od glownego cieku, co powodowalo zanizenie spadku i zawyZenie czasu koncentracji (Kirpich: `tc ~ S^(-0.385)`). Skutek: szczyt wezbrania zanizony → ocena zagrozenia powodziowego niebezpiecznie optymistyczna.

**Opcje:**
- A) Zapytanie SQL do `stream_network` (wyszukiwanie najdluzszej sciezki w DB)
- B) In-memory trace po `_upstream_adj` wg rzedu Strahlera (nowa metoda CatchmentGraph)
- C) Pre-compute glownego cieku w pipeline (dodatkowa kolumna DB)

**Decyzja:** Opcja B — `CatchmentGraph.trace_main_channel()`. Traweruje upstream od outletu, na kazdej konfluencji wybiera galaz o najwyzszym rzedzie Strahlera (tie-break: max stream_length, max area). Zwraca dlugosc i spadek glownego cieku. O(path_length), typowo 10-50 wezlow, <1ms.

**Konsekwencje:**
- Poprawny `channel_slope_m_per_m` → poprawny czas koncentracji → poprawny szczyt wezbrania
- `aggregate_stats()["stream_length_km"]` nadal zwraca sume calej sieci (uzywane do drainage density)
- Brak zmian w DB/migracjach — logika w 100% in-memory
- Naprawione 3 miejsca: `catchment_graph.py`, `watershed_service.py`, `select_stream.py`

---

## ADR-030: Usuniecie progu FA 100 m² z systemu

**Data:** 2026-02-24
**Status:** Przyjeta

**Kontekst:** Prog 100 m² generowal ~2.5M segmentow ciekow (90% tabeli stream_network), nie maja odpowiednich zlewni czastkowych (usuniete w ADR-026), wydluzaja pipeline o ~50%, zajmuja ~2 GB przestrzeni. Nie sa uzywane w API ani frontendzie.

**Opcje:**
- A) Zostawic prog 100 m² — dane istnieja, ale sa nieuzywane i kosztowne
- B) Usunac prog 100 m² z DEFAULT_THRESHOLDS_M2 i bazy danych

**Decyzja:** Opcja B. Usuniecie progu 100 z DEFAULT_THRESHOLDS_M2 → [1000, 10000, 100000]. Migracja 017 usuwa dane z bazy. Domyslny stream_threshold zmieniony na 1000.

**Konsekwencje:**
- Pipeline szybszy (~50% krocej)
- Baza lzejsza (~2 GB mniej)
- 3 progi zamiast 4
- Brak mozliwosci rollbacku danych (wymaga ponownego uruchomienia pipeline)

---

## ADR-031: Flaga --waterbody-mode do sterowania obsługa zbiornikow wodnych

**Data:** 2026-02-24
**Status:** Przyjeta

**Kontekst:** Funkcja `classify_endorheic_lakes()` zawsze klasyfikuje zbiorniki z BDOT10k gdy dostepny jest plik hydro. Potrzebna elastyczna kontrola: wylaczenie klasyfikacji, filtrowanie malych zbiornikow, uzywanie wlasnej warstwy.

**Opcje:**
- A) Jedna flaga `--waterbody-mode` z wartosciami enum (auto/none/custom) + osobna flaga sciezki
- B) Dwie flagi: `--waterbody-mode` (auto/none lub sciezka) + `--waterbody-min-area` (float)
- C) Trzy osobne flagi (--no-waterbodies, --waterbody-path, --waterbody-min-area)

**Decyzja:** Opcja B. `--waterbody-mode` przyjmuje "auto", "none" lub sciezke do pliku. `--waterbody-min-area` filtruje zbiorniki po powierzchni. Custom waterbody file → wszystkie traktowane jako endoreiczne (bez klasyfikacji ciekow).

**Konsekwencje:**
- Pelna kontrola bez zmian w istniejacym pipeline (domyslne "auto" = identyczne zachowanie)
- Custom layer nie wymaga ciekow z BDOT10k — uproszczona sciezka dla uzytkownikow z wlasna warstwa
- `min_area` dziala zarowno z auto jak i custom path
- Parametry propagowane przez bootstrap.py, prepare_area.py, process_dem.py do core/hydrology.py

---

## ADR-032: Wygladzanie granic zlewni (Chaikin smoothing)

**Data:** 2026-03-01
**Status:** Przyjeta

**Kontekst:** Granice zlewni generowane z rastra (rasterio.features.shapes) mają kształt schodkowy (pixel staircase). Douglas-Peucker z tolerancją 5m redukuje wierzchołki, ale nie wygładza narożników. Schodkowe granice zawyżają obwód, wpływając na wskaźniki morfometryczne (Kc, Rc, Re).

**Decyzja:**
1. `ST_SimplifyPreserveTopology(geom, 5.0)` przed wygładzaniem
2. `ST_ChaikinSmoothing(geom, 3)` — 3 iteracje corner-cutting
3. Tolerancja simplify w preprocessingu: `cellsize` → `2*cellsize`

**Konsekwencje:**
- Gładkie granice zlewni bez schodków
- Dokładniejsze wskaźniki morfometryczne
- Minimalny narzut wydajnościowy (~10-20ms per merge)
- Geometria w DB bez zmian (wygładzanie tylko runtime)

---

## ADR-033: Podniesienie budynkow w NMT (building raising)

**Data:** 2026-03-01
**Status:** Przyjeta

**Kontekst:** DEM nie uwzglednia budynkow — woda w modelu moze "przeplywac" przez budynki. Powoduje to nierealistyczne sciezki przeplywu w obszarach zabudowanych.

**Decyzja:**
1. Nowa funkcja `raise_buildings_in_dem()` w `core/hydrology.py`
2. Obrys budynkow z BDOT10k (warstwa BUBD) lub custom GPKG
3. Podniesienie DEM o +5m pod obrysami budynkow
4. Kolejnosc: building raising -> stream burning -> fill sinks -> flow direction

**Konsekwencje:**
- Realistyczne sciezki przeplywu omijajace budynki
- Parametr `building_raise_m` konfigurowalny (domyslnie 5m)
- Wymaga ponownego przetworzenia DEM po zmianie warstwy budynkow
- Nowy parametr `building_gpkg` w `process_dem()` (opcjonalny)

---

## ADR-034: Panel administracyjno-diagnostyczny

> **Amended by [ADR-086](decisions/0086-admin-panel-on-the-nogat-kit.md) (2026-11-14):** the panel is the page `/admin/` on Nogat's kit
> (`<nogat-admin>`: „Zgłoszenia”, „Statystyki”, „Stan”, then Hydrograf's „Zasoby”,
> „Przetwarzanie NMT”, „Czyszczenie”, „Granice i kanalizacja”); `/admin` answers 308, and
> `/admin.html` and the dashboard (`GET /api/admin/dashboard`, replaced by
> `GET /api/admin/status`) are gone. The key comes from `ADMIN_API_KEY` or
> `ADMIN_API_KEY_FILE`; without one every admin route refuses.

**Data:** 2026-03-01
**Status:** Przyjeta

**Kontekst:** Brak narzedzia do zarzadzania pipeline'em — bootstrap uruchamiany recznie z CLI, brak widocznosci na zasoby i dane.

**Decyzja:**
- Osobna strona `/admin` (admin.html) z 4 sekcjami: Dashboard, Bootstrap, Zasoby, Czyszczenie
- Backend: router `/api/admin/*` z auth API key (header X-Admin-Key, env ADMIN_API_KEY)
- Bootstrap jako subprocess + SSE (Server-Sent Events) do streamowania logow
- psutil do monitorowania zasobow procesu
- Frontend: Vanilla JS (IIFE), glassmorphism CSS, fetch+ReadableStream dla SSE

**Konsekwencje:**
- (+) Zarzadzanie pipeline'em z przegladarki
- (+) Real-time logi bootstrap (SSE)
- (+) Diagnostyka systemu bez dostepu do CLI
- (-) Dodatkowa zaleznosc: psutil
- (-) Auth tylko API key (JWT w przyszlosci z uzytkownikami)

---

## ADR-035: Uzupelnienie konteneryzacji (multi-stage, entrypoint, prod override)

> **Amended by [ADR-084](decisions/0084-public-service-terms-limit-and-statistics.md) (2026-11-13):** the production overlay runs one uvicorn process (no
> `--workers`), so the request limit and the daily totals are those of one process.

**Data:** 2026-03-02
**Status:** Przyjeta

**Kontekst:** Brakujace elementy konteneryzacji: .dockerignore, multi-stage Dockerfile, entrypoint.sh z auto-migracjami, healthcheck API, docker-compose.prod.yml. Obraz Docker ~800MB z kompilatorami w produkcji.

**Opcje:**
- A) Samodzielny docker-compose.prod.yml — prosty, ale wymaga synchronizacji z bazowym plikiem
- B) Override docker-compose.prod.yml + docker-compose.override.yml dla dev — DRY, bazowy plik wspoldzielony

**Decyzja:** Opcja B. Multi-stage Dockerfile (builder + runtime). entrypoint.sh z wait-for-db i auto-migracjami Alembic. docker-compose.override.yml z bind mount kodu i --reload (auto-ladowany w dev). docker-compose.prod.yml z 2 workerami i LOG_LEVEL=WARNING.

**Konsekwencje:** Obraz bez gcc/git w produkcji. Automatyczne migracje na starcie kontenera. Jasny podzial dev/prod. Dev: `docker compose up`. Prod: `docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d`.

---

## ADR-036: Hardening kontenerow Docker

> **Amended by [ADR-084](decisions/0084-public-service-terms-limit-and-statistics.md) (2026-11-13):** nginx has no `limit_req`; the app limits pages and
> routes per client address (`HYDROGRAF_REQUEST_LIMIT` in `HYDROGRAF_REQUEST_WINDOW`, by
> default 300 in 60 s) and answers 429 with `Retry-After`, the admin panel included ([ADR-086](decisions/0086-admin-panel-on-the-nogat-kit.md)).

**Data:** 2026-03-02
**Status:** Przyjeta

**Kontekst:** Kontener API dzialal jako root, hasla hardcoded w docker-compose.yml i config.py, brak HTTPS/TLS, Nginx dostepny z sieci (0.0.0.0), brak rate limiting na admin endpoints, brak security context. Docelowy model: VPS + Docker Compose, 5-50 uzytkownikow w organizacji.

**Opcje:**
- A) Hardening kontenerow (non-root, secrets, TLS, security context) — czysto infrastrukturalne
- B) Hardening + fundament auth (JWT, model User) — wiekszy zakres
- C) Wymiana Nginx na Traefik z auto-TLS — duza zmiana architektury

**Decyzja:** Opcja A. Non-root user `hydro` w Dockerfile. Security context (`no-new-privileges`, `cap_drop: ALL`, `read_only` rootfs) na wszystkich serwisach. Usuniecie hardcoded credentials (`${VAR:?error}` syntax). Docker secrets w docker-compose.prod.yml. Opcjonalny TLS (nginx-ssl.conf.template). Nginx na 127.0.0.1. Rate limiting 5r/s na admin endpoints. `.env.example` z pelna dokumentacja zmiennych.

**Konsekwencje:** Kontenery nie dzialaja jako root. Compose failuje glosno przy brakujacych zmiennych. Dev workflow bez zmian (override.yml). TLS opcjonalny — operator zarzadza certyfikatami. System uzytkownikow (auth/JWT) jako osobny, kolejny etap.

---

## ADR-037: Separacja cache/data + Kartograf v0.5.0

> **Amended by [ADR-061](decisions/0061-kartograf-data-output.md) (2026-10-25):** the downloads go to the Kartograf store
> `<cache_dir>/kartograf` (since [ADR-066](decisions/0066-kartograf-store-shared-with-archiwista.md) and [ADR-067](decisions/0067-archiwista-sets-as-the-only-kartograf-input.md) possibly a store shared with Archiwista,
> which Hydrograf only reads); `cache/nmt/`, `cache/bdot10k/` and `cache/soil_hsg/` are no
> longer read.

**Data:** 2026-03-02
**Status:** Przyjeta
**Kontekst:** Katalog `/data/` mieszał surowe pobrania (NMT tiles, BDOT10k GPKG, HSG raster) z przetworzonymi danymi. Surowe dane GUGiK (45 min pobierania) ginęły przy czyszczeniu pipeline'u. Kartograf v0.5.0 usunął filtrowanie kategorii BDOT10k — teraz pobiera wszystkie 15 warstw w jednym GPKG.
**Decyzja:**
- Wydzielenie `/cache/` (surowe dane, kosztowne do pobrania) od `/data/` (przetworzone, tanie do regeneracji)
- Upgrade Kartograf z v0.4.1 na v0.5.0
- Deduplikacja pobierania BDOT10k: jeden download w step_process_dem, reuse w step_landcover
- Filtrowanie warstw hydro (SWRS, SWKN, SWRM, PTWP) w merge_hydro_gpkgs() zamiast parametru category
- Cache mount read-only w Docker produkcyjnym, writable w dev
- Cleanup target "cache" wymaga explicit opt-in (nie jest w "clean all")
**Konsekwencje:**
- Pipeline nie kasuje cache przy restarcie — oszczędność ~45 min pobierania NMT
- Możliwość współdzielenia cache między instancjami (Docker volume)
- Istniejące dane w data/nmt/*.asc wymagają ręcznej migracji do cache/nmt/

---

## ADR-038: HSG Poland-wide cache + cleanup extension

> **Amended by [ADR-061](decisions/0061-kartograf-data-output.md) (2026-10-25):** decision 3 is replaced: the HSG raster of Poland is a
> version of the Kartograf store (`calculate_hsg`), not `soil_hsg/hsg_poland.tif`; since
> [ADR-079](decisions/0079-soil-groups-from-the-least-permeable-layer.md) it is the raster of the least permeable layer of 0–100 cm.

**Data:** 2026-03-02
**Status:** Przyjeta

**Kontekst:**
1. Admin cleanup nie usuwał plików `.geojson` z `frontend/data/` (brak wzorca)
2. Przetworzone pliki `.tif` w `data/nmt/` i `data/hydro/` nie miały targetu cleanup
3. `cache/soil_hsg/hsg.tif` nadpisywany przy każdym uruchomieniu — brak reuse

**Decyzja:**
1. Dodano `*.geojson` do wzorców targetu `overlays`
2. Nowy target `processed_data` (typ `multi_dir`) dla `data/nmt/` i `data/hydro/`
3. HSG: jednorazowe pobranie dla całej Polski (`hsg_poland.tif`, ~2-5 MB)
   - Cache w oryginalnym CRS (EPSG:4326) — brak strat z reproj
   - Processing: clip+warp do EPSG:2180 dopiero przy użyciu (jeden resampling)
   - DB import: `DELETE WHERE ST_Intersects(bbox)` zamiast `DELETE ALL`

**Konsekwencje:**
- HSG download jednorazowy (~30 MB transfer z SoilGrids), potem zawsze z cache
- Dane HSG z różnych uruchomień koegzystują w DB (bbox-scoped delete)
- Cleanup kompletny: GeoJSON, TIF, hydro GPKG objęte czyszczeniem

---

## ADR-039: Uproszczenie selekcji zlewni do czystego ST_Contains

**Data:** 2026-03-05
**Status:** Przyjeta

**Kontekst:** Selekcja cieku w `select_stream.py` uzywala 3-warstwowego lancucha fallback (hybrid snap-to-stream z ADR-027): snap do cieku → ST_Contains → fallback. Lancuch byl skomplikowany, trudny do debugowania i utrzymania. Analiza wydajnosciowa ([BENCHMARK_QUERIES.md](BENCHMARK_QUERIES.md)) wykazala, ze `ST_Contains` na poligonach `stream_catchments` jest ~25% szybsze od `ST_DWithin` na liniach `stream_network` i daje jednoznaczne wyniki.

**Opcje:**
- A) Utrzymanie 3-warstwowego fallback chain (ADR-027) — sprawdzony, ale zlozony
- B) Uproszczenie do pojedynczego `find_catchment_at_point()` (ST_Contains) — prostsze, szybsze, deterministyczne

**Decyzja:** Opcja B. Usuniecie 3-warstwowego fallback chain, zastapienie pojedynczym wywolaniem `cg.find_catchment_at_point()`. Usuniecie nieuzywanych funkcji `find_nearest_stream_segment()` i `find_nearest_stream_segment_hybrid()` z `watershed_service.py` (~100 linii kodu). Zastepuje ADR-027.

**Konsekwencje:**
- Uproszczenie kodu selekcji (~100 linii mniej)
- Deterministyczne wyniki — kazdy punkt nalezy do dokladnie jednego poligonu
- Szybsza selekcja (~25% vs snap-to-stream)
- Testy wydajnosciowe potwierdzaja poprawnosc (Q1 vs Q7 w [BENCHMARK_QUERIES.md](BENCHMARK_QUERIES.md))

---

## ADR-040: Vector boundary file support

**Data:** 2026-03-09
**Status:** Przyjeta

**Kontekst:** Pipeline Hydrograf definiuje obszar analizy wyłącznie przez bbox (WGS84) lub kody arkuszy NMT. Użytkownicy potrzebują możliwości wskazania pliku wektorowego (SHP, GPKG, GeoJSON) definiującego granicę analizy. Istniejąca infrastruktura (`download_for_geometry()`, `find_sheets_for_geometry()`, `convert_boundary_to_bbox()`) już obsługuje geometrie — brakuje warstwy CLI/API.

**Decyzja:**
- Nowy moduł `core/boundary.py`: ładowanie, walidacja (Polygon/MultiPolygon only), union features, reprojekcja do WGS84
- CLI: `--boundary-file` + `--boundary-layer` w bootstrap.py (mutually exclusive z --bbox/--sheets)
- API: `POST /api/admin/bootstrap/upload-boundary` (upload + walidacja), rozszerzenie `BootstrapStartRequest`
- Frontend: toggle bbox/boundary w panelu admin, upload z podglądem metadanych
- Plik wektorowy służy do wyznaczenia bbox — pipeline działa identycznie jak dotychczas
- SHP akceptowany jako archiwum ZIP (.shp+.shx+.dbf+.prj)
- Limity bezpieczeństwa: 50 MB upload, max 20 plików w ZIP, max 100 MB po rozpakowaniu, brak symlinków

**Konsekwencje:**
- (+) Elastyczne definiowanie obszaru analizy — gminy, zlewnie, obszary chronione
- (+) Ponowne użycie istniejącej infrastruktury Kartograf (find_sheets_for_geometry)
- (+) Brak zmian w pipeline — boundary→bbox→sheets to transparentna konwersja
- (-) Dodatkowa zależność na geopandas/fiona w ścieżce CLI/API (już w requirements)
- (-) Clipping do dokładnej granicy poligonu wymaga osobnego ADR w przyszłości

---

## ADR-041: Monotoniczne wygładzanie cieków

> **Amended by [ADR-072](decisions/0072-stream-smoothing-follows-the-digitized-direction.md) (2026-11-07):** the smoothing no longer chooses an outlet per
> network from the DEM. Each line is taken in its digitized direction (the other way where
> the DEM rises along it by more than 2 m), the lines in the order of the flow, and every
> cell ends strictly below the cell before it; the cells are those that contain the
> vertices of the line.

**Data:** 2026-03-18
**Status:** Przyjeta

**Kontekst:** Wypalanie cieków w DEM (burn_depth_m=10/5m) powodowało nadmierne obniżanie dna doliny, zaburzając prawidłowe obliczenia akumulacji przepływu. Mosty i nasypy tworzą lokalne wzniesienia blokujące przepływ — standardowe wypalanie stałą głębokością nie koryguje tych anomalii, a jedynie agresywnie obniża cały ciek.

**Opcje:**
- A) Zwiększenie głębokości wypalania — prosta, ale zaburza morfometrię zlewni
- B) Warunkowe wypalanie tylko przy mostach/nasypach — wymaga zewnętrznych danych, trudna parametryzacja
- C) Dwuetapowe: małe stałe wypalanie (2m) + running minimum downstream (monotoniczne wygładzanie)

**Decyzja:** Opcja C — dwuetapowe przetwarzanie:
1. **Stałe wypalanie 2m** — lekkie obniżenie całego cieku, zapewnienie ciągłości w normalnych odcinkach
2. **Running minimum downstream** — BFS od ujścia, każda komórka cieku nie może być wyżej niż poprzednia. Koryguje mosty/nasypy bez nadmiernego wypalania normalnych odcinków
3. **Bresenham rasteryzacja** (`_rasterize_line_ordered()`) — zachowanie kolejności pikseli wzdłuż cieku dla poprawnego BFS
4. **`burn_depth_m` 10→2m** — we wszystkich miejscach konfiguracji

**Konsekwencje:**
- (+) Mosty i nasypy korygowane automatycznie bez zewnętrznych danych
- (+) Normalne odcinki cieków zachowują naturalną morfologię (tylko -2m)
- (+) Diagnostyka: plik `02b_smoothed.tif` przy `save_intermediates`
- (+) `--no-smooth-streams` flag do debugowania
- (-) Czas przetwarzania: +kilka sekund dla dużych obszarów (BFS po sieci cieków)
- (-) Wymaga topologicznie poprawnej sieci cieków (bez cykli) — spełnione przez pyflwdir D8

---

## ADR-042: Optymalizacja wydajnosci select-stream dla duzych zlewni

**Data:** 2026-03-17
**Status:** Przyjeta

**Kontekst:** Zaznaczenie cieku w dolnej czesci zlewni (wiele segmentow upstream) powodowalo timeout 504 lub czas odpowiedzi > 30s. Dwa bottlenecki: (1) `ST_UnaryUnion` na 500+ poligonach w `merge_catchment_boundaries()` — O(n²), (2) `ST_Intersection` land cover/HSG na zlozonej granicy zlewni (tysiace wierzcholkow) — 18s dla 95 km².

**Opcje:**
- A) Zwiekszenie timeout — maskuje problem, nie rozwiazuje
- B) Agresywniejsza kaskada do grubszych progow — zmiana wynikow (inna granica)
- C) Batched union + pre-simplifikacja + uproszczona granica dla statystyk

**Decyzja:** Opcja C — trzy optymalizacje:
1. **Batched union** (`_merge_batched`): dla >100 segmentow — pre-simplifikacja 10m, grupowanie po 50, union w batchach, finalny union wynikow. O(n²) → O(n²/k)
2. **Uproszczona granica dla LC/HSG**: `boundary.simplify(20m)` — dokladny ksztalt nie jest potrzebny do statystyk wagowych. Land cover: 18.5s → 1.6s
3. **Indeks kompozytowy** `(threshold_m2, segment_idx)` na `stream_catchments` — przyspieszenie filtrowania `ANY(:idxs)`
4. `_MAX_MERGE` obnizony z 500 na 300 (agresywniejsza kaskada)

**Konsekwencje:**
- (+) Czas odpowiedzi: 16 km² = 0.6s, 95 km² = 7s (bylo 24s), 674 km² = 7s (bylo 504 timeout)
- (+) Fallback na agresywna simplifikacje (50m) gdy batched union zawiedzie
- (+) Timeout override 300s dla batchowanego union (zamiast domyslnych 120s)
- (-) Niewielka strata precyzji granicy przy statystykach land cover (20m simplifikacja)

---

## ADR-043

(Numer pominiety)

---

## ADR-044: BDOT10k stream matching w preprocessingu

**Status:** Przyjeta
**Data:** 2026-03-23 (aktualizacja 2026-03-24: R1a/R2/R3)

**Kontekst:** Metoda Kerby-Kirpich wymaga rozroznienia dlugosci splywu powierzchniowego (overland) od przeplywu korytowego (channel). Dotychczas cala `channel_length_km` pochodzi z wektoryzacji flow accumulation -- algorytmicznej sciezki, nie faktycznego cieku.

**Decyzja:** Podczas preprocessingu importujemy geometrie ciekow z BDOT10k (SWRS/SWKN/SWRM) do tabeli `bdot_streams` i wykonujemy spatial join z `stream_network` (bufor 25m, overlap ratio >= 50%). Wynik w kolumnie `is_real_stream`. CatchmentGraph propaguje `real_channel_length_km` do morph_dict.

**Parametry:**
- `buffer=25m` (5x cellsize 5m; podniesiony z 15m po analizie R2 — lepsze dopasowanie przy sinuozyjnosci ciekow)
- `overlap_threshold=0.5` — bimodalny rozklad, prog tnie czysto
- `MAX_GAP=2` (R3) — tolerancja 2 segmentow bez BDOT w trace_main_channel (mosty, przepusty)
- **Tie-breaker** (R1a): `trace_main_channel()` preferuje segmenty `is_real_stream=true` przy rownej dlugosci kandydatow

**Konsekwencje:**
- `real_channel_length_km` dostepny w morph_dict -- fizycznie uzasadniony podzial overland/channel
- Drainage stats (gestosc sieci, czestotliwosc, chropowatosc, max Strahler) bazuja na `is_real_stream=true`
- Nowa tabela `bdot_streams` (~3-10k rekordow per obszar)
- Matching per threshold w pipeline (~24s dla 253k segmentow)
- Wymaga BDOT10k hydro (Kartograf LandCoverManager)
- Graceful degradation: brak BDOT -> all false -> fallback na channel_length_km

---

## ADR-045: WFS PRG zamiast grid-sampling WMS dla TERYT discovery

> **Superseded by [ADR-061](decisions/0061-kartograf-data-output.md) (2026-10-25):** Kartograf finds the counties of an area itself
> (`discover_teryts_for_bbox`, `download_landcover(bbox=)`); the WFS query, the grid fallback
> and its contract test are deleted (ADR-057, update of 2026-10-25).

**Data:** 2026-03-24
**Status:** Przyjeta

**Kontekst:** Funkcja `discover_teryts_for_bbox()` w `download_landcover.py` wysylala ~625 zapytan WMS (siatka 25x25 punktow) do `Bdot10kProvider._get_teryt_for_point()`, aby wykryc kody TERYT powiatow w zadanym bbox. Bylo to wolne i moglo pomijac waskie powiaty wypadajace miedzy punktami siatki.

**Opcje:**
- A) Grid-sampling WMS — dotychczasowa metoda, ~625 zapytan, niedeterministyczna (zalezy od gestosci siatki)
- B) Pojedyncze zapytanie WFS GetFeature do PRG GUGiK z filtrem BBOX — 1 zapytanie, deterministyczne wyniki

**Decyzja:** Opcja B. Zapytanie WFS do `https://mapy.geoportal.gov.pl/wss/service/PZGIK/PRG/WFS/AdministrativeBoundaries` (warstwa `ms:A02_Granice_powiatow`, pole `JPT_KOD_JE`). Zadanie wylacznie atrybutow (bez geometrii) dla szybkosci. Fallback na stara metode (opcja A, wydzielona jako `_discover_teryts_grid()`) przy awarii WFS. Parsowanie odpowiedzi GML w `_parse_teryts_from_gml()`.

**Konsekwencje:**
- ~99% redukcja liczby zapytan (625 → 1)
- Deterministyczne wyniki — kazdy powiat przecinajacy bbox zostaje wykryty
- Brak nowych zaleznosci pip (parsowanie GML przez xml.etree.ElementTree)
- Graceful degradation — fallback na grid-sampling przy awarii WFS

---

## ADR-046: upstream_area_km2 jako kryterium wyboru galezi w trace_main_channel

**Data:** 2026-03-24
**Status:** Przyjeta

**Kontekst:** `trace_main_channel()` w `catchment_graph.py` wybieral galezie na podstawie rzedu Strahlera (a potem lokalnej powierzchni subcatchmentu). Strahler nie odzwierciedla rzeczywistej akumulacji przeplywu — dwa cieki o tym samym rzedzie moga drenowac zupelnie rozne powierzchnie. Lokalna `area_km2` (powierzchnia bezposredniego subcatchmentu) rowniez nie oddaje skumulowanej powierzchni zlewni powyzej punktu. W efekcie trace przerywalo sie na pierwszym doplywle, bo lokalny subcatchment doplywu mogl byc wiekszy niz lokalny subcatchment cieku glownego.

**Opcje:**
- A) Strahler + lokalna area_km2 — dotychczasowe kryterium, niestabilne przy niejednorodnych subcatchmentach
- B) upstream_area_km2 (skumulowana powierzchnia zlewni z flow accumulation) — dostepna w `stream_network.upstream_area_km2`, ladowana do tablicy `_upstream_area_km2` w CatchmentGraph. Fizycznie poprawna metryka: wieksza akumulacja = ciek glowny

**Decyzja:** Opcja B. Nowa tablica `_upstream_area_km2` ladowana z `stream_network.upstream_area_km2` (kumulatywna powierzchnia zlewni z flow accumulation) przy inicjalizacji CatchmentGraph — NIE z `stream_catchments.area_km2` (lokalna powierzchnia subcatchmentu). Priorytet wyboru galezi: (1) upstream_area_km2 — skumulowana powierzchnia, (2) is_real_stream — ciek BDOT, (3) Strahler, (4) lokalna area_km2. Zapewnia spojnosc miedzy progami (threshold) — ta sama galezie wybierana niezaleznie od rozdzielczosci sieci.

**Dodatkowa poprawka (cascade threshold mismatch):** Po kaskadowej eskalacji progu w `select_stream.py` (np. 1000→100000), `trace_main_channel()` i `get_main_channel_feature_collection()` musza uzywac eskalowanego progu i `outlet_idx_for_stats` — nie oryginalnego `clicked_idx`/`threshold`. Wprowadzono zmienna `outlet_idx_for_stats` aktualizowana razem z `upstream_indices_for_stats` podczas cascade.

**Konsekwencje:**
- Poprawny trace main channel — sled podaza za najwieksza akumulacja przeplywu do dzialu wodnego
- Spojnosc miedzy progami — wynik niezalezny od threshold_m2
- Poprawne wyniki po cascade — main channel i GeoJSON zgodne z eskalowanym progiem
- Dodatkowy koszt pamieci: ~44k * 8B = 352 KB (tablica float64)
- Wymaga kolumny `upstream_area_km2` w `stream_network` (migracja 023)

---

## ADR-047: Wygładzanie Chaikin cieków w preprocessingu

**Data:** 2026-03-24
**Status:** Przyjeta

**Kontekst:** Cieki z wektoryzacji rastra mają pikselowe schodki — poszarpane kształty wynikające z kwadratowej siatki NMT. Wizualnie nieprzyjemne na mapie, zawyżone długości segmentów.

**Opcje:**
- A) Wygładzanie runtime (przy serwowaniu MVT/GeoJSON) — wielokrotny koszt obliczeniowy, niespójność długości w DB vs. na mapie
- B) Wygładzanie podczas INSERT do `stream_network` — jednorazowy koszt, spójne dane w DB

**Decyzja:** Opcja B. `ST_ChaikinSmoothing(geom, 3)` z `preserve_end_points=true` (domyślne) podczas INSERT do `stream_network` w `db_bulk.py`. Kolumna `length_m` przeliczana z wygładzonej geometrii.

**Konsekwencje:**
- Gładkie cieki na mapie bez pikselowych schodków
- Poprawione długości ścieżek spływu (bazujące na `length_m`)
- Zachowana topologia sieci — punkty końcowe segmentów nie przesunięte
- Jednorazowy koszt w preprocessingu (zaniedbywalny vs. reszta pipeline)

---

## ADR-048: Droga spływu z działu wód jako osobna geometria

**Data:** 2026-03-24
**Status:** Przyjeta

**Kontekst:** Najdłuższa ścieżka spływu (`longest_flow_path_geom`) nie musi zaczynać się na granicy zlewni — może zaczynać się wewnątrz zlewni (np. na krętym cieku, gdzie komórka o max flow_dist leży daleko od granicy). Parametr `divide_flow_path_km` powinien opisywać drogę wody od działu wodnego (granicy) do ujścia.

**Opcje:**
- A) Nadpisać longest_flow_path tak, by zawsze startowała z granicy — zmienia semantykę istniejącego pola
- B) Osobna kolumna `divide_flow_path_geom` — ścieżka z komórki o max flow_dist na GRANICY zlewni cząstkowej

**Decyzja:** Opcja B. Nowa kolumna `divide_flow_path_geom` w `stream_catchments` (migracja 024). Tracing z komórki na boundary o największym `flow_dist` do ujścia. Nowe pole API: `divide_flow_path_geojson` w WatershedResponse. Frontend: longest flow path = czerwona przerywana kreska, divide flow path = czerwona kropka.

**Konsekwencje:**
- Poprawna wartość `divide_flow_path_km` — fizycznie odzwierciedla drogę wody od działu wodnego
- Zachowana semantyka `longest_flow_path` (najdłuższa ścieżka gdziekolwiek w zlewni)
- Dwie osobne wizualizacje na mapie — użytkownik widzi oba warianty
- Dodatkowy koszt storage: ~1 geometria per subcatchment (zaniedbywalny)

---

## ADR-049: DEM auto-discovery z lancuchem fallback

**Data:** 2026-03-25
**Status:** Przyjeta

**Kontekst:** Endpoint profilu terenu (`/api/terrain-profile`) i inne operacje wymagajace rastra DEM uzywaly hardcoded sciezki `DEM_PATH`. W roznych srodowiskach (dev, Docker, po pipeline) plik DEM moze miec rozna nazwe — VRT, surowy TIF, wypelniony TIF. Brak pliku powodowal bląd 500 bez jasnej diagnostyki.

**Opcje:**
- A) Zmienna srodowiskowa `DEM_PATH` z wymagana reczna konfiguracja
- B) Automatyczne wykrywanie z lancuchem fallback — sprawdzanie kolejnych kandydatow w katalogu `dem_dir`

**Decyzja:** Opcja B. Nowa metoda `resolve_dem_path()` w `AppSettings` (config.py). Lancuch priorytetow: `DEM_PATH` env override → `dem_mosaic.vrt` → `dem_mosaic_01_dem.tif` → `dem_mosaic.tif` → `dem_mosaic_02_filled.tif`. Analogiczny `resolve_stream_distance_path()` dla rastra stream_distance. Zwraca `None` jesli zaden kandydat nie istnieje.

**Konsekwencje:**
- Zero-config dla typowego pipeline — DEM wykrywany automatycznie
- Nadal mozliwe reczne nadpisanie przez `DEM_PATH` env
- Graceful degradation — `None` zamiast crash gdy brak rastra
- Analogiczny wzorzec mozna rozszerzyc na inne rastry pipeline

---

## ADR-050: Unified delineate-watershed endpoint

> **Amended by [ADR-091](decisions/0091-api-v1-command-catalog-envelopes-and-jobs.md) (2026-11-25):** the endpoint is the command `watershed delineate`,
> `GET /api/v1/watershed/delineate` with query parameters, its answer the envelope
> `hydrograf-result/1`; the two modes are unchanged.

> **Changed (2026-12-25):** the precise mode closes the watershed at the cell of the point.
> The outlet, the elevations and all the morphometry are measured from the cells above it
> (`core.network_delineation.measure_basin`, as an element of a network, ADR-080). Before,
> they came from the graph's whole sub-catchment of the point, whose segment ends further
> down: only the boundary and the area were those of the point.

**Data:** 2026-03-25
**Status:** Przyjeta

**Kontekst:** Istnialy dwa odrebne endpointy do wyznaczania zlewni: `POST /api/select-stream` (snap-to-stream + BFS po prekomputowanym grafie zlewni czastkowych, wymagal `threshold_m2`) i `POST /api/delineate-watershed` (delimitacja rastrowa). Frontend musial decydowac, ktory endpoint wywolac, a logika byla powielona (walidacja, budowanie response, parametry morfometryczne). Dodatkowo `to_confluence` byl rzadko uzywany i komplikowal API.

**Opcje:**
- A) Utrzymanie dwoch endpointow — status quo, powielona logika, dwa zestawy testow
- B) Jeden endpoint `POST /api/delineate-watershed` z automatycznym wyborem trybu na podstawie obecnosci `threshold_m2`

**Decyzja:** Opcja B. Jeden endpoint z dwoma trybami:
1. **Precomputed** (gdy `threshold_m2` jest podany): snap-to-stream via `ST_ClosestPoint`, BFS po `CatchmentGraph`, cascaded merge, pelne parametry morfometryczne z grafu — dotychczasowa logika `select-stream`
2. **Precise** (gdy brak `threshold_m2`): delimitacja rastrowa pyflwdir on-the-fly z `RasterCache` (lazy-loading fdir/DEM/slope z thread-safe cache)

Dodatkowe zmiany:
- Pole `auto_selected` zastapione polem `mode` (`"precomputed"` | `"precise"`)
- Parametr `to_confluence` usuniety, metoda `traverse_to_confluence()` usunieta z `CatchmentGraph`
- Nowy modul `core/raster_service.py` z `RasterCache` — singleton cache dla rastrow pipeline
- Ujednolicone schematy Pydantic: `DelineateRequest` i `DelineateResponse`

**Konsekwencje:**
- (+) Jeden endpoint zamiast dwoch — prostsze API, mniej powielonego kodu
- (+) Frontend nie musi decydowac o trybie — wystarczy obecnosc/brak `threshold_m2`
- (+) Lazy-loading rastrow — pamiec alokowana tylko gdy uzytkownik uzyje trybu precise
- (+) Thread-safe RasterCache — bezpieczne wspolbiezne zapytania
- (-) Tryb precise wolniejszy niz precomputed (~2-5s vs ~0.5-7s) — akceptowalne dla on-demand
- (-) Wymaga dostepnosci rastrow pipeline (fdir, DEM) na serwerze — graceful error jesli brak

**Erratum 2026-11-14:** decision 1 says the precomputed mode snaps to the stream with
`ST_ClosestPoint`. It did not: like `select-stream` since ADR-039, the mode takes the
sub-catchment that contains the point (`CatchmentGraph.find_catchment_at_point`,
`ST_Contains`), as the code of 2026-03-25 shows. The rest of decision 1 stands.

---

### ADR-051: Integracja kanalizacji deszczowej (2026-03-27)

> **Amended by ADR-052 (2026-03-28):** the topology of the sewer network is the user's,
> explicit (points with `downstream_id`, or points and lines with `from_node`/`to_node`) and
> strictly validated, instead of the snapping and direction heuristics of this ADR.

**Data:** 2026-03-27
**Status:** Przyjeta

**Kontekst:** Standardowe algorytmy flow direction i flow accumulation ignoruja kanalizacje deszczowa w srodowisku miejskim. Woda przechwycona przez wpust moze wyplynac w innej zlewni niz wskazuje DEM.

**Decyzja:** Modified inlet burning + routing grafowy + FA propagation downstream:
1. Obnizenie DEM w punktach wpustow (inlet burning) + drain_points injection
2. Odtworzenie FA z sasiadow (komorki nodata po drain_points)
3. Routing FA przez graf sieci kanalizacyjnej (BFS, scipy sparse)
4. Propagacja surplusu downstream od wylotow wzdluz fdir

**Kluczowe decyzje:**
- Dane od uzytkownika (upload file/WFS/DB/URL), nie publiczne API
- Graf: scipy sparse, spojne z CatchmentGraph (nie NetworkX)
- Biblioteka stormcatchments odrzucona (GPL-3.0, pysheds, brak FA propagation)
- Schemat DB z kolumnami HEC-RAS/SWMM (nullable, future-proof)
- Zero nowych zaleznosci
- Jedno zrodlo danych per run, brak wariantowosci

**Konsekwencje:**
- Nowe moduly: core/sewer_service.py, scripts/download_sewer.py
- Nowe tabele: sewer_nodes, sewer_network
- Nowa kolumna: stream_network.is_sewer_augmented
- Ograniczenie: tryb precise (ADR-050) nie uwzglednia kanalizacji
- Pipeline z kanalizacja wymaga re-runu po zmianie danych

---

## ADR-052: Jawna topologia sieci kanalizacyjnej (przebudowa)

**Data:** 2026-03-28
**Status:** Przyjeta (zastepuje heurystyczna czesc ADR-051)

**Kontekst:** Dotychczasowa implementacja (ADR-051) automatycznie wykrywala topologie sieci kanalizacyjnej: snapping endpointow, kaskada kierunkow (atrybut → spadek → DEM), heurystyczna detekcja outletow. Podejscie to bylo kruche — wyniki zalezaly od tolerancji snappingu i kolejnosci heurystyk, a uzytkownik nie mial kontroli nad wynikowa topologia. Rozne formaty danych wejsciowych (z downstream_id vs z liniami) wymagaly roznego przetwarzania.

**Opcje:**
- A) Utrzymanie automatycznej detekcji z rozszerzeniem parametrow — wiecej knobs, ale nadal heurystyki
- B) Jawna topologia od uzytkownika — downstream_id lub warstwa punkt+linia, strict walidacja, 2-fazowy pipeline

**Decyzja:** Opcja B. Jawna topologia definiowana przez uzytkownika w dwoch formatach:
1. **Format A** (punkty z `downstream_id`): kazdy punkt wskazuje na nastepny wezel w dol sieci. Prosty, wystarczajacy dla danych z GIS
2. **Format B** (punkty + linie z `from_node`/`to_node`): klasyczny model SWMM/HEC-RAS. Linie definiuja polaczenia miedzy wezlami

Dodatkowe zmiany:
- 4 role wezlow: `inlet`, `outlet`, `junction`, `storage` (zamiast `isolated` — kompatybilnosc SWMM/HEC-RAS)
- Nowy modul `core/sewer_topology.py` z `ParsedTopology` (dataclass), `parse_sewer_topology()` (parser) i `validate_against_fdir()` (walidator)
- Walidacja strict z raportem — 11 regul (w tym: brak cykli, outlety bez downstream, inlet/junction ma downstream, spójnosc grafu)
- Pipeline dwufazowy: Faza 1 = czysty fdir bez sewer (walidacja petli), Faza 2 = burn inlets + pelna hydrologia
- Nowy interfejs: `build_sewer_graph(topology: ParsedTopology)` zamiast `build_sewer_graph(gdf, snap_tolerance_m, attr_mapping, user_outlets)`
- `download_sewer.py` zwraca tuple `(points_gdf, lines_gdf | None)` zamiast jednego GeoDataFrame
- Config: nowe sekcje `field_mapping`, `role_mapping`, `source.format`
- Migracja 027: CHECK constraint `node_type` zmieniony z `isolated` na `storage`

**Konsekwencje:**
- (+) Uzytkownik ma pelna kontrole nad topologia — nie ma niespodzianek z heurystyk
- (+) Usuniety ~530 linii heurystycznego kodu (snapping, kaskada kierunkow, detekcja outletow)
- (+) Kompatybilnosc z formatami SWMM/HEC-RAS (4 role wezlow)
- (+) Walidacja strict wykrywa bledy w danych wejsciowych przed uruchomieniem pipeline
- (+) Pipeline dwufazowy zapobiega masked errors (petla fdir wykrywana przed sewer burning)
- (-) Wieksze wymagania wobec danych wejsciowych — uzytkownik musi dostarczyc jawna topologie
- (-) Nowy modul do utrzymania (sewer_topology.py)

---

## ADR-053: Feedback testerow z opt-in diagnostyka po stronie klienta

> **Superseded by [ADR-084](decisions/0084-public-service-terms-limit-and-statistics.md) (2026-11-13):** the form sends the text and the view's context
> only (no contact, no page URL, no diagnostics, no event log); the server stores no
> User-Agent; the limit of the form is the app's, not nginx's.

**Data:** 2026-08-02
**Status:** Przyjeta

**Kontekst:** Feedback mailowy nie zawiera danych pozwalajacych odtworzyc problem (bug „brak danych" hietogram/hydrogram). Potrzeba formularza w aplikacji dla nowych testerow, ktory pozwoli powiazac zgloszenie z faktycznym stanem sesji.

**Decyzja:** Bufor 50 ostatnich zdarzen (`map_click`, `mode_change`, `layer_change`, `api_call`, `js_error`) wylacznie w pamieci karty przegladarki — bez trwalego zapisu lokalnego. Wysylka danych diagnostycznych TYLKO po jawnej akcji uzytkownika: checkbox opt-in (domyslnie zaznaczony) z podgladem pelnego payloadu JSON przed wyslaniem. Limit rozmiaru pakietu diagnostycznego 100 KB. Nowa tabela `feedback` (migracja 002) swiadomie BEZ adresu IP zglaszajacego — minimalizacja danych osobowych. Zdarzenia `api_call` niosa `X-Request-ID`, co pozwala powiazac zgloszenie z logami backendu bez przechowywania IP. Rendering zgloszen w panelu admina wylacznie przez `textContent` (ochrona przed stored XSS z tresci zgloszenia). Rate limit nginx 1r/m burst=5 na `POST /api/feedback`.

**Konsekwencje:**
- (+) Odtwarzalnosc sesji testera bez koniecznosci kontaktu zwrotnego
- (+) Brak telemetrii biernej — zero danych bez jawnej zgody uzytkownika
- (+) Powiazanie zgloszenia z logami backendu przez `X-Request-ID`, bez przechowywania IP
- (-) Pierwszy publiczny endpoint zapisujacy do bazy — wymaga jawnego `commit`/`rollback` (dotychczasowe publiczne endpointy byly wylacznie odczytowe)
- (-) Rendering w adminie musi pozostac zdyscyplinowany (`textContent`) przy kazdej przyszlej zmianie — tresc zgloszenia pochodzi od anonimowego uzytkownika

---

## ADR-054: Baza odniesienia dla hydraulic_length_km — outlet_flow_dist_m

**Data:** 2026-08-02
**Status:** Przyjeta

**Kontekst:** Diagnoza feedbacku testera #11 wykazala, ze `CatchmentGraph.aggregate_stats()` liczyl `hydraulic_length_km` niepoprawnie dla wiekszosci zlewni. `max_flow_dist_m` (z `pyflwdir.stream_distance()`) przechowuje odleglosc KAZDEJ komorki do ujscia CALEGO basenu, nie do ujscia wybranej podzlewni. Dla zlewni zrodliskowych (jednowezlowych, ~52% wszystkich podzlewni na kazdym progu) warunek `relative_dist > 0` byl zawsze falszywy, co wpychalo kod w fallback zwracajacy wartosc bezwzgledna — zawyzenie mediana 3.79-19.50x w zaleznosci od progu (100k/10k/1000). Dla zlewni wielowezlowych odejmowana byla odleglosc najdalszej komorki podzlewni ujsciowej zamiast odleglosci samego punktu ujscia — zanizenie (mediana 0.80x, najgorszy przypadek 0.03x). Niezaleznie od tego, bledna byla tez etykieta `length_km` w GeoJSON drogi splywu (surowy `max_flow_dist_m`, bez zwiazku z `aggregate_stats()`). Skazone pola: `length_km`, `hydraulic_length_km`, `longest_flow_path_km`, wskazniki ksztaltu (Cw/Cf/Cl), `tc` (Kirpich/NRCS) → caly hydrogram. Granica zlewni i pozostale pola geometryczne (`area_km2`, `perimeter_km`, `channel_slope` z `trace_main_channel()`) byly poprawne — blad dotyczyl wylacznie interpretacji `max_flow_dist_m`.

**Decyzja:** Jedna definicja wielkosci bazowej — rzeczywista odleglosc splywu w PUNKCIE UJSCIA podzlewni — uzywana konsekwentnie we wszystkich miejscach liczacych dlugosc drogi splywu. Zamiast probkowania rastra `stream_distance.tif` w warstwie odczytu (wariant szybszy, ale wymagajacy przekazania wspolrzednych ujscia do czysto-grafowego `aggregate_stats()`), wybrany zostal wariant architektonicznie czystszy: nowa kolumna `stream_catchments.outlet_flow_dist_m` (migracja 003) wypelniana w miejscu, gdzie trasowana jest droga splywu (`_clip_and_build_path` + `db_bulk`) — koniec zapisywanej geometrii to juz punkt ujscia, wiec odleglosc jest dostepna bez dodatkowych obliczen. `aggregate_stats()` liczy `hydraulic_length_km = (max(max_flow_dist_m[indices]) − outlet_flow_dist_m[outlet]) / 1000` — jedno odejmowanie, bez specjalnego przypadku dla zlewni jednowezlowych. Fallback bezwzgledny (`self._hydraulic_length_km`) zostal usuniety; przy braku danych (np. `outlet_flow_dist_m IS NULL` przed backfillem) uzywany jest fallback ZANIZAJACY (`max_flow_dist_m[outlet] / 1000`) z ostrzezeniem w logu — bezpieczniejszy kierunek bledu niz przeszacowanie wplywajace na `tc`. Etykieta `length_km` w `_build_flow_path_geojson()` przeliczona z tej samej bazy co morfometria. Backfill istniejacych 54390 rekordow (`scripts/backfill_outlet_flow_dist.py`) przez probkowanie `stream_distance.tif` w `ST_EndPoint(longest_flow_path_geom)` — bez ponownego uruchamiania pipeline'u; wynik: 0 NULL, 0 zawyzen po weryfikacji. Pipeline (`process_dem.py` + `db_bulk.py`) zapisuje kolumne w kolejnych przebiegach. Tryb precise dziedziczy naprawe automatycznie (ta sama `aggregate_stats()` z `outlet_idx=clicked_idx`) z aproksymacja: baza to odleglosc ujscia WEZLA zawierajacego klik, nie dokladny punkt klikniecia na rastrze.

**Konsekwencje:**
- (+) Jedna spojna definicja bazy dla wszystkich miejsc liczacych dlugosc drogi splywu — koniec rozbieznosci etykiety GeoJSON vs morfometria
- (+) `aggregate_stats()` pozostaje czysto grafowa operacja, bez zaleznosci od rastra w warstwie odczytu
- (+) Backfill bez ponownego przetwarzania NMT (~45 min pipeline) — probkowanie istniejacego rastra `stream_distance.tif`, ~54k rekordow
- (+) Naprawia jednoczesnie 3 niezalezne bledy zdiagnozowane w feedbacku #11: fallback bezwzgledny (zlewnie zrodliskowe), zla wielkosc odejmowana (zlewnie wielowezlowe), niespojna etykieta GeoJSON
- (-) Kolejna kolumna w `stream_catchments` blisko duplikujaca informacje juz obecne w `longest_flow_path_geom` (koniec geometrii) — akceptowalne, bo unika kosztownego `ST_EndPoint()` przy kazdym zapytaniu `aggregate_stats()`
- (-) Tryb precise pozostaje z aproksymacja (baza = ujscie wezla, nie dokladny punkt klikniecia) — poza zakresem tej naprawy, blad rzedu rozmiaru pojedynczej podzlewni
- (-) Wymaga jednorazowego backfillu przy wdrozeniu produkcyjnym (`alembic upgrade head` + `python -m scripts.backfill_outlet_flow_dist` + restart API) — dane historyczne pozostaja bledne do czasu wykonania

---

## ADR-057: Pozyskiwanie danych wylacznie przez Kartograf

> **Amended by [ADR-061](decisions/0061-kartograf-data-output.md) (2026-10-25):** exception a) is closed; see the update of 2026-10-25
> at the end.

**Data:** 2026-09-28
**Status:** Przyjeta

**Kontekst:** Przygotowanie pelnego pobrania NMT 5m dla calej Polski i naprawa nastepujaca po nim ujawnily, ze Hydrograf w kilku miejscach omijal Kartograf i reimplementowal wlasna logike pozyskiwania danych przestrzennych, mimo ze biblioteka ma ja juz wbudowana:
1. `utils/sheet_finder.py::get_sheets_for_bbox()` mial blad probkowania (`step_lon=0.04°` wiekszy niz rzeczywisty arkusz 1:10000, 0.03125°), cicho gubiac ~22% kolumn arkuszy (naprawione w `e9bfc55`) — sam fakt istnienia rownoleglej implementacji obok `kartograf.find_sheets_for_bbox()` byl przyczyna.
2. Sciezka punkt+bufor (`get_sheets_for_point_with_buffer()`, uzywana przez `download_dem.py --lat/--lon` i `prepare_area.py`) dzielila arkusz 1:25000 na 1:10000 siatka 2×4 zamiast zagniezdzonego 2×2 wedlug GUGiK — calkowicie bledne godla. Przyklad: punkt 52.41°N 16.915°E, bufor 2 km — 6 godel ze starej implementacji vs 9 poprawnych z Kartografa, zero czesci wspolnej. Sciezka `--geometry` (bootstrap, pelne pobranie Polski) juz uzywala `kartograf.find_sheets_for_geometry()` i nie byla dotknieta. Naprawa: nowy `utils/sheet_lookup.py::sheets_for_point_buffer()` — cienki wrapper delegujacy do `kartograf.find_sheets_for_bbox()` (WGS84→EPSG:2180 przez `transform_wgs84_to_pl1992`, `kartograf.BBox`). Podmieniony w `download_dem.py` i `prepare_area.py` (`75dc859`). `utils/sheet_finder.py` (~616 linii) i jego testy usuniete (`e9d940d`).
3. Odwrotny przypadek: `download_landcover.py::_discover_teryts_grid()` (legacy fallback WFS PRG, ADR-045) korzysta z **prywatnej** metody `Bdot10kProvider._get_teryt_for_point()`, bo Kartograf 0.6.1 nie ma publicznego API "TERYT dla punktu bez pobierania danych" (`download_by_bbox`/`download_by_godlo` pobieraja cala paczke powiatu). Zamiast usuwac (brak publicznej alternatywy w 0.6.1), zabezpieczono jawnym guardem (`RuntimeError` przy braku/niewywolywalnosci metody) i testem kontraktowym pinujacym sygnature (`1524992`).

**Decyzja:** Pozyskiwanie danych przestrzennych z zewnetrznych zrodel (GUGiK, BDOT10k, CORINE, SoilGrids) odbywa sie wylacznie przez Kartograf — Hydrograf nie utrzymuje rownoleglych implementacji logiki, ktora biblioteka ma juz wbudowana (konwersja wspolrzedne→godlo, bbox/geometria→arkusze, pobieranie warstw). Gdy Kartograf 0.6.1 nie ma publicznego API dla potrzebnego przypadku, dopuszczalne jest korzystanie z prywatnego API pod warunkiem jawnego guardu (czytelny blad zamiast cichej awarii przy upgradzie biblioteki) i testu kontraktowego pinujacego sygnature. Pozostajemy na Kartograf 0.6.1 — bez zmian w repozytorium Kartografa teraz; luki dokumentowane ponizej jako wyjatki, do rozwiazania przy przejsciu na 0.7.0.

**Udokumentowane wyjatki:**
- a) **WFS PRG TERYT discovery** (`download_landcover.py`, ADR-045) — glowna sciezka to zapytanie WFS do PRG GUGiK (poza Kartografem, publiczne API panstwowe). Fallback `_discover_teryts_grid()` na awarie WFS korzysta z prywatnego `Bdot10kProvider._get_teryt_for_point()`, zabezpieczony guardem + `TestBdot10kPrivateApiContract` (`1524992`).
- b) **Post-processing wynikow Kartografa** — `merge_hydro_gpkgs()` (scalanie warstw hydro z wielu GPKG BDOT10k, `download_landcover.py`) i mozaikowanie/VRT rastrow NMT (`core/raster_io.py`, `scripts/process_dem.py`) pozostaja po stronie Hydrografu — Kartograf 0.6.1 nie ma funkcji mozaikowania; `mosaic_and_crop` istnieje dopiero na branchu develop Kartografa (planowane 0.7.0, niewydane).
- c) **`scripts/download_sewer.py`** — poza domena Kartografa z zalozenia (ADR-051): dane sieci kanalizacyjnej pochodza od uzytkownika (upload pliku/WFS/DB/URL wskazany przez uzytkownika), nie z publicznych zasobow GUGiK/BDOT10k/CORINE, ktore obsluguje Kartograf.

**Kandydaci do upstreamu przy przejsciu na Kartograf 0.7.0:**
- Publiczne `discover_teryts_for_bbox()` (TERYT dla bbox bez pobierania danych) — usunieloby wyjatek (a); wzorzec implementacji WFS juz istnieje w Kartografie: `kartograf/providers/pl/gugik_laz.py` (branch develop).
- `mosaic_and_crop` — zmniejszyloby zakres wyjatku (b) do samego `merge_hydro_gpkgs()`.

**Konsekwencje:**
- (+) Jedno zrodlo prawdy dla logiki godlo↔wspolrzedne/bbox — koniec rozjazdu miedzy wlasna implementacja a Kartografem (przyczyna dwoch realnych bugow opisanych w kontekscie)
- (+) ~616 linii kodu i towarzyszacych testow usuniete bez utraty funkcjonalnosci (`sheet_finder.py` → `sheet_lookup.py`, cienki wrapper)
- (+) Wyjatki jawnie udokumentowane i zabezpieczone (guard + test kontraktowy) zamiast cichych zaleznosci od prywatnego API
- (-) Fallback TERYT nadal zalezy od prywatnego API Kartografa — upgrade biblioteki moze wymagac interwencji (guard zamienia cichy blad w czytelny `RuntimeError`, nie eliminuje ryzyka)
- (-) Mozaikowanie rastrow/GPKG pozostaje zduplikowana logika wzgledem `mosaic_and_crop` do czasu wydania 0.7.0
- (-) Pozostanie na 0.6.1 oznacza brak dostepu do nowszych publicznych API (`discover_teryts_for_bbox`, `mosaic_and_crop`) do odwolania

**Aktualizacja 2026-10-08 (Kartograf 0.7.0):** Hydrograf przeszedl na Kartograf 0.7.0. Decyzja bez zmian. Wyjatki:
- a) zostaje - 0.7.0 nadal nie ma publicznego "TERYT dla bboxa/punktu bez pobierania danych"; `Bdot10kProvider._get_teryt_for_point(self, x, y, timeout=30)` bez zmian sygnatury, import z publicznego `kartograf` (modul przeniesiony do `kartograf.providers.pl.bdot10k`); guard i test kontraktowy zostaja.
- b) zostaje - `kartograf.download_pl_cutout` (publiczne) i `kartograf.transport.mosaic.mosaic_and_crop` (nieeksportowane, krok wewnetrzny) daja identyczny pikselowo wynik i glosne braki, ale NIE zastepuja VRT Hydrografu: tworza fizyczny GeoTIFF (koszt dysku/czasu przy duzych obszarach), odrzucaja arkusze PL-2000, a przy roznej fazie siatki rzucaja `GridMismatchError`. `merge_hydro_gpkgs()` bez odpowiednika.
- c) bez zmian.
Kandydat do upstreamu "publiczne discover_teryts_for_bbox()" pozostaje otwarty.

**Update 2026-10-25 ([ADR-061](decisions/0061-kartograf-data-output.md), Kartograf 0.8.0 head):** exception a) is closed: Kartograf has the public `discover_teryts_for_bbox`, and `download_landcover(bbox=)` finds the counties of an area itself, so the WFS code of Hydrograf, the fallback through the private method and its contract test are deleted. Exceptions b) and c) stand.
