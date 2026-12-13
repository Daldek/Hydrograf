# PROGRESS — Hydrograf

The current state, the next steps and the questions for the author (DOC-6.1; [ADR-010](DECISIONS.md#adr-010-kondensacja-progressmd-z-975-do-75-linii): PROGRESS
holds the current state, the history stays in git). The full file up to 2026-11-10, with the
logs of every session, is `git show 39849f0:docs/PROGRESS.md` (hashes there that predate
2026-10-08 belong to the history before its rewrite). Changes for users are in
[CHANGELOG.md](CHANGELOG.md), decisions in [DECISIONS.md](DECISIONS.md), open items that are not
scheduled in [BACKLOG.md](BACKLOG.md) and [TECHNICAL_DEBT.md](TECHNICAL_DEBT.md).

## Status

| Component | State | Note |
|---|---|---|
| API (FastAPI + PostGIS) | done | `/api/v1` from the command catalog ([ADR-091](decisions/0091-api-v1-command-catalog-envelopes-and-jobs.md); [ARCHITECTURE §2.2](ARCHITECTURE.md#22-api-endpoints)): 14 commands, envelopes `hydrograf-result/1`, the hydrograph and the network as jobs, OpenAPI at `/api/v1/openapi.json`; the map tiles stay at `/api/tiles/`. Errors are `application/problem+json` with the codes of the Nogat registry and texts by `Accept-Language` ([ADR-059](decisions/0059-rest-errors-as-problem-json.md)). Delineation precomputed on the in-memory catchment graph ([ADR-021](DECISIONS.md#adr-021-graf-zlewni-czastkowych-zamiast-rastrowych-operacji-runtime), [ADR-050](DECISIONS.md#adr-050-unified-delineate-watershed-endpoint)), escalated over the thresholds of the graph above 300 sub-catchments, and precise; every worker reloads the graph when the network in the database changes (`07112ce`). „Identyfikuj” (`GET /api/v1/point/identify`), terrain profile with the water of the analysis results, the catchment's design depth, MVT tiles, admin routes. |
| Hydrographs | done | SCS-CN (AMC I–III, own rainfall series), SCS, Snyder and Nash (Lutz, urban regression) unit hydrographs of Hydrolog; tc only from Hydrolog on the inputs each method defines (C and N from the user); the hand-off to Hydrolog ([ADR-068](decisions/0068-handoff-to-hydrolog-built-by-the-api.md)); PMAXTP design depth as the Thiessen mean of the watershed ([ADR-069](decisions/0069-pmaxtp-watershed-mean-by-thiessen-polygons.md)); limit 250 km². |
| DEM preprocessing | done | pyflwdir on one raster or by PGW units ([ADR-071](decisions/0071-pgw-units-and-boundary-event-routing.md), opt-in `--units`, one fill of the whole grid); F1–F7 memory fixes (`652eec6`); stream burning with the directions of [ADR-077](decisions/0077-burned-lines-flow-the-way-of-their-watercourse.md); enclosed nodata filled on request ([ADR-073](decisions/0073-fill-enclosed-nodata.md)); the bootstrap refuses NMT sheets that leave the area uncovered ([ADR-076](decisions/0076-bootstrap-refuses-nmt-sheets-that-leave-the-area-uncovered.md)); thresholds 10 000, 100 000, 1 000 000 and 10 000 000 m²; flow path heads and channel sources measured ([ADR-070](decisions/0070-flow-path-heads-measured-in-preprocessing.md)). |
| Land cover, soils, CN | done | Land cover from the BDOT10k partition by its attributes ([ADR-074](decisions/0074-land-cover-from-the-bdot10k-partition-and-its-attributes.md)), the soil under the wetlands is group D and the lawns of KUSK/KUKO are open space ([ADR-078](decisions/0078-wetlands-are-soil-group-d-and-lawns-are-open-space.md)); the soil groups of the least permeable SoilGrids layer of 0–100 cm by default, `soil.hsg_depth_rule` ([ADR-079](decisions/0079-soil-groups-from-the-least-permeable-layer.md), in `develop` since `b38b657`; Hydroni's run 4 and, since 2026-11-12, production have them); the CN is that of the soil-cover complexes from Hydrolog's TR-55 table, computed at query time ([ADR-075](decisions/0075-cn-of-soil-cover-complexes.md) and its amendments of 2026-11-09; migration 006 dropped `land_cover.cn_value`). The export of catchment parameters gives CN AMC I/II/III and the control columns of the weighted runoff. |
| Producers | done | Hydrograf 0.8.4 (branch `chore/release-0.8.4`) pins the tags Obserwator `v3.10.0` (`>=3.1.0,<4`), Hydrolog `v0.14.2` (`>=0.11.0,<0.15`) and Kartograf `v0.12.0` (`>=0.10.0,<0.13`) of Nogat's release set v0.9.0 (candidate-24, the release round of 2026-12-13, REL-6.4); during the round `develop` pinned Obserwator's commits `a18a1ae`, then `efda7db` (`chore/candidate-24-pins`, `chore/candidate-24-pins-2`). Hydrograf 0.8.3 (branch `hotfix/0.8.3`) pinned the tags Obserwator `v3.9.8` (`>=3.1.0,<4`), Hydrolog `v0.14.2` (`>=0.11.0,<0.15`) and Kartograf `v0.12.0` (`>=0.10.0,<0.13`) of Nogat's release set v0.8.0 (candidate-23, the release round of 2026-12-11, REL-6.4). Hydrograf 0.8.2 (branch `hotfix/0.8.2`) pinned the tags Obserwator `v3.9.7` (`>=3.1.0,<4`), Hydrolog `v0.14.1` (`>=0.11.0,<0.15`) and Kartograf `v0.12.0` (`>=0.10.0,<0.13`) of Nogat's release set v0.8.0 (candidate-22, the release round of 2026-12-11, REL-6.4); during the patch's work the branch pinned the tags Obserwator `v3.9.6`, Hydrolog `v0.14.0` and Kartograf `v0.11.0`. Hydrograf 0.8.1 (branch `hotfix/english-identifiers`) pinned the tags Obserwator `v3.5.1` (`>=3.1.0,<4`), Hydrolog `v0.11.1` (`>=0.11.0,<0.12`; during the patch's work the commit `20b3f67` of its `hotfix/english-identifiers`) and Kartograf `v0.10.1` (`>=0.10.0,<0.11`) of Nogat's release set candidate-20 (the release round of 2026-12-03, REL-6.4). Hydrograf 0.8.0 (branch `chore/release-0.8.0`) pinned the tags Obserwator `v3.5.0` (`>=3.1.0,<4`), Hydrolog `v0.11.0` (`>=0.11.0,<0.12`, was `>=0.10.0,<0.11`) and Kartograf `v0.10.0` (`>=0.10.0,<0.11`, was `>=0.9.0,<0.10`) of Nogat's release set candidate-19 (the release round of 2026-12-01, REL-6.4). Hydrograf 0.7.3 (branch `fix/nogat-1.5-sync`) pinned the tags Obserwator `v3.3.2` (`>=3.1.0,<4`) and Hydrolog `v0.10.2` (`>=0.10.0,<0.11`) of Nogat's release set candidate-18 (the release round of 2026-11-29, REL-6.4), with Kartograf `v0.9.0`. Hydrograf 0.7.2 (branch `fix/hydrolog-0.10.1`) pinned Hydrolog's tag `v0.10.1` (`>=0.10.0,<0.11`) of Nogat's release set candidate-17 (the release round of 2026-11-28, REL-6.4), with Obserwator `v3.3.1` and Kartograf `v0.9.0`. Hydrograf 0.7.1 (branch `fix/obserwator-3.3.1`) pinned the tags of Nogat's release set candidate-17 (the release round of 2026-11-28, REL-6.4): Obserwator `v3.3.1` (`>=3.1.0,<4`), with Kartograf `v0.9.0` and Hydrolog `v0.10.0`. Hydrograf 0.7.0 (branch `chore/release-0.7.0`) pinned the tags of Nogat's release set candidate-16 (the release round of 2026-11-25): Obserwator `v3.3.0` (`>=3.1.0,<4`) and Hydrolog `v0.10.0` (`>=0.10.0,<0.11`), with Kartograf `v0.9.0` (`>=0.9.0,<0.10`); during the round the branch pinned the commits of the candidate, Obserwator `2637350` and Hydrolog `d65472b`. Hydrograf 0.6.1 pinned the tags of the release round of 2026-11-24: Kartograf `v0.9.0` (`>=0.9.0,<0.10`), Obserwator `v3.2.1` (`>=3.1.0,<4`) and Hydrolog `v0.9.1` (`>=0.9.0,<0.10`); during the round `develop` pinned the commits of Nogat's release set candidate-13 (branch `chore/pins-candidate-13`): Kartograf `05052b3` (0.9.0.dev0, `>=0.9.0.dev0,<0.10`), Obserwator `1ffe40d` and Hydrolog `1b25a91`. Hydrograf 0.6.0 pinned the tags of the release round of 2026-11-21: Hydrolog `v0.9.0` (`>=0.9.0,<0.10`) and Obserwator `v3.1.0` (`>=3.1.0,<4`), with Kartograf `v0.8.2` (`>=0.8.0,<0.9`); before the release `develop` pinned their development heads, `dbbbdb5` and `1a11df5` (`feat/hydrolog-0.9.0`, Next 19), then `56771c6` and `de06926` (`chore/pins-round`) and `64f6e21` and `4bf0ce3` (`chore/copies-round`, 2026-11-22), the commits of Nogat's release set candidate-11. Hydrograf 0.5.2 pinned the tags of Nogat's release set candidate-10: Kartograf `v0.8.2`, Obserwator `v3.0.1`, Hydrolog `v0.8.1`. On 2026-11-21 (read only) production's checkout was `a86e8ce` (release v0.5.1: Kartograf `v0.8.1`, Obserwator `v3.0.1`, Hydrolog `v0.8.1` in `hydro_api`) and Hydroni's `a46adb4` (candidate-3: Hydrolog `930915d`, Kartograf `d0990c8`, Obserwator `f9f4ee7`). The network hand-offs go to Hydrolog's GUI (`127.0.0.1:8070`). A Kartograf store shared with Archiwista is read only through closed Archiwista sets ([ADR-067](decisions/0067-archiwista-sets-as-the-only-kartograf-input.md)). |
| Front end | done | Nogat visual identity and Archiwista's shell ([ADR-065](decisions/0065-nogat-visual-identity-and-archiwista-shell.md)), modes Przeglądanie / Wybierz zlewnię (options „Jedna zlewnia” and „Sieć zlewni” over the map) / Profil terenu / Identyfikuj. The top-bar „Instrukcja” button opens the welcome dialog; the user guide is a scrolling page with a TOC and chapters, while `docs/Hydrograf-prezentacja.html` remains a slide deck. The welcome text and guide name the data area from `frontend/data/instance.json`; external analyses come from `frontend/data/results/index.json` (SFINCS), alongside the MZP overlay and `?v=` asset versions. Nogat's GUI kit 1.4.1 in `frontend/nogat/` (1.4.0 in v0.7.3; [ADR-082](decisions/0082-nogat-kit-menu-and-handoff.md) to [ADR-086](decisions/0086-admin-panel-on-the-nogat-kit.md), [ADR-089](decisions/0089-shared-base-maps-from-the-nogat-kit.md)): the top-bar menu „Aplikacje” of the GUIs in `HYDROGRAF_GUI` or the table `gui` of NOGAT_CONFIG's file (`GET /api/v1/gui`), the hand-off through `nogat-handoff.js`, the providers' strip, the base maps (below), the regulamin template 1.1 and the admin panel. The map is MapLibre GL JS 6.14.0's on `integration/0.8.0` ([ADR-092](decisions/0092-the-map-on-maplibre-gl-js.md), Map on MapLibre below), Leaflet's in v0.7.3. |
| Network delineation | done | The job of `network delineate` (`POST /api/v1/jobs`) and its preview on the catchment graph `POST /api/v1/network/preview` ([ADR-091](decisions/0091-api-v1-command-catalog-envelopes-and-jobs.md)), the option „Sieć zlewni” of „Wybierz zlewnię” in two stages (the preview after every change of the points, then „Oblicz charakterystyki”) and one hand-off of the network to Hydrolog's Sieć ([ADR-080](decisions/0080-network-delineation-at-control-points.md), amended on 2026-11-11 by the plan `2026-11-11-network-nodes`: every point is a node, `J` at a confluence it is drawn to within 50 m up or down, `P` elsewhere, numbered from the closing section up, the outlet `O`; [ADR-081](decisions/0081-network-preview-on-the-catchment-graph.md)); the plans `2026-11-10-network-delineation`, `2026-11-11-network-preview` and `2026-11-11-network-nodes` are done. Merged into `develop` with `feat/network-nodes` on 2026-11-11; networks above 60 M cells stay refused. Open methodology: Next 10. |
| Admin panel | done | Step 3 of Nogat's plan `2026-11-13-admin-panel` (DEV-15.13, ECO-067, kit 0.7.0; [ADR-086](decisions/0086-admin-panel-on-the-nogat-kit.md)): `/admin/` is the kit's `<nogat-admin>` („Zgłoszenia”, „Statystyki”, „Stan”, then „Zasoby”, „Przetwarzanie NMT”, „Czyszczenie”, „Granice i kanalizacja”), `/admin` answers 308, `/admin.html` and Bootstrap are gone; `status` (database, catchment graph, data directory) replaces `dashboard`, `stats` reads `stats.jsonl`; no generated key (`admin_key_not_configured`); admin answers `no-store`, the panel's requests limited, not counted. The reports of the old form keep their `legacy` member, which the kit's view does not show (Next 14). Merged into `develop` on 2026-11-14 (`aa975b0`) and deployed; Next 13. The area map of „Przetwarzanie NMT” draws the kit's first allowed raster base map under an `img-src` with `data:` ([ADR-089](decisions/0089-shared-base-maps-from-the-nogat-kit.md), below) in v0.7.3; on `integration/0.8.0` it is MapLibre GL JS 6.14.0's, drawn by the kit's `maplibreBasemap` without `data:` ([ADR-092](decisions/0092-the-map-on-maplibre-gl-js.md)). |
| Storm sewer | done | [ADR-051](DECISIONS.md#adr-051-integracja-kanalizacji-deszczowej-2026-03-27), [ADR-052](DECISIONS.md#adr-052-jawna-topologia-sieci-kanalizacyjnej-przebudowa); no data source yet ([BACKLOG](BACKLOG.md)). |
| Provider attribution | done | The author's order of 2026-11-13, step 4 of Nogat's plan `2026-11-13-provider-attribution` (DEV §20, ECO-060; [ADR-083](decisions/0083-provider-attribution-in-every-product.md), plan `2026-11-13-provider-attribution`): the lines the PMAXTP terms require (PS, PP, M and the terms line RK) from `core/attribution.py` in the hydrograph response and its hand-off, the panel, the exports, an own series copied from PMAXTP, the results manifest's layer, point card and profile, `analyze_watershed` and the guide and slides. Merged into `develop` on 2026-11-13 (`12b2a7e`). |
| Public service (regulamin, limit, logs, statistics, form) | done | The author's order of 2026-11-13, step 3 of Nogat's plan `2026-11-13-gui-terms` (DEV-15.7 to DEV-15.12, DEV-18.1, ECO-061 to ECO-063; [ADR-084](decisions/0084-public-service-terms-limit-and-statistics.md), plan `2026-11-13-public-gui`): Nogat's regulamin at `/regulamin.html` from `[nogat.operator]` of NOGAT_CONFIG, the footer and the menu's `terms`; 300 requests in 60 s per client address in the app (tiles 3,000, the form 5 in 5 minutes), 429 as a Polish page or `rate_limited`; logs without addresses, at most 14 days (since [ADR-085](decisions/0085-gugik-and-soilgrids-lines-own-files-and-logs.md) the API's own files, below); daily totals in `<data_dir>/hydrograf/stats.jsonl`; „Zgłoś uwagę” with the text and the view's context, migration 007; one API process. Merged into `develop` on 2026-11-13 (`57d0da3`). Next 14. |
| One strip of the providers' lines | done | The author's request of 2026-11-13, step 4 of Nogat's plan `2026-11-13-compact-attribution` (DEV-20.5, DEV-20.7, ECO-064; [ADR-083](decisions/0083-provider-attribution-in-every-product.md) amended, plan `2026-11-13-compact-sources`): the map shows PS and PP once in the kit's strip `<nogat-sources>` under the map and the panels („Źródła i warunki” opens every line and the terms), no block of lines in the panel, legend, (i), card or drawer; the welcome dialog shows the full lines and terms of `GET /api/v1/terms`; the phone sheets stop above the strip; exports, hand-off and API unchanged. Merged into `develop` on 2026-11-13 (`6615439`). |
| The providers' terms linked, not restated | done | Nogat ECO-065 (Nogat's develop `b29eada`; [ADR-083](decisions/0083-provider-attribution-in-every-product.md) and [ADR-084](decisions/0084-public-service-terms-limit-and-statistics.md) amended): PMAXTP's `terms_notice` is RK alone, „Regulamin danych PMAXTP: https://klimat.imgw.pl/opady-maksymalne”, without the notice N; `core/terms.py` without `imgw-terms`; `analyze_watershed` tells terms lines by „Regulamin <whose terms>: <address>” and drops the retired lines on merge; guide, slides and PDF; kit and hand-off schema copied. Merged into `develop` on 2026-11-13 (`d515aad`). |
| Regulamin 1.0 corrected, GUGiK's and ISRIC's lines, logs of ECO-066 | done | Step 3 of Nogat's plan `2026-11-13-terms-fix` (approved 2026-11-13; [ADR-085](decisions/0085-gugik-and-soilgrids-lines-own-files-and-logs.md)): kit 0.6.2 (Nogat `5703c53`), `BLOCKS` without `copernicus` and `esri`; G and SG in every response, export, image and hand-off of NMT, BDOT10k and SoilGrids data, dated from `sources` of `instance.json`, GK and SK in the strip; the orthophoto of GUGiK; the libraries in `frontend/vendor/`, CSP `'self'`; the logs of Nogat ECO-066 (`core/nogat_logging.py`, `<state_dir>/hydrograf/logs`, nginx without logs, Docker `local`). Merged into `develop` on 2026-11-14 (`f3a6c0e`) and deployed; Next 13. |
| CI of 2026-11-14 | done | The `audit` job: opentelemetry-api 1.45.2 for CVE-2026-126360 (`pip-audit` clean). The `gate` job of Python 3.15 (reported only): Fiona 1.10.1 has no 3.15 wheel, so the job installs `libgdal-dev` and uv builds Fiona from the sdist (checked locally: Fiona on the system GDAL beside rasterio's bundled GDAL on 3.15). When Fiona publishes 3.15 wheels the step can go. Merged into `develop` on 2026-11-14 (`58d5238`). |
| Dead and duplicated code | done | The author's request of 2026-11-14: functions without callers or only with their own tests, the re-exports of `scripts/process_dem.py`, settings and `config.yaml` keys that nothing read, the staging LAN binding of S7 and front-end functions and exports without callers removed ([CHANGELOG](CHANGELOG.md), Removed); the rmtree helper, the sheet box and the map colour helpers have one implementation. Kept on purpose: the routes, validators and response fields that vulture flags, the reference functions of the equivalence tests (`zonal_min`, `zonal_elevation_histogram`, `normalize_elevation`), the CRS constants of [TECHNICAL_DEBT](TECHNICAL_DEBT.md) and the old columns of the feedback (Next 14). `stream_catchments.hydraulic_length_km` is now written and never read: dropping it needs a migration. Merged into `develop` on 2026-11-14 (`f6f689e`). |
| No footer | done | The author's decision of 2026-11-14 (Nogat DEV-15.7, DEV-15.8; [ADR-084](decisions/0084-public-service-terms-limit-and-statistics.md) amended): the footer and its statement are gone from the map and the guide; „Regulamin” is the last item of the rail (the bottom bar on phones) and of the guide's table of contents, besides the menu and the welcome window's „Regulamin serwisu”. `scripts/gate.sh` on `feat/no-footer`: 2,379 passed, 170 deselected, coverage 87.2 %. Merged into `develop` on 2026-11-14 (`bbd3792`) and deployed (production `1577dbc`). |
| Tests and gate | done | `scripts/gate.sh` on the head of `feat/network-nodes` (2026-11-11): 2,225 passed, 170 deselected, coverage above the floor of 80 %; on `feature/nogat-kit` (2026-11-12, merged as `48bf24a`): 2,244 passed, 170 deselected, coverage 87.0 %; on `fix/provider-attribution` (2026-11-13): 2,260 passed, 170 deselected, coverage 87.1 %; on `feature/public-gui` (2026-11-13): 2,323 passed, 170 deselected, coverage 87.5 %; on `feature/compact-sources` (2026-11-13): 2,325 passed, 170 deselected, coverage 87.5 %; on `fix/minimal-provider-texts` (2026-11-13): 2,325 passed, 170 deselected, coverage 87.5 %; `db` tests on `b5e1154`: 158 passed, 1 skipped (the integration test of the network endpoint was updated for the plan `2026-11-11-network-nodes` and not run against PostGIS since). CI in `.github/workflows/ci.yml`. |
| Browser tests of the map | done | Step 1 of Nogat's plan `2026-11-24-hydrograf-maplibre` (branch `test/e2e-map`, merged into `develop` at `99af605`, released in v0.7.0): `backend/tests/e2e/`, 16 files, marker `e2e`, the CI job `e2e`; `Hydrograf.map.describe()` and `nameOverlay()` in the front end ([ARCHITECTURE §4.2.1](ARCHITECTURE.md#421-map-maplibre-gl-js), §11). The session fixture runs `river_network_dem` (with a pit for the depressions) through `process_dem` into a private database and a temporary data root, serves the API under uvicorn and the pages as `docker/nginx.conf` routes them with its two CSP values; the outside base maps and the MZP WMS answer from `tests/e2e/recorded/` (2026-11-25). Each bullet of the plan's step-1 tests has its tests; of the four defects of the Leaflet map they found, v0.7.0 fixed three and the map on MapLibre the fourth (Next 20). |
| Shared base maps | done | Step 4 of Nogat's plan `2026-11-24-shared-base-maps` (DEV-15.15, ECO-089, kit 1.3.0; [ADR-089](decisions/0089-shared-base-maps-from-the-nogat-kit.md)), branch `feat/shared-basemaps`, merged into `develop` at `d8cbb07`, released in v0.7.0: the kit's `<nogat-basemaps>` in „Podkłady kartograficzne” fed by `GET /api/v1/basemaps` and drawn by the kit's Leaflet adapter, on `integration/0.8.0` by its `maplibreBasemap` ([ADR-092](decisions/0092-the-map-on-maplibre-gl-js.md); OpenFreeMap in the kit's grey style with Noto Sans vendored, the choice kept in the browser, „Podkład nie odpowiada” in the list and on the map, the Polish credit folded on a phone); the settings `basemaps`, `basemap_mirrors`, `basemap_extra` (a wrong one stops the API at start); the regulamin's `osm` block only with an OSM base map; nginx's CSP with the catalogue's origins (`tests/contract/test_nginx_csp.py`); the admin area map through the kit, its `img-src` with `data:` in v0.7.0 (e2e defect 4 fixed), without it on MapLibre. The guide's picture of „Warstwy” retaken on 2026-11-25. Next 21. |
| Charts on the kit | done | Step 5 of Nogat's plan `2026-11-24-unified-charts` (DEV-15.16, ECO-090, kit 1.3.0; [ADR-090](decisions/0090-charts-on-the-nogat-kit.md)), branch `feat/kit-charts`, merged into `develop` at `7e65565`, released in v0.7.0: the six charts drawn by `nogat-chart.js` through `js/nogat.js` (zoom, pan, reset, the bar, the readout by pointer, finger and keys; the profile's readout moves the map marker; land cover and soil groups one bar per class), „PNG” at each chart by `toPng` with the providers' lines, Chart.js removed; `tests/e2e/test_charts.py` (11 tests). Next 22. |
| API v1 (HG1) | done | Step HG1 of Nogat's plan `2026-11-24-latarnik` (Nogat ECO-095, AGI §6; [ADR-091](decisions/0091-api-v1-command-catalog-envelopes-and-jobs.md)), branch `feat/api-v1`, merged into `develop` at `cd9288a`, released in v0.7.0: the command catalog (`commands list`, `commands schema`), `GET /api/v1/server`, the envelopes, the jobs of `hydrograph generate` and `network delineate` (in memory, `jobs.json` for the interrupted ones, 2 per client), `precipitation depth`, the client's address from `X-Forwarded-For` through nginx, the frontend and the admin page on `/api/v1`, `/api` removed but the tiles. Gate, e2e (78 passed, 1 xfailed) and the `db` tests pass. Next 23. |
| Map on MapLibre (0.8.0) | done | Step 2 of Nogat's plan `2026-11-24-hydrograf-maplibre` (M1 to M14; [ADR-092](decisions/0092-the-map-on-maplibre-gl-js.md), superseding [ADR-003](DECISIONS.md#adr-003-leafletjs-zamiast-google-maps)), branch `feat/maplibre` from `develop` `cd9288a` (`385a36c`), merged `--no-ff` into `integration/0.8.0` (`042fcd6`, from `develop` `bfd0e03`, v0.7.3) for Hydrograf 0.8.0 of Nogat's release set candidate-19, merged into `develop` (`505b9fe`) and released in v0.8.0 (2026-12-01, not deployed): the main page's map and the admin dialog's area map on MapLibre GL JS 6.14.0 (Obserwator's four files), `js/map.js` the one owner (`Hydrograf.map.ready`), M4's slots, vector tiles one level lower (`generate_tiles.py` from level 7, the sewer from 9), the flood hazard map from zoom 13 over the whole level below, WebGL 2 required, `worker-src 'self'`; Leaflet, VectorGrid, `maplibre-gl-leaflet`, MapLibre 4.7.1 and `js/sewer.js` gone; the base maps through the kit's `maplibreBasemap`; Nogat's kit 1.4.1 and the error registry of the standard 1.5 (`efc21eb`). On `feat/maplibre`: gate on every commit (2769 passed), the browser suite 87 passed. On `integration/0.8.0` (2026-11-30): the browser suite 87 passed (Chromium, a PostGIS of its own), the contract tests 216 passed, a smoke on the real base maps at 1440 and 390 px without a CSP violation or a console error; the gate of the round is the coordinator's. Next 24. |
| Documentation | in progress | Guide and slide screenshots refreshed from the current live UI on 2026-11-14; the documents of release v0.5.0 ([CHANGELOG](CHANGELOG.md) `[Unreleased]`, the pins → tags in CLAUDE.md, the integration documents and [CROSS_PROJECT_ANALYSIS](CROSS_PROJECT_ANALYSIS.md)) on 2026-11-16, when README and CLAUDE.md were also brought within their budgets (DOC-1.7) by moving the deployment reference to [`docs/USAGE.md`](USAGE.md); the documents of release 0.6.0 checked against its code on 2026-11-22 (README, CLAUDE.md, the CHANGELOG, [ARCHITECTURE](ARCHITECTURE.md), [SCOPE](SCOPE.md), [PRD](PRD.md), the integrations, [INFO_TEXTS_SOURCES](INFO_TEXTS_SOURCES.md), the guide and the slides). The documents still in Polish are listed in Next 7, the local paths in Next 18. |
| Release v0.5.0 | done | Released on 2026-11-16 as a member of the first joint release of the ecosystem (Nogat release set candidate-6; ECO-074): tag `v0.5.0` on `main` (`634fce6`). Its deployment to production is a separate step of the author's. |
| Releases v0.5.1 and v0.5.2 | done | v0.5.1, defect fixes only (the author's approval of 2026-11-17; Next 5): tag `v0.5.1` (`a86e8ce`), 2026-11-18. v0.5.2, nginx 1.31.9 with the pinned images and Kartograf `v0.8.2` of Nogat's release set candidate-10: tag `v0.5.2` (`2f6da1d`), 2026-11-20. |
| Release v0.6.0 | done | The adaptation to Hydrolog 0.9.0 with Nogat's kit 1.1.0, the file names of DEV-19.21, the standard 1.1 and the tags Hydrolog `v0.9.0`, Obserwator `v3.1.0` and Kartograf `v0.8.2` (Next 19); a member of Nogat's release set 0.2.0. The author decided on 2026-11-21 that 0.6.0 holds only this; what was planned for 0.6.0 before is 0.7.0 (Next 5). |
| Release v0.8.0 | done | Released on 2026-12-01 as a member of Nogat's release set candidate-19 (Nogat v0.7.0), by the author's approval of the round of 2026-12-01: `integration/0.8.0` (the map on MapLibre GL JS 6.14.0, [ADR-092](decisions/0092-the-map-on-maplibre-gl-js.md); Nogat's kit 1.4.1 and the error registry of the standard 1.5) merged into `develop` (`505b9fe`), then the branch `chore/release-0.8.0` with the tags Obserwator `v3.5.0`, Hydrolog `v0.11.0` and Kartograf `v0.10.0` (Producers) into `main`, tag `v0.8.0`. The gate on `integration/0.8.0`: 2,769 passed, coverage 88.2 %; `db` 161 passed, 1 skipped; `e2e` 87 passed; the release branch ran them again before its merge. Not deployed: a deployment generates the tiles again, needs WebGL 2 in the browsers and nginx serving `.mjs`, builds the API image again for the pins, and the guide's pictures are retaken ([CHANGELOG](CHANGELOG.md) `[0.8.0]`, „Deployment”; Next 24). |
| Release v0.8.1 (English identifiers) | done | Released on 2026-12-03 as a member of Nogat's release set candidate-20 (Nogat v0.7.1), approved by the author on 2026-12-03 („Ok, dzialaj dalej autonomicznie i zrob wdrozenia D1-D4, jezeli wszystko bedzie ok.”; the plan's step R1): the branch `hotfix/english-identifiers` with the tags Kartograf `v0.10.1`, Obserwator `v3.5.1` and Hydrolog `v0.11.1` (Producers) into `main` by its pull request, tag `v0.8.1`, `main` merged back into `develop`. Step HG1 of Nogat's plan `2026-12-02-english-identifiers` ([ADR-093](decisions/0093-english-identifiers.md)), branch `hotfix/english-identifiers` from `main` `281ae3e` (v0.8.0): the guide at `/guide/` with English anchors and the old ones as aliases, `/instrukcja` answering `308` (nginx), the terms at `/terms.html` with `/regulamin.html` answering `308`, Nogat's kit 1.4.2 and the server schema of standard 1.7, the area of an Archiwista project under `areas/` or `obszary/`, the request fields `hyetograph_*` with `hietogram_*` deprecated until 0.9.0, Hydrolog 0.11.1's names and the hand-off's `hyetograph_type`. Then step HG1s of Nogat's plan `2026-12-02-social-preview-images` ([ADR-094](decisions/0094-social-preview-of-the-start-page.md), Nogat DEV-15.18): the start page's Open Graph tags, `og:url` and `og:image` from the entry `hydrograf` of `[nogat] gui`, and Nogat's `og-image.png` in `frontend/nogat/` with its `nogat.json`. During the work Hydrolog was pinned by the commit `20b3f67` of its `hotfix/english-identifiers`; the release pins the tag `v0.11.1`. The gate on the branch (2026-12-03): 2,809 passed, coverage 88.2 %; `db` 161 passed, 1 skipped; `e2e` 90 passed. The release's local gate was skipped by the author's decision of 2026-12-03 (its diff changes only the version, the documents and the pins); CI on its pull request was the gate. Not deployed: a deployment (D3, after Hydrolog 0.11.1's D1, before Archiwista 0.5.1 migrates a project) builds the API image for the pins, recreates nginx with the new `docker/nginx.conf` and the API for its mount of `./frontend` ([CHANGELOG](CHANGELOG.md) `[0.8.1]`, „Deployment”). |
| Release v0.8.2 (the producers of Nogat v0.8.0) | done | Released on 2026-12-11 as a member of Nogat's release set v0.8.0 (candidate-22), approved by the author on 2026-12-11: the branch `hotfix/0.8.2` from `main` `754bd7c` (v0.8.1) with the tags Kartograf `v0.12.0`, Obserwator `v3.9.7` and Hydrolog `v0.14.1` (Producers), the ranges `kartograf<0.13` and `hydrolog<0.15`, and the audit job without Hydrolog's git dependencies Szkarpawa, Statystyk and Meteorolog; merged into `main`, tag `v0.8.2`, `main` merged back into `develop`. No code changes; CI of the branch was its gate. Not deployed: a deployment builds the API image again for the pins ([CHANGELOG](CHANGELOG.md) `[0.8.2]`, „Deployment”). |
| Release v0.8.3 (the producers of Nogat v0.8.0, candidate-23) | done | Released on 2026-12-11 as a member of Nogat's release set v0.8.0 (candidate-23), approved by the author on 2026-12-11: the branch `hotfix/0.8.3` from `main` `eca373f` (v0.8.2) with the tags Obserwator `v3.9.8` and Hydrolog `v0.14.2` (Producers), Kartograf `v0.12.0` kept, within the unchanged ranges; merged into `main`, tag `v0.8.3`, `main` merged back into `develop`. No code changes; CI of the branch was its gate. Not deployed: a deployment builds the API image again for the pins ([CHANGELOG](CHANGELOG.md) `[0.8.3]`, „Deployment”). |
| Release v0.8.4 (the producers of Nogat v0.9.0, candidate-24) | done | Released on 2026-12-13 as a member of Nogat's release set v0.9.0 (candidate-24, verified by verify-candidate run 49056540145), approved by the author on 2026-12-13 („jest zgoda na scalenie i wydania”): the branch `chore/release-0.8.4` from `develop` `3befaf5` ([ADR-095](decisions/0095-a-project-store-without-root-is-this-hosts-store.md), a project's Kartograf store without `root`) with the tag Obserwator `v3.10.0` (Producers), Kartograf `v0.12.0` and Hydrolog `v0.14.2` kept, within the unchanged ranges; merged into `develop`, `develop` merged into `main`, tag `v0.8.4`. Not deployed: a deployment builds the API image again for the pin ([CHANGELOG](CHANGELOG.md) `[0.8.4]`, „Deployment”). |
| One place for the data (Nogat DEV-18.7) | done | Step S3 of Nogat's plan `2026-12-12-one-place-for-paths` (approved by the author on 2026-12-12), branch `feature/one-place-for-paths` from `develop` `c381bb7`, merged into `develop` (`82d9b02`) on 2026-12-13 and released in v0.8.4: a project's Kartograf store without `root` is this host's store, `HYDROGRAF_KARTOGRAF_ROOT`, else the root Kartograf resolves from `KARTOGRAF_ROOT` or `nogat.toml` (`[kartograf] root`, `<data_dir>/kartograf`), so Archiwista may stop writing `root` ([ADR-095](decisions/0095-a-project-store-without-root-is-this-hosts-store.md); Archiwista's ADR-066, decision 6). Hydrograf's own directories and a compose deployment without paths outside `nogat.toml` are Next 25. |
| Hydraulik integration | blocked | Paused by the author until Hydraulik works well enough ([BACKLOG](BACKLOG.md)). |

### Production

- **Code:** checkout `~/workspace/Hydrograf`, detached at `a86e8ce` (release v0.5.1) when read on 2026-11-21 (read only); before, its local `develop` (0.5.0.dev0) was fast-forwarded on 2026-11-15 to `1577dbc` (the merge of `fix/nginx-resolve`, which gives `resolve` in the nginx upstream to pick up new IPs without reloading the server) with a new image `hydrograf-api:latest` built from it. The default compose project (`hydro_db`, `hydro_api`, `hydro_nginx`) with the development override: the code is mounted from the checkout and served with `--reload`, so an edit there reaches the live API, and the files must be readable by uid 999 (check out under `umask 022`). `docker/nginx.conf` is mounted as one file.
- **GUI kit:** on 2026-11-12, at the author's request, `develop` took `feature/nogat-kit` (`48bf24a`, [ADR-082](decisions/0082-nogat-kit-menu-and-handoff.md)) and the checkout followed; `.env` gained `HYDROGRAF_GUI` with the public addresses of Hydrograf, Hydrolog (`https://hydrolog-test.debever.pl/`), Archiwista (`https://archiwista-test.debever.pl/`) and Obserwator (`https://obserwator-test.debever.pl/`, a placeholder for now), and `hydro_api` was recreated (`docker compose up -d --no-deps api`). `GET /api/gui` answers the table and the public page shows „Aplikacje”.
- **Hydrolog:** develop `e5df06d` (version 0.8.0.dev0, the author's decision 2026-11-14) in production's image and served at `127.0.0.1:8070`; `develop` pins `3ce7ee8` of candidate-5 since 2026-11-15 (the hand-off from Hydrograf routes the network; Hydrolog ADR-0026 warns `diffusion_dominated` where Muskingum-Cunge cannot grid a reach as linear reservoirs).
- **Public service:** `.env` names `NOGAT_CONFIG` and `NOGAT_STATE_DIR`; `~/.config/nogat/nogat.toml` has `[nogat.operator]` with `terms_effective = 2026-11-14`, mounted into the API at `/config/nogat.toml`; the API writes its access and lifecycle records to `~/.local/state/nogat/hydrograf/logs/` (`/state/hydrograf` in the container); `frontend/data/instance.json` was written again on 2026-11-14 at 08:32 UTC with the `sources` that date G; the SFINCS entry of `frontend/data/results/index.json` carries PS, PP, M and RK.
- **Admin key:** since `chore/admin-key-file` (2026-11-14, the author's decision) Compose takes the key from the host file of `ADMIN_API_KEY_HOST_FILE`, `~/.config/nogat/keys/hydrograf-admin.key` (uid 2001, group `hydro-readers` 1002, mode 0640), with `HYDROGRAF_SECRETS_GID=1002`; production's `.env` gets those two lines and an empty `ADMIN_API_KEY` when the branch is checked out, then `hydro_api` is recreated. Hydroni (prod overlay, `user: "2001:2001"`) needs `ADMIN_API_KEY_HOST_FILE` in `hydroni.env` once it moves past this commit: the overlay no longer has the secret `admin_api_key`.
- **Access:** `127.0.0.1:8080`; public `https://hydrograf-test.debever.pl` through a Cloudflare Tunnel. Give testers the `https://` address: the HTTP redirect is a 301, which can turn a POST into a GET.
- **Data:** the Kaczawa above the node 51.222825 N 16.179380 E; boundary `data/boundary/zlewnia_kaczawy_jednostki.gpkg`, the union of the kept units (792.009 km²; `instance.json` says 792.0, soil groups `least-permeable`); the old boundary `zlewnia_kaczawy_790km2_przyciecie.gpkg` (790.564 km²) stays beside it for comparisons. Alembic `007`. **Cache removed from live :8080 (2026-11-15).** Inputs now in the store via Archiwista project `kaczawa` set `2026-1` (194 NMT 5 m sheets, 10 BDOT10k counties, 1 HSG raster, area zlewnia_kaczawy_jednostki.gpkg 792 km²). Validation (no writes) passed: `docker compose run --rm --no-deps -T --user 999:2001 --entrypoint python -v /mnt/magazyn/agent-tmp/hydroni/kartograf:/mnt/magazyn/agent-tmp/hydroni/kartograf:ro -v /mnt/magazyn/agent-tmp/hydroni/projekty:/projekty:ro -e HYDROGRAF_KARTOGRAF_ROOT=/mnt/magazyn/agent-tmp/hydroni/kartograf api -m scripts.bootstrap --project /projekty/kaczawa --set 2026-1 --area-name "zlewnia Kaczawy" --cache-dir /tmp/kcache --skip-infra --skip-serve --dry-run` → exit 0. Real run: same without `-T --entrypoint python … --dry-run` (`api python -m scripts.bootstrap …`). Store must be mounted at its host path; `--user 999:2001` to read the CIFS share.
- **Rules:** run a bootstrap or a DEM run only in a one-off container (`docker compose run --rm --no-deps api ...`), never by `exec` in `hydro_api` (an OOM there takes the API down); `docker builder prune -f` before an image build while Docker's data root is on `/`.
- **Backup and rollback:** `/data/nmt/hydrograf-backup-2026-11-12/` (`hydro_db.dump` of production before the data switch of 2026-11-12, alembic `006`; `kaczawa2_hydro_db.dump`; `SHA256SUMS`; `frontend_data.tar.zst`; `frontend-data-pre/` with the 9 replaced files of `frontend/data`; `frontend-data-new/`; the old `hydro_merged.gpkg`; `env`; `git-head.txt` `a1b5f86`; `tiles_metadata.json`; `switch-2026-11-12.log`; `kaczawa2/`). After the author's acceptance the old database, tiles and DEM tiles were removed on 2026-11-12, so a rollback restores `hydro_db.dump` into a new database and renames it to `hydro_db` with the API stopped, unpacks `frontend_data.tar.zst` over `frontend/data`, puts the old `hydro_merged.gpkg` back and removes `data/boundary/zlewnia_kaczawy_jednostki.gpkg`; the tiles stay, since the stream tables they are made from did not change. The earlier `/data/nmt/hydrograf-backup-2026-11-10/` (alembic `004`, `94d7523`) and the image `hydrograf-api:pre-2026-11-10` stay; `data/nmt.pre-recut` holds the rasters of 2026-11-10 04:37 cut to the old boundary (runbook §11). The older backups in `/data/nmt/` (2026-11-01, the state before the cut and the source of the runbook's §4.9; 2026-11-02; 2026-11-04-handoff, -pinset, -std10; 2026-11-05-lutz, -v050; the feedback backup of 2026-11-03) stay; their images are gone.

### Hydroni instance

- **Code and stack:** worktree `~/workspace/Hydrograf-hydroni` detached at `a46adb4` of `develop` since 2026-11-11 (image `hydroni-api` rebuilt from it at 18:09; its README's `Code:` line names the commit), compose project `hydroni` (`hydroni_db`, `hydroni_api`, `hydroni_nginx`) run by `~/data/hydrograf-hydroni/dc` (system Docker, base file, prod overlay and `compose.instance.yml`); `127.0.0.1:8081`, public `https://hydrograf-hydroni.debever.pl`. Configuration outside the repository in `~/data/hydrograf-hydroni/` (README with the update and reprocessing steps, `bootstrap.sh`, `config.yaml`, `hydroni.env`, `secrets/`).
- **Storage:** `data` and `frontend/data` on the NAS (`/mnt/magazyn/agent-tmp/Hydroni/hydrograf/`, CIFS: the API and nginx run as uid 2001 because the share forces 2001/0640, and SQLite or GeoPackage files are written locally, then copied); the tiles, the cache and `data/hydro` on the local disk in `~/data/hydrograf-hydroni/`; the database in the volume `hydroni_postgres_data`.
- **Data:** area h07 (2,940.7 km²), Archiwista project `h07`, closed set `2026-4` (728 pins; `2026-3` with the soil-group raster of [ADR-079](decisions/0079-soil-groups-from-the-least-permeable-layer.md); `2026-3` is `2026-2` plus the sheet N-33-118-B-a-4-2 that [ADR-076](decisions/0076-bootstrap-refuses-nmt-sheets-that-leave-the-area-uncovered.md) asked for). Settings: `--units` with the 223 h07 catchments (27 units), `dem.stream_burning: main`, `--waterbody-mode none` (the author: no lake is endorheic), no buildings, no inflow from outside the area (the author). Active run 4, bootstrapped on 2026-11-10 10:08–12:33 CET (`bootstrap-20261110-run4.log`; run 3 from `2026-3`: `bootstrap-20261110-run.log`): 710 sheets (20 delivered as 1 m grids and averaged to 5 m), 201,195 segments at 0.01 / 0.1 / 1 / 10 km², the soil groups of ADR-079 with 92.00 km² of wetlands made group D, 73 burned lines reversed by [ADR-077](decisions/0077-burned-lines-flow-the-way-of-their-watercourse.md).
- **Exports for the author** (parameters of the 223 catchments): v5 `/mnt/magazyn/agent-tmp/Hydroni/h07_parametry_zlewni.gpkg` (2026-11-10, set `2026-4`, with the runoff control columns), v4 `h07_parametry_zlewni_v4_2026-11-10.gpkg` (set `2026-3`) and v3 `h07_parametry_zlewni_v3_2026-11-08.gpkg` beside it, v1 and v2 in `~/data/hydrograf-hydroni/cache/`.

### Other places

- The Kartograf store shared with Archiwista, `~/data/archiwista-public/store`, is read only through the closed sets of `bootstrap --project --set` ([ADR-066](decisions/0066-kartograf-store-shared-with-archiwista.md), [ADR-067](decisions/0067-archiwista-sets-as-the-only-kartograf-input.md)); production keeps its private store.
- `/data/nmt/` also holds the Opolskie NMT of 2026-09 (`nmt_5m/`, 3,233 sheets in the layout before Kartograf 0.7.0, not reused: [ADR-061](decisions/0061-kartograf-data-output.md)), `pilot_opolskie/` and the voivodeship boundaries (`boundaries/`).
- The SFINCS model of the Kamiennik: `~/hydraulik-work/kamiennik-12h-p1/`; the clip script of 2026-11-01: `~/scratch/hydrograf-clip/clip_hydrograf.py`; the GPT front-end test report: `~/scratch/gpt-guides/hydrograf-test-report.md`.
- `docker-compose.staging.yml` and `scripts/staging-compose.sh` stay for staging stacks; the runbook of 2026-11-10 ran its staging with plain compose files instead (its §2).

## Next

1. **Hydroni's code and README:** Hydroni still runs `a46adb4`, before the main channel and Lc
   fixes of `feat/network-nodes` that production has; updating it is the author's call. Its
   README `~/data/hydrograf-hydroni/README` still asks for `./dc restart api` after a bootstrap
   (step 2): since `894810c` the API reloads its graph by itself.
2. **Leftover of the delineation fix** (`07112ce`, 2026-11-10):
   - A large precomputed delineation still takes tens of seconds: the Wełna at 1 km² (500 km²,
     Hydroni) took 51.4 s: the merge 16.9 s (the union 6.0 s and the boundary smoothing of [ADR-032](DECISIONS.md#adr-032-wygladzanie-granic-zlewni-chaikin-smoothing)
     9.9 s: a ±2 m buffer, three Chaikin iterations up to 128k vertices, `buffer(0)`; a faster
     smoothing changes the shape, Open questions 2), the land cover query 7.7 s (10.1 s before
     `07112ce`), the flow paths 12.9 s (raster reads from the NAS 6.1 s; `np.isin` 2.4 s, about 2 s
     less with a lookup table) and the Thiessen weighting 3.2 s (about 2.5 s less with a prepared
     geometry); a batched union is 1 s slower than `ST_UnaryUnion`.
3. **HSG from the least permeable layer of 0–100 cm** ([ADR-079](decisions/0079-soil-groups-from-the-least-permeable-layer.md), in `develop` since `b38b657`):
   Hydroni's run 4 (set h07/2026-4) and, since 2026-11-12, production have the groups of the
   rule. The Kaczawa confirms the estimate of ADR-079 (B 90.78 / C 8.86 / D 0.36 %, CN 67.8 at
   the outlet against 67.0, Kamiennik 61.2 unchanged); ADR-079's Consequences still give
   estimates, and the measured groups and CN of Hydroni's run 4 and of the Kaczawa are to be
   written there.
4. **Hydroni, for the author's review:** catchment 1883617 and the 11 catchments whose
   polygon/NMT area ratio is above 1.2 (183816, 1863141, 186352, 1863561, 1865212, 186536, 18654,
   1866532, 1883613, 1883684, 188524), with `scripts/diagnose_catchment_exits.py`. The 20 sheets
   that GUGiK delivers as 1 m grids stay averaged to 5 m in the mosaic (Kartograf PROGRESS 28;
   later flights may replace them). The report to GUGiK is the author's step: the draft
   `/mnt/magazyn/agent-tmp/Hydroni/sprawdzenie/zgloszenie_gugik_nmt5m.md` (Polish, not proofread;
   the list of the 81 sheets has to be generated again before it is sent).
5. **Defects of the scenario test of 2026-11-15/16 left after 0.5.1.** v0.5.1, the patch of
   defect fixes only that the author approved on 2026-11-17, was released on 2026-11-18 (tag
   `v0.5.1`); 0.6.0 is the adaptation to Hydrolog 0.9.0 alone (Next 19), so what is left waits
   for 0.7.0 or later. Known defects, by the IDs of the scenario test of 2026-11-15/16
   (`~/workspace/_e2e/2026-11-15/scenario/REPORT.md` §4, owners §6; none of C1–C7 of Nogat's run
   of candidate-5 is Hydrograf's) and of the external test report of 2026-11-02 (A2, B2, B3);
   *fixed* marks what 0.5.1 fixed ([CHANGELOG](CHANGELOG.md) `[0.5.1]`), *fixed for 0.7.0* what the branch
   `fix/0.7.0-small` fixed (CHANGELOG `[Unreleased]`), *0.5.1* what was in its scope and is
   still open, *0.7.0* what is planned for 0.7.0:
   - *Large basins (with a plan):* E7-08 (a second bootstrap into an instance replaces the
     first part and mixes its cover and soils; no `--append`, no inflow from the part above),
     E7-GAP-02 (= E7-08), G07-2 = G09-2 = G09-3 (a catchment cut at the area's or the state's
     edge looks complete: H7's notice `catchment_truncated`), E7-09 and HG-E2E-04 (the
     bootstrap peaks at its memory cap; no documented rule or limit). Nogat's plan
     `docs/plans/2026-11-16-large-basins.md`, approved by the author on 2026-11-24, takes them to
     0.9.0 (its step H1 moves them here).
   - *Delineation (0.7.0, outside the large-basins plan, its topic 4):* E7-GAP-04 (*fixed for
     0.7.0*: the outlet moved to the segment's end without a notice; `POST
     /api/delineate-watershed` now gives `snap_distance_m` and, above 500 m, the notice
     `outlet_far_from_point`, which the panel shows; after a cascade the outlet is the coarser
     segment's end where the merged watershed closes, no longer the clicked segment's).
   - *Czechia (a follow-up plan of its own after large basins, D11 of Nogat's plan):* GEO-01 (no
     Czech NMT in `utils/kartograf_set.py`).
   - *Bootstrap and a second instance:* E4-01 (a bind mount under `/data/nmt` leaves step 3
     unable to write; the dry run does not check it), E4-02 (*fixed*: the dry run now refuses a
     `--units` file without `pozostale_obszary_jcwp`), E4-03 (*fixed*: a one-off script
     without `--entrypoint` waited for the database), HG-E2E-01 (*fixed*: untracked
     `frontend/data` and `frontend/tiles` stopped a second nginx), HG-E2E-02 (*fixed*: the prod
     overlay's healthcheck asked `localhost`, nginx listens on IPv4 only), HG-E2E-03 (*fixed*: the
     warning `POSTGRES_PASSWORD is empty` beside DATABASE_URL), the `dem_mosaic.vrt` a
     bootstrap leaves (*fixed*: the DEM on the grid of the flow directions now outranks it, so
     the precise mode reads the cut `dem_mosaic.tif`), Next 17 (*0.5.1*).
   - *API:* E5b-01 (*fixed*: the catchment graph loaded inside the first request, 504; it now
     loads in a thread of its own and the requests answer 503 at once until it is loaded), E5b-02
     (*fixed for 0.7.0*: `GET /api/admin/resources` walked every tile inside the request, 504;
     each data directory is now walked in a thread of its own and a request waits for it at most
     5 s), E5b-03 (the precise mode near a stream returns 0.0003 km² without a notice), E5b-04
     (*fixed for 0.7.0*: `generate-hydrograph` with a point alone merged every 1 ha
     sub-catchment, about 3 min and 504; it now delineates as `POST /api/delineate-watershed`
     with its cascade, 8 s instead of 205 s for 164.7 km² of the Kaczawa), E5b-08 (*fixed* on
     Hydrograf's side: the hydrograph's Hydrolog computations hold numba's compiler lock, so a
     compile no longer catches their warnings; Hydrolog 0.8.1 the other: the first network beside
     a hydrograph gave 500), E5b-10 (the network preview does not warn of a window above 60 M
     cells).
   - *Lines, rainfall and warnings (B4, B5):* E3-03 and E3-04 (*fixed for 0.7.0*, [ADR-083](decisions/0083-provider-attribution-in-every-product.md) amended
     2026-11-25 by option B3, the coordinator's decision by delegation of the author: „Importuj
     CSV” opens `obserwator-series-csv`, `derived_from` takes `imgw` and `chmu`, the API checks
     the file's lines against Nogat DEV §20's and refuses an unknown one,
     `unknown_attribution_line`; Nogat's `ecosystem.yaml` still lacks the edge Obserwator →
     Hydrograf for the file, Nogat's to add), E5b-05
     (*fixed*: the full hydrograph path had no ISRIC line), E5b-06 (*fixed*: Hydrolog's warnings
     reached only the log; the hydrograph's response now carries them as `notices` in Polish and
     the panel shows them under „Hydrogram”), E5b-09 (*fixed*: `/api/terms` listed PMAXTP for an
     instance without it).
   - *GUI (B8):* G05-1 = B2 (*fixed*: above 250 km² a notice under the sections gives the limit of
     SCS-CN), A2 (*fixed*: with Snyder its Lc stands with Ct and Cp and the Tc method is greyed
     out), B3 (*fixed*: Esc now only hides the panel; the bin alone clears it), G06-1 and G06-2
     (reach lengths and slope of hand-placed points, to be explained), G06-3 (the clipboard of the
     test browser; environmental), G06-4 (B8: „Jedna zlewnia” at a network's P1 ends at the
     segment's end, not at P1), G07-1 = G09-1 (the map and the page title do not name the area),
     M2 and M3 of the external report (0.7.0, once confirmed).
   - *Owned elsewhere:* E2-03 (the counties of the plan's BDOT10k; Kartograf and Archiwista, B2).
6. **After the release:** H2 and S5 of [the store migration plan](plans/2026-11-02-store-migration.md):
   the Kaczawa as an Archiwista project (`projects/kaczawa` does not exist yet) and production
   bootstrapped from its closed set instead of the private cache; Docker's data root from `/` to
   `/data` ([BACKLOG](BACKLOG.md), needs root and the author).
7. **Translations to English** (DEV-2.1). Still Polish, most useful first: [DECISIONS](DECISIONS.md) (the bodies
   of [ADR-001](DECISIONS.md#adr-001-graf-w-bazie-zamiast-rastrow-runtime) to [ADR-057](DECISIONS.md#adr-057-pozyskiwanie-danych-wylacznie-przez-kartograf), kept as records; the index and [ADR-058](decisions/0058-adopt-nogat-standard-2-1.md) on are English; translating a
   heading changes its link in the index), [DATA_MODEL](DATA_MODEL.md) and [COMPUTATION_PIPELINE](COMPUTATION_PIPELINE.md) (the parts not
   rewritten since 2026-11-05), [`docs/integrations/HYDROLOG.md`](integrations/HYDROLOG.md) and `OBSERWATOR.md` (their pin
   sections are English), [INFO_TEXTS_SOURCES](INFO_TEXTS_SOURCES.md), [BENCHMARK_QUERIES](BENCHMARK_QUERIES.md), the released versions of the
   [CHANGELOG](CHANGELOG.md) (0.4.0 and older). Then the docstrings, comments and log messages of the Python code,
   and the user-facing texts into translation resources (DEV-2.3, DEV-15.2). The 40 plans of the
   ignored `notes/superpowers/plans/` move to `docs/plans/` after translation, without
   `Approved:` lines.
8. **Error registry, loose ends** ([ADR-059](decisions/0059-rest-errors-as-problem-json.md)): the texts of core exceptions that reach
   `details.cause` (`invalid_parameters`, `invalid_bbox`, `invalid_boundary_file`) are the
   library's; the gateway errors of nginx are not problem documents (CLAUDE.md, AGI-6.3). The
   admin routes document their own problems since 2026-11-15 ([CHANGELOG](CHANGELOG.md), Fixed).
9. **Small items carried over from earlier sessions** (no other home):
   - `scripts/staging-compose.sh` accepts only the branch `feature/store-migration` (the LAN
     binding of the staging nginx went on 2026-11-14, after S7).
   - „Identyfikuj” reads the water bodies from `frontend/data/bdot_lakes.geojson`
     (`core/point_info.py`), not from the database.
   - `area_km2` is rounded to 4 decimals in the precise mode (`api/endpoints/watershed.py`) and to
     2 on the graph path (`core/watershed_service.py`).
   - Snyder fails where `length_to_centroid_km` is 0 until the user gives Lc; the shape indices of
     very small catchments fall outside their ranges; `asymmetry_coefficient` is never computed
     ([TECHNICAL_DEBT](TECHNICAL_DEBT.md), TODO in `core/watershed_service.py`).
   - Report to Hydrolog: its conversion of the CN to AMC I/III rounds the CN to an integer
     (`runoff/scs_cn.py`).
   - Request to Hydrolog (DEV-17.5, label `request`; E5b-06): a public export of
     `HydrologWarning`, which lives only in its private `hydrolog._warnings`. Until then
     `core/hydrolog_notices.py` tells Hydrolog's warnings by their `code()` and `details` and the
     public registry `hydrolog.catalog.NOTICES`, and `install()` sets the filter `always` on
     `UserWarning`, the class Hydrolog documents for its warnings.
   - The image `hydrograf-api:latest` of 2026-11-14 has `ogr2ogr` (`gdal-bin`) and
     `tippecanoe` but no `pmtiles` CLI, so bootstrap step 8 makes the `.mbtiles` and `.pbf`
     tiles and no `.pmtiles` (optional in `scripts/generate_tiles.py`; checked 2026-11-15).
   - Feedback #11 (the hydraulic length): no reply to its reporter is recorded; in the precise
     mode the hydraulic length stays an approximation, measured from the outlet of the node that
     holds the clicked point (its diagnosis of 2026-08-02, not checked again).
   - Ideas without a backlog entry: the flow path downstream of the outlet, the terrain profile
     as CSV, own vector layers and WMTS or WFS services on the client ([BACKLOG](BACKLOG.md) has the WMS and the
     inputs of the pipeline), the direct catchment of a flow-through lake, Manning's n from
     BDOT10k and the land cover at 5 m for Hydraulik.
   - Kartograf keeps the mode of a temporary file on the files it moves from `/tmp` (RCN
     `_unpack_checked_layers`, WFS `_fetch_features`), so other uids cannot read them (Nogat plan
     D10; Kartograf's to fix).
   - `docs/Hydrograf-prezentacja.pdf` predates chapter 06 „Sieć zlewni” (printed 2026-11-05);
     its HTML twin has the chapter, the PDF was not printed again.
10. **Network methodology, open** ([ADR-080](decisions/0080-network-delineation-at-control-points.md)). Each with its proposal:
    1. *Closed by the author on 2026-11-11:* a large tributary without a point that joins a
       reach between its ends stays in the reach's przyrzecze (plan `2026-11-11-network-nodes`).
    2. A reach's length from the D8 flow distances is longer than the BDOT10k lines: the check
       lengths of the plan's Results are 4–7.1 % shorter (S2, S5), which lengthens the travel
       time as much. Proposed: the BDOT10k length where the lines run continuously along the reach.
    3. A reach's slope from the NMT at its two end cells is noisy on short or flat reaches.
       Proposed: a fit along the channel's profile.
    4. The tolerance of 50 m (`MOUTH_TOLERANCE_M`) by which a point is drawn to a node, now up
       and down (plan `2026-11-11-network-nodes`, N3), is a click's accuracy, not a measure: at
       10 ha a gully's mouth within 50 m makes the point a node with the gully as an element.
    5. An element above 250 km² is beyond the validity of SCS-CN and gets the notice
       `over_scs_cn_limit` only; the network is not refused.
11. **The cells beyond the old boundary.** Since 2026-11-12 production's boundary is the union of
    the run's kept units (792.009 km²), and the land cover, the soil groups, `bdot_streams` and
    the presented layers are cut to it, so the block of 1.604 km² at 50.901 N 15.959 E has land
    cover and soil groups and the 0.164 km² of the old boundary that drain elsewhere are outside.
    The basin of the DEM decides, so two remainders of aPGW catchments that the DEM run routes out
    of the Kaczawa stay outside: 4.3 km² of RW60000613839 „Kaczawa do Nysy Szalonej” (largest
    part 2.32 km² at 51.1546 N 15.8936 E) and 5.9 km² of RW6000031384919 (largest part 4.40 km²
    at 51.0336 N 16.2385 E; `scripts/jcwp.py` and `logs/jcwp.log` in
    `/data/nmt/hydrograf-backup-2026-11-12/kaczawa2/`). Whether they belong to the Kaczawa is
    the author's call.
12. **Nogat's GUI kit, step 5 of Nogat's stage 1 plan** (plan `2026-11-12-nogat-kit`, [ADR-082](decisions/0082-nogat-kit-menu-and-handoff.md)):
    **done** 2026-11-12, merged into `develop` (`48bf24a`) and deployed (Production, GUI kit).
    Another deployment sets `HYDROGRAF_GUI` in its `.env` and recreates the API; without it no
    menu is drawn. With the kit a copy on a plain-HTTP address no longer tries
    `document.execCommand('copy')`: the text is selected for Ctrl+C (Nogat D6); a one-click copy
    there would be a change of the kit in Nogat.
13. **The deployments of 2026-11-13 to 2026-11-15.** Production ran `1577dbc` from 2026-11-15
    and `a86e8ce` (v0.5.1) on 2026-11-21 (Producers): the providers' lines and their strip, the
    linked terms, the public service, the corrected regulamin with G and SG, the logs of
    ECO-066, the admin panel and no footer. Left:
    - Cloudflare Access on `/admin`, `/admin/*` and `/api/admin/*` ([ADR-086](decisions/0086-admin-panel-on-the-nogat-kit.md); `/admin.html` is
      gone): the author's step, not visible from here; with [ADR-091](decisions/0091-api-v1-command-catalog-envelopes-and-jobs.md) deployed the third path
      is `/api/v1/admin/*` (Next 23);
    - the old journal entries of `hydro_api` and `hydro_nginx` stay until root removes them
      (Nogat plan `2026-11-13-unified-logging`);
    - `develop`'s merges after `1577dbc` (`docs/session-2026-11-15`,
      `chore/release-prep-candidate-5`) reach production with its next checkout, the
      author's step;
    - Hydroni (`a46adb4`): a build of `hydroni-api` from `develop`, its admin key, its own
      `NOGAT_STATE_DIR` and `write_instance_info` with its inputs (G reads „b.d.” without it);
      NOGAT_CONFIG and a `hydrograf` entry of its HYDROGRAF_GUI are its own decision (without
      them it has no regulamin); its prod overlay runs one API process;
    - the GeoTIFFs of the SFINCS result (`max_depth.tif`, `wse_max.tif`) carry no lines
      (Hydraulik's publication); `analyze_watershed` outputs written before 2026-11-13 keep N and
      „Regulamin: …” until rerun; `docs/Hydrograf-prezentacja.pdf` is not printed again.
14. **The reports of the old form.** Production's `hydro_db.feedback` holds 30 reports (ids
    11–40, 2026-08-02 to 2026-11-05): 3 with a contact (ids 11, 12, 13), all 30 with a User-Agent
    and a page URL, 7 with diagnostics; a backup of 26 of them (ids 11–36) is in
    `/data/nmt/hydrograf-feedback-backup-2026-11-03T2319/`; Hydroni has none. Migration 007 keeps
    their old columns (the admin list shows them as `legacy`) until the operator has handled
    them; a later migration drops `contact`, `page_url`, `user_agent` and `diagnostics`.
15. **Unscheduled:** the rest is in [BACKLOG.md](BACKLOG.md): the hardening of the public attack
    surface (three unauthenticated DoS paths first), the „brak danych” of the hyetograph that a
    tester reported, `--thresholds` of the bootstrap, building raising ([ADR-033](DECISIONS.md#adr-033-podniesienie-budynkow-w-nmt-building-raising)), the read
    endpoints proposed for v0.5.x, clipping the presented data to the boundary, the GPT items
    B6–B15, the sheet selection of `--boundary-file`, SQLAlchemy 2.1, named volumes, the
    Opolskie data (D6) and the ADR on NMT sheet versions.
16. **The SFINCS layer's (i) by Nogat DEV-15.14** (the author's request of 2026-11-14): the (i) of
    a result is the manifest's `description` and `source`, outside Git, so production's
    `frontend/data/results/index.json` gets, for `sfincs-kamiennik-24h-p1`, `description` „Największa
    głębokość wody w każdym miejscu w symulacji przepływu wody po terenie zlewni Kamiennika do
    ujścia do Kaczawy (37,22 km²) przy opadzie 24 h o prawdopodobieństwie przewyższenia 1 %
    (134,5 mm). Wynik jednego scenariusza, bez kalibracji, a nie oficjalna mapa zagrożenia
    powodziowego; poziom wody w zbiorniku Świerzawa jest zawyżony, bo zapora nie ma w modelu
    przelewu ani upustu dennego.” (394 characters, now 2,496) and `source` „Leijnse i in. 2021
    (SFINCS); dane: IMGW-PIB (PMAXTP), GUGiK (NMT, BDOT10k), ISRIC SoilGrids (CC BY 4.0)”. The
    assumptions of the run moved to the guide's `#sfincs`. Its `attribution` has PS, PP and M but
    not G and SG of the NMT, BDOT10k and SoilGrids the run used (Open questions 11).
17. **Admin panel re-processing from a store** (the author's decision 2026-11-15): the panel's `/bootstrap/start` refuses to run when `HYDROGRAF_KARTOGRAF_ROOT` is set, preventing re-processing from an Archiwista store. Not fixed in 0.5.1 or 0.6.0. Not urgent.
18. **Local paths in the documents** (DOC-1.4): this file (Production, Hydroni instance, Other
    places, Next 1, 4, 5, 11, 14), `docs/runbooks/`, `docs/plans/`, [BACKLOG](BACKLOG.md), [TECHNICAL_DEBT](TECHNICAL_DEBT.md),
    [`docs/integrations/KARTOGRAF.md`](integrations/KARTOGRAF.md), the [CHANGELOG](CHANGELOG.md) and [ADR-066](decisions/0066-kartograf-store-shared-with-archiwista.md), [ADR-067](decisions/0067-archiwista-sets-as-the-only-kartograf-input.md), [ADR-070](decisions/0070-flow-path-heads-measured-in-preprocessing.md) and [ADR-071](decisions/0071-pgw-units-and-boundary-event-routing.md)
    name directories of the author's machines (`~/workspace/…`, `~/data/…`, `/mnt/magazyn/…`,
    `/data/nmt/…`). The accepted ADRs keep them (DOC-8.1); the other documents are to name
    such places by role, with the machine's paths kept outside Git.
19. **Deploy 0.6.0** (done, in 0.6.0; CHANGELOG 0.6.0). The author decided on 2026-11-21 that
    0.6.0 holds only the adaptation to Hydrolog 0.9.0 (step 2 of Nogat's plan
    `2026-11-19-hydrolog-0.9.0-consumers`, merged from `feat/hydrolog-0.9.0` as `d23cb02`) with
    the pins of the round, Nogat's kit 1.1.0, the sources strip folded on a phone (Nogat
    ECO-080) and the file names of DEV-19.21 (step 4 of Nogat's plans
    `2026-11-21-phone-sources-strip` and `2026-11-21-download-file-names`, merged from
    `feat/phone-sources-strip` as `3a4ecf9`); what was planned for 0.6.0 before is 0.7.0
    (Next 5). Left for the author: [ADR-088](decisions/0088-lutz-jg-at-request-time-and-the-euler-ii-curve-scaled-by-the-areal-reduction-factor.md) (Open questions 16) and the deployment. Lutz needs
    the saved `dem_mosaic_02_filled` of the instance's run; production and Hydroni have it on
    the grid of their labels (checked read only on 2026-11-21), so both compute Lutz once 0.6.0
    is deployed; Hydroni's parameter exports for the author lack Jg until they are made again.
    The folded strip was checked in Chromium at 390 × 844 px on the static pages (Hydrograf has
    no browser tests; `tests/contract/test_frontend_kit.py` checks the kit's hashes).
20. **After the browser tests (step 1 of Nogat's plan `2026-11-24-hydrograf-maplibre`):**
    a change of the map adds its case to `backend/tests/e2e/`. The author's: the CI job `e2e`
    among the required checks of the rulesets. The four defects of the Leaflet map the tests
    found are fixed: two on `fix/map-defects` (a click on a network point placed a new
    point; the land cover, streams and sewer forgot their slider's opacity after a zoom),
    the admin dialog's CSP by `feat/shared-basemaps` and the move to MapLibre, and the
    flood hazard map's requests past 1:50 000 by the move to MapLibre (Next 24), whose
    browser test is a plain test now.
21. **Shared base maps (step 4 of Nogat's plan `2026-11-24-shared-base-maps`, [ADR-089](decisions/0089-shared-base-maps-from-the-nogat-kit.md)):**
    branch `feat/shared-basemaps`, released in v0.7.0. On its deployment, a public deployment
    sets a new `terms_effective` in `[nogat.operator]` of its nogat.toml for the regulamin 1.1
    (production: `~/.config/nogat/nogat.toml`, 2026-11-14 when read on 2026-11-25), and one
    with a copy or an own base map adds its origin to its nginx file
    ([`docs/USAGE.md`](USAGE.md), „Base maps”). The slides' copy of the „Warstwy” picture is the guide's
    file; `docs/Hydrograf-prezentacja.pdf` is not printed again.
22. **Charts on the kit (step 5 of Nogat's plan `2026-11-24-unified-charts`, [ADR-090](decisions/0090-charts-on-the-nogat-kit.md)):** branch
    `feat/kit-charts`, released in v0.7.0. The guide's pictures of the charts
    (`Hydrograf-v2-rzezba.png`, `-pmaxtp.png`, `-hydrogram.png`, `-profil.png`,
    `-zaawansowany.png`) still show Chart.js: to be retaken from the live service, which runs
    the kit's charts since v0.7.2 (deployed 2026-11-28, Nogat's PROGRESS; the e2e site's
    synthetic catchment is not the guide's Kamiennik), with the slides' copies.
23. **API v1 (step HG1 of Nogat's plan `2026-11-24-latarnik`, [ADR-091](decisions/0091-api-v1-command-catalog-envelopes-and-jobs.md)):** branch
    `feat/api-v1`, released in v0.7.0 (breaking: every `/api/*` route but the tiles moved). On
    deployment: Cloudflare Access protects `/api/v1/admin/*` instead of `/api/admin/*` (in
    production since 2026-11-28, the author's rule `api*/admin/*`, Nogat's PROGRESS); a
    deployment with its own nginx file (Hydroni's, if it has one) takes the locations and
    `X-Forwarded-For` of `docker/nginx.conf` ([`docs/USAGE.md`](USAGE.md), „Behind a proxy”), else every
    client shares one limit; `NOGAT_STATE_DIR`'s `hydrograf` directory also holds `jobs.json`.
    Nogat's N2 changes Hydrograf's routes in `ecosystem.yaml`. Not done: the plan's acceptance
    of the 137 km² hydrograph (51.01917 N, 15.88497 E) as a job on real data, since the
    production database `hydro_db` publishes no port and was not to be touched; the catalog's
    example excerpts (area 137.03 km², CN 61.2, time to peak 245 min) are illustrative until
    that run replaces them with its values.
24. **The map on MapLibre, Hydrograf 0.8.0 (step 2 of Nogat's plan
    `2026-11-24-hydrograf-maplibre`, [ADR-092](decisions/0092-the-map-on-maplibre-gl-js.md)):** the author's decision of 2026-11-30 puts
    0.8.0 in Nogat's next release (`v0.7.0`, release set candidate-19, every member's next
    minor). `feat/maplibre` (`385a36c`) is merged `--no-ff` into `integration/0.8.0`
    (`042fcd6`) over the releases 0.7.0 to 0.7.3 of `develop`, every fix of those patches
    kept, then Nogat's kit 1.4.1 and the error registry of the standard 1.5 (`efc21eb`); the
    base maps are drawn by the kit's `maplibreBasemap` alone, no Leaflet adapter is left in
    Hydrograf, and Nogat's `drift` reports every copy current. The browser suite on the
    branch: 87 passed (2026-11-30, Chromium, its own PostGIS). Merged `--no-ff` into
    `develop` (`505b9fe`) on 2026-12-01 by the author's approval of the round and released
    as v0.8.0 (branch `chore/release-0.8.0`, with the tags Obserwator `v3.5.0`, Hydrolog
    `v0.11.0` and Kartograf `v0.10.0`); not deployed. On deployment ([CHANGELOG](CHANGELOG.md) `[0.8.0]`,
    „Deployment”): run `scripts/generate_tiles.py` again (the pre-generated streams from level
    7, 1000 m² from 13; without it the streams appear one scale step later); browsers need
    WebGL 2; nginx serves `.mjs` as JavaScript (a deployment that mounts `docker/nginx.conf`
    recreates its nginx, one with its own nginx file takes the `types` line of `.mjs`, `.mjs`
    in the static code's location and both CSP values); the API image is built again for the
    new pins; the guide's pictures are retaken (below). The plan's Results: defect 2 (the flood
    hazard map asked its WMS while zooming out past 1:50 000) is fixed and its browser test a
    plain one; the tile timing ran on 2026-11-25 against the deployment's `hydro_db` (read
    only; ADR-092, Consequences): every ratio within the budget of four times, so the land
    cover stays a dynamic layer. Not done:
    - the guide's and the slides' pictures of the map were taken on Leaflet (in
      `Hydrograf-v2-zlewnia.png` its zoom buttons and the credit „Leaflet” show): to be
      retaken from the live service once it runs 0.8.0, as Next 22's charts. A local
      server with the browser tests' data gives no meaningful picture: their catchment is
      the synthetic DEM of `tests/fixtures/pipeline_run.py`, where the pictures show the
      Kamiennik on the real base maps;
    - the sewer's tile timing: no deployment has sewer data (Storm sewer, [BACKLOG](BACKLOG.md));
    - Nogat's step 3 (the kit's `leafletBasemap` removed, the ECO decision and the DEV §15
      rule) waited for this step's release, v0.8.0; it is Nogat's.
25. **DEV-18.7 for Hydrograf's own directories (the rest of step S3 of Nogat's plan
    `2026-12-12-one-place-for-paths`).** Done ([ADR-095](decisions/0095-a-project-store-without-root-is-this-hosts-store.md)): a project's Kartograf store without
    `root` is this host's store from `nogat.toml`. Open, with the move of the data (the plan's
    S5) and the author's choice of the bridge:
    - Compose cannot read `nogat.toml`, so a deployment that names no directory outside it
      needs a bridge that resolves `data_dir`, `cache_dir` and `state_dir` (`[hydrograf]` before
      `[nogat]`, else the platform's defaults) and hands them to `docker compose`: a script of
      Hydrograf, or Nogat's `nogat service render hydrograf` of the install contract (its rule
      6). Today `.env` names `NOGAT_CONFIG` and `NOGAT_STATE_DIR`, and the `HYDROGRAF_*_PATH`
      directories default to the checkout.
    - With it, in `docker-compose.yml`: `data_dir` read-only at its host path in the API (the
      store `kartograf/` and the projects `projects/` of a bootstrap from a set; the `/kartograf`
      mount and `HYDROGRAF_KARTOGRAF_ROOT` of `docker-compose.staging.yml` go); PostGIS in
      `<state_dir>/hydrograf/postgres` instead of the volume `postgres_data`; `/cache` from
      `<cache_dir>/hydrograf`; `/data` (the rasters of `DEM_DIR`, `data/hydro`), `/frontend/data`
      and `/frontend/tiles`, which a bootstrap rebuilds, from `<state_dir>/hydrograf/`.
      `docker compose config` then shows the store under `data_dir` and the database under
      `state_dir`, the plan's check of S3.
    - What a bootstrap does not rebuild stays under `data_dir`: the daily statistics
      `<data_dir>/hydrograf/stats.jsonl` (DEV-15.11) need `<data_dir>/hydrograf` writable by UID
      999 below the read-only `data_dir`; the analysis results of `frontend/data/results`
      (SFINCS) and the boundaries of `data/boundary/` are data, not caches.
    - The migration of production and Hydroni: the database dumped and restored into its new
      directory, the rasters and tiles moved or rebuilt, `.env` without paths.

## Open questions

1. D5: the HSG fallback „B” where SoilGrids has no data, and step 5 as non-critical (a failed
   step 5 still ends the bootstrap with exit 0); [BACKLOG](BACKLOG.md).
2. A faster boundary smoothing ([ADR-032](DECISIONS.md#adr-032-wygladzanie-granic-zlewni-chaikin-smoothing)) for large watersheds changes the shape of the boundary:
   worth it for the 9.9 s of a 500 km² watershed?
3. The text of `docs/CLA.md` and how the CLA is signed (`CONTRIBUTING.md` and the pull request
   template name the file; DEV-16.2).
4. D12 of step H1: a set's pins of producers other than Kartograf (Obserwator) are skipped
   (`utils/kartograf_set.py`): keep that once sets have several producers?
5. Show the record of the set (`bootstrap_set.json`) in the admin panel?
6. The row names „Wskaźnik rzeźby” (ΔH/√A is rather the catchment slope or Melton's index) and
   „Liczba chropowatości” (no Polish source for the name; [INFO_TEXTS_SOURCES](INFO_TEXTS_SOURCES.md)).
7. `null` instead of 0.0 in `elevations_m` of `POST /api/v1/terrain/profile` inside DEM gaps (a
   breaking change; B5 in [BACKLOG](BACKLOG.md)).
8. Building raising ([ADR-033](DECISIONS.md#adr-033-podniesienie-budynkow-w-nmt-building-raising)) in the pipeline ([BACKLOG](BACKLOG.md): to be decided by the author).
9. Delete `/data/nmt/pilot_opolskie/` (45 MB, the pilot of 2026-09 with sheets outside Opolskie)?
10. The ADR on NMT sheet versions ([BACKLOG](BACKLOG.md)), partly answered by the versions of the Kartograf
    store ([ADR-061](decisions/0061-kartograf-data-output.md)).
11. Who writes the providers' lines of a result in `frontend/data/results/index.json`: the
    publication script of a Hydraulik run, which makes its rasters, or the person who publishes
    it ([ADR-083](decisions/0083-provider-attribution-in-every-product.md))? Production's SFINCS entry got them by hand.
12. The reports of the old form (Next 14): are they, the backup of 2026-11-03 included, deleted
    now that the regulamin is in effect (`terms_effective` 2026-11-14), as Nogat's plan
    `2026-11-13-gui-terms` proposes (§ 8 of the regulamin deletes a report once it is handled)?
    The operator decides; until then they stay.
13. Nogat's `handoff-1.schema.json` does not name `result.computed_with.formula_versions`,
    which Hydrograf's hand-offs carry since 0.6.0 (Next 19; the object accepts additional
    properties, so the copy validates). Should Nogat's schema describe it?
14. `negative_quantiles` (Hydrolog 0.9.0's notice of low-flow quantiles below zero) has no
    Polish text in `core/hydrolog_notices.py`: Hydrograf computes no low flows, so no request
    can get it. Confirm that it needs none.
15. A hydrograph on the fast path (the GUI sends the delineation's morphometry) lists the
    `formula_versions` of the formulas it ran, not `tr55_cn` and `equal_area_slope` of the
    delineation, which the request cannot prove (the morphometry may be the person's own).
    Should `morphometry_origin` carry them, so the hand-off names every formula of its CN and
    Jg?
16. [ADR-088](decisions/0088-lutz-jg-at-request-time-and-the-euler-ii-curve-scaled-by-the-areal-reduction-factor.md) (proposed): Jg measured at request time on the traced flow path, and the Euler II
    curve scaled as a whole by the own areal reduction factor (Hydrolog ADR-0042: whoever
    chooses another total scales the curve). Accept?
