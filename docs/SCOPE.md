# SCOPE.md - Project Scope
## Hydrological Analysis System

**Version:** 1.40
**Date:** 2026-12-24
**Status:** Approved

---

## 1. Introduction

### 1.1 Purpose of the Document
This document defines precisely:
- ✅ What **IS** in the scope of the project (In Scope)
- ❌ What is **NOT** in the scope of the project (Out of Scope)
- ⏳ What **MAY BE** in the future (Future Scope)
- 🔒 Constraints and assumptions

### 1.2 Business Context
**Problem:** There is no internal tool for fast hydrological analyses of small watersheds.

**Solution:** A web system that uses open data (GUGiK, ISRIC; the flood hazard map of Wody Polskie as an overlay) to delineate watersheds and to compute their parameters, and computes hydrographs from the design rainfall depth the user enters (ADR-099).

**Users:** Spatial planning specialists in municipalities (without advanced GIS knowledge).

---

## 2. FUNCTIONAL SCOPE

### 2.1 ✅ IN SCOPE - MVP Features

#### 2.1.1 PHASE 1: Watershed Delineation

**✅ In scope:**
- An interactive web map with the base layers of Nogat's kit ([ADR-089](decisions/0089-shared-base-maps-from-the-nogat-kit.md)): OpenFreeMap grey (vector), OSM GUGiK grey (Poland only), GUGiK orthophoto (Poland only), no base layer; the browser keeps the choice
- Point selection by clicking on the map in the mode „Wybierz zlewnię” (its option „Jedna zlewnia”; „Sieć zlewni” in 2.1.7)
- Automatic detection of the nearest stream (snap-to-stream ST_Distance + fallback ST_Contains)
- Delineation of the watershed boundary with BFS on the in-memory graph (CatchmentGraph)
- Smoothing of the watershed boundaries: `ST_SimplifyPreserveTopology` + `ST_ChaikinSmoothing` ([ADR-032](DECISIONS.md#adr-032-wygladzanie-granic-zlewni-chaikin-smoothing))
- Raising buildings in the DEM (+5 m under the BUBD footprints of BDOT10k, [ADR-033](DECISIONS.md#adr-033-podniesienie-budynkow-w-nmt-building-raising))
- Showing the boundary on the map (GeoJSON polygon)
- Export of the boundary as GeoJSON
- Export of the boundary as Shapefile
- Execution time: < 10 seconds
- Selection of a stream segment with upstream traversal (GET `/api/v1/watershed/delineate` with the query parameter `threshold_m2`, [ADR-050](DECISIONS.md#adr-050-unified-delineate-watershed-endpoint))

**Technical requirements:**
- Input data: the DEM (NMT) from GUGiK (5 m resolution, downloaded through Kartograf)
- Preprocessing: pyflwdir (D8 flow direction) → vectorization → PostGIS + in-memory CatchmentGraph
- Algorithm: D8 flow direction + BFS upstream traversal on the CatchmentGraph
- Output: GeoJSON FeatureCollection

**Error messages:**
- "No stream found at this location"
- "Point outside the data area"

---

#### 2.1.2 PHASE 2: Physiographic Parameters of the Watershed

**✅ In scope:**

**Geometric parameters:**
- Watershed area [km²]
- Watershed perimeter [km]
- Watershed length [km]
- Watershed width [km]
- Length of the main stream [km]
- Hydraulic length of the watershed (hydraulic_length_km) [km]
- Actual length of the main channel (real_channel_length_km) [km]
- Flow paths: the longest one, from the hydraulically most distant point (usually on the divide), from the centroid [km]; the slope and the equal-area slope of the longest one (Lutz's Jg) [m/m]
- Weighted imperviousness (weighted_imperviousness) [-]

**Geometric characteristics:**
- Form factor C<sub>f</sub>
- Compactness coefficient C<sub>z</sub>
- Circularity ratio C<sub>k</sub>
- Elongation ratio C<sub>w</sub>
- Lemniscate ratio C<sub>l</sub>

**Morphometric parameters:**
- Maximum elevation of the watershed [m a.s.l.]
- Mean elevation of the watershed [m]
- Minimum elevation of the watershed [m a.s.l.]
- Relief, the elevation difference [m]
- Watershed slope [%]
- Slope of the watershed divide [%]
- Slope of the main stream [%]
- Watershed form factor (Strahler)
- Drainage density
- Lake ratio
- Afforestation ratio
- Forest development ratio
- Swampiness ratio
- Swamp development ratio

**River network (for data from MPHP):**
- Horton classification of the river network
- Strahler classification of the river network
- Law of stream numbers
- Law of stream lengths
- Law of watershed areas
- Number of source nodes
- Total number of streams of the different orders
- Bifurcation ratio
- Total length of streams of the different orders
- Mean stream length ratio
- Mean watershed area ratio
- Stream frequency
- River network structure ratio
- Stream development coefficient
- River sinuosity coefficient
- River course development coefficient

**Land cover analysis:**
- Integration with the BDOT10k data from GUGiK (import into PostGIS, 8 categories)
- Distribution of the 8 BDOT10k land cover categories [%] (CORINE Land Cover is not used)
- Computation of the weighted Curve Number (CN) with the HSG (Hydrologic Soil Group) taken into account
- CN mapping for each category (following USDA NRCS)
- MVT thematic layer: `/api/tiles/landcover/{z}/{x}/{y}.pbf` coloured by category

**Terrain profile:**
- Longitudinal profiles of a stream (POST /api/v1/terrain/profile)

**Terrain depressions:**
- Endpoint GET `/api/v1/depressions/list` with filters (area, depth)
- Showing the depressions as an overlay on the map

**Vector tiles (MVT):**
- Streams: GET `/api/tiles/streams/{z}/{x}/{y}.pbf` (filter by the FA threshold, style by Strahler order)
- Sub-catchments: GET `/api/tiles/catchments/{z}/{x}/{y}.pbf`
- Land cover: GET `/api/tiles/landcover/{z}/{x}/{y}.pbf`
- Available thresholds: GET `/api/v1/layers/thresholds`

**DEM raster tiles:**
- XYZ pyramid (zoom 8-16) with a multi-directional hillshade (4 lighting directions)

**Presentation of the results:**
- The right panel „Zlewnia” (Archiwista shell, Nogat visual identity, [ADR-065](decisions/0065-nogat-visual-identity-and-archiwista-shell.md)) with the key values and `<details>` sections, adjustable width
- A table of the parameters in the side panel
- Tooltips that explain the technical terms
- Values can be copied
- Export of the parameters as JSON/CSV

---

#### 2.1.3 PHASE 3: Generating Runoff Hydrographs

**✅ In scope:**

**Design rainfall:**
- Source: the design rainfall depth P [mm] the user enters for a duration (a design standard, a station statistic, …; ADR-099), or the user's own rainfall series (typed, pasted or imported from CSV, among them a daily series of IMGW-PIB or ČHMÚ exported by Obserwator); Hydrograf holds no precipitation data
- Durations offered: 5min, 10min, 15min, 30min, 45min, 1h, 1.5h, 2h, 3h, 6h, 12h, 18h, 24h, 36h, 48h, 72h (the API takes any whole number of steps up to 72 h)
- A depth above the envelope of the world's greatest observed point rainfalls for the duration, 422 · D^0.475 mm (Jennings 1950), is refused as a slip of units
- An optional areal reduction factor of the user's own (0 < ARF ≤ 1) multiplies the depth
- The form names IMGW-PIB's PMAXTP atlas, and Obserwator's view „PMAXTP” for non-commercial use (a link when the deployment runs Obserwator), as places to look a depth up; Hydrograf calls neither

**Time of concentration (tc):**
- Kirpich formula
- NRCS formula (SCS lag)
- Giandotti formula
- FAA formula (Federal Aviation Administration)
- Kerby formula
- Kerby-Kirpich formula (composite)

**Rainfall-runoff model:**
- Hyetograph: Beta distribution (α=2, β=5)
- Time step: 5 minutes by default; the duration of a design storm must be a whole number of steps
- SCS Curve Number method:
  - Maximum retention: S = 25400/CN - 254
  - Initial abstraction: Ia = 0.2 × S
  - Effective precipitation: Pe = (P - Ia)² / (P + 0.8S) when P > Ia

**Unit hydrograph:**
- SCS Dimensionless Unit Hydrograph method:
  - Time to peak: tp = 0.6 × tc
  - Peak flow: qp = 0.208 × A / tp
  - Base time: tb = 2.67 × tp
- Nash IUH method (Instantaneous Unit Hydrograph):
  - Parameter estimation: from_lutz (L the longest flow path, Jg its equal-area slope), from_urban_regression
- Snyder UH method:
  - Parameters: ct (lag coefficient), cp (peak coefficient); L the longest flow path
- Hyetograph types: Beta, Block (Euler II, which needs a depth–duration curve, only as an own series; ADR-099)

**Rainfall → runoff transformation:**
- Discrete convolution: Q(t) = Pe(t) ⊗ UH(t)
- Numerical implementation of the convolution

**Results:**
- Hydrograph chart (Nogat's kit, `nogat-chart.js`: zoom, readout, PNG; [ADR-090](decisions/0090-charts-on-the-nogat-kit.md))
- Key parameters:
  - Qmax [m³/s] - peak flow
  - Time to peak [min]
  - Total runoff volume [m³]
  - Runoff coefficient [-]
- Export of the time series (CSV):
  - Columns: time [min], flow [m³/s]
- Export of the chart (PNG - optional)

**Model assumptions:**
- Precipitation is uniform over the whole watershed
- Moisture conditions: AMC-II (average)
- No channel routing (instant aggregation)
- The SCS-CN model for ungauged watersheds up to 250 km² (a limit of the method)

---

#### 2.1.4 Admin Panel (ADR-034)

**✅ In scope:**
- The admin page `/admin/` on Nogat's kit (`/admin` answers 308; [ADR-086](decisions/0086-admin-panel-on-the-nogat-kit.md)) with the key of the admin key file in the header X-Admin-Key; no key, no access
- „Zgłoszenia”, „Statystyki” (`stats.jsonl`; the days shown saved as `hydrograf_stats_<first>_<last>.csv`, Nogat DEV-19.21) and „Stan” (status with the checks database, catchment graph, data directory) of the kit
- „Zasoby”: CPU/RAM (psutil), DB pool and size, rows of the tables, CatchmentGraph, disk usage of the data
- „Przetwarzanie NMT”: running the bootstrap pipeline from the panel + real-time logs (SSE), the area drawn on a map or a boundary file
- „Czyszczenie”: tiles, overlays, dem_mosaic, TRUNCATE of tables; „Granice i kanalizacja”: the boundary and sewer uploads
- The admin API: under `/api/v1/admin/` the core routes of every panel (feedback, stats, status), under `/api/admin/` Hydrograf's own

---

#### 2.1.5 Pipeline Configuration (YAML)

**✅ In scope:**
- A `config.yaml` file that configures the pipeline (stream burning, enclosed nodata, soil groups, cache directory, storm sewer)
- The `--config` flag of `bootstrap.py`
- The `--waterbody-mode` flag (3 modes: auto, none, custom) that controls the handling of water bodies ([ADR-031](DECISIONS.md#adr-031-flaga---waterbody-mode-do-sterowania-obsługa-zbiornikow-wodnych))
- A selector of the DEM resolution in the admin panel (5 m / 1 m)
- The bootstrap route of the admin API (`POST /api/admin/bootstrap/start`) also takes `waterbody_mode`; the form of „Przetwarzanie NMT” does not offer it

---

#### 2.1.6 Storm-Sewer Integration (ADR-051)

**✅ In scope:**
- Import of the storm-sewer network from a file (SHP/GPKG/GeoJSON); the source types WFS, database and URL are refused
- Burning the inlets into the DEM (inlet burning) + reconstruction of the flow accumulation
- FA routing through the sewer network (SewerGraph + scipy sparse)
- Database tables: `sewer_nodes` (18 columns), `sewer_network` (16 columns), the flag `is_sewer_augmented`
- MVT vector tiles of the sewer network: `/api/tiles/sewer/{z}/{x}/{y}.pbf`
- A sewer overlay on the front-end map
- Admin: management of the sewer data (upload/status/delete) — 3 `/api/admin/sewer/*` endpoints
- A `sewer` section in the pipeline YAML configuration

---

#### 2.1.7 Network Delineation at Control Points (ADR-080)

**✅ In scope:**
- The command `network delineate`, run as a job (`POST /api/v1/jobs`): a closing section and 0–30 control points above it (tributaries at their mouths, gauges; the closing section alone is a network), snapped to the streams of the map's threshold within 100 m; „Sieć zlewni” is an option of the mode „Wybierz zlewnię”
- `POST /api/v1/network/preview` ([ADR-081](decisions/0081-network-preview-on-the-catchment-graph.md)): the same network composed on the catchment graph after every change of the points, in a fraction of a second: the snapped points, the ids of the elements, their areas and outlines, the reach lengths and the errors of the composition, before „Oblicz charakterystyki” runs the delineation
- The network of HEC-HMS elements: every point a node (J at a confluence, P elsewhere), subcatchments of two kinds for the person (dopływ, the headwater among them, and the przyrzecze of each reach), reaches and junctions, made of the 1 ha sub-catchments, split where a point lies inside one; the areas of the elements sum to the closing section's catchment, checked to the cell
- Each subcatchment with the parameters of a delineated watershed (area, CN, land cover, soil groups, morphometry); each reach with its length (the difference of the flow distances of its ends), its slope (the NMT at its ends) and a BDOT10k check length
- The hand-off of the whole network to Hydrolog's „Sieć i trasowanie”: one `nogat-handoff/1` with one `hydrolog-network/1` and the origin of every node (`node_provenance`)
- Limits: a window of at most 60 million raster cells over the closing section's catchment; one network at a time (a second request waits at most 15 s, then 503)

**❌ Not in scope (Hydrolog's):**
- Routing the reaches, their cross-sections (Manning's n, width), the rainfall of the network and a hydrograph of the network or of one of its elements: the person sets them in Hydrolog

---

### 2.2 ❌ OUT OF SCOPE - Outside the MVP

#### 2.2.1 Advanced Functions

**NOT in the MVP:**
- ❌ Flow routing in the river network (hydraulic modelling — note: the storm-sewer integration is in scope, [ADR-051](DECISIONS.md#adr-051-integracja-kanalizacji-deszczowej-2026-03-27); the network delineation of 2.1.7 hands its reaches to Hydrolog, which routes them)
- ❌ Modelling the retention of reservoirs/ponds
- ❌ Flood simulation (inundation maps)
- ❌ Sediment transport modelling
- ❌ Water quality modelling
- ❌ Erosion and sedimentation analysis
- ❌ Long-term simulations (time series)
- ❌ Snowmelt modelling
- ❌ Detailed infiltration (Green-Ampt)
- ❌ Groundwater modelling

#### 2.2.2 Multi-Scenario Analysis

**NOT in the MVP:**
- ❌ Comparing several rainfall scenarios at once
- ❌ Sensitivity analysis of the parameters (Monte Carlo)
- ❌ Confidence intervals of the results
- ❌ "What-if" scenarios (a change of land use)
- ❌ Optimization of the model parameters (calibration)
- ❌ Validation against field measurements

#### 2.2.3 3D and Advanced Visualizations

**NOT in the MVP:**
- ❌ 3D terrain visualization
- ❌ Animation of the water flow
- ❌ Heat maps of the rainfall intensity
- ❌ Flood depth maps
- ❌ Cross sections

> **Note:** Longitudinal profiles of a stream (`POST /api/terrain-profile`) were originally in this section. They were implemented and moved into the MVP scope (section 2.1.2).

#### 2.2.4 Integrations and Real-Time Data

**NOT in the MVP:**
- ❌ Integration with real-time IMGW data (precipitation, water levels)
- ❌ Weather forecast as an input
- ❌ Integration with GIS systems (QGIS, ArcGIS)
- ❌ Import of the user's own data (shapefiles, rasters)
- ❌ Connection to external databases
- ❌ A public API for other systems

#### 2.2.5 User Functions

**NOT in the MVP:**
- ❌ User accounts (registration, login)
- ❌ Saving analyses to a user profile
- ❌ Analysis history
- ❌ Multi-user collaboration (sharing, comments)
- ❌ Roles and permissions (admin, user, viewer) — note: a simple admin API key authentication is implemented ([ADR-034](DECISIONS.md#adr-034-panel-administracyjno-diagnostyczny)), but it is not a full role system
- ❌ Email/SMS notifications about the end of an analysis

#### 2.2.6 Reports and Exports

**NOT in the MVP:**
- ❌ Generating any reports

#### 2.2.7 Alternative Interfaces

**NOT in the MVP:**
- ❌ Mobile application
- ❌ Desktop application
- ❌ CLI (command-line interface)

---

### 2.3 ⏳ FUTURE SCOPE - Planned for the Future

#### Post-MVP Roadmap

- 📊 Export of PDF reports (with a map, charts and parameters)
- 📈 Multi-scenario analysis (comparing Q1%, Q10%, Q50%)
- ~~🎨 Configurable maps (choice of the base layer)~~ — **DONE** (CP4: OSM, ESRI, OpenTopoMap, GUGiK WMTS; today OpenFreeMap grey, OSM GUGiK grey, „Ortofotomapa GUGiK” and none, 2.1.1)
- ~~🔗 Public API (REST, OpenAPI documentation)~~ — **PARTLY DONE** (the OpenAPI document is at `/api/v1/openapi.json`, its page at `/api/v1/docs/`, Nogat AGI-6.12)
- ~~🔬 Nash IUH / Snyder UH~~ — **DONE** (CP5: 3 UH models with a selector)
- ~~🗺️ BDOT stream matching~~ — **DONE** ([ADR-044](DECISIONS.md#adr-044-bdot10k-stream-matching-w-preprocessingu): matching the DEM streams to BDOT10k)
- ~~📐 Flow paths (longest/divide/centroid)~~ — **DONE** (CP5: flow paths in the parameters)
- ~~✨ Chaikin smoothing of boundaries~~ — **DONE** ([ADR-032](DECISIONS.md#adr-032-wygladzanie-granic-zlewni-chaikin-smoothing): ST_ChaikinSmoothing)
- ~~🏛️ WFS TERYT~~ — **DONE** (CP5: integration with the TERYT register; since ADR-061 Kartograf finds the counties of an area, and the WFS code is gone)
- ~~🔍 DEM auto-discovery~~ — **DONE** (CP5: automatic detection of the DEM sheets)
- 🧪 Calibration module (comparison with measurements)
- 🎯 Parameter optimization
- 🔄 Double DEM analysis (with and without endorheic areas) — backlog

---

## 3. DATA SCOPE

### 3.1 ✅ Input Data - In Scope

#### 3.1.1 Digital Elevation Model (DEM, Polish NMT)

**Source:** GUGiK through Kartograf 0.15.0 (`DownloadManager.download_sheets` into the Kartograf store `cache/kartograf/`, `MetadataCache`; automatic download of the DEM sheets)
**Format:** ARC/INFO ASCII GRID → VRT mosaic
**Resolution:** 5 m (Kartograf `GugikProvider(resolution="5m")`, vertical datum EVRF2007; `bootstrap --resolution 1m` selects 1 m)
**Coordinate system:** EPSG:2180 (PL-1992)
**Spatial extent:** A bbox defined at setup (e.g. `16.9279,52.3729,17.3825,52.5870`)
**Update:** Once, at the setup of the system (or on request after the DEM is updated)

**Preprocessing (pyflwdir):**
- Raising buildings in the DEM (+5 m under BUBD of BDOT10k, [ADR-033](DECISIONS.md#adr-033-podniesienie-budynkow-w-nmt-building-raising))
- Classification of water bodies (waterbody-mode: auto/none/custom, [ADR-031](DECISIONS.md#adr-031-flaga---waterbody-mode-do-sterowania-obsługa-zbiornikow-wodnych))
- Filling depressions (sink filling)
- Computing flow directions (D8)
- Computing flow accumulation
- Computing the slope
- Vectorization of the streams (FA thresholds since 2026-11-05: 10 000, 100 000, 1 000 000 and 10 000 000 m²) → PostGIS `stream_network`
- Vectorization of the sub-catchments → PostGIS `stream_catchments`
- Building the in-memory graph (CatchmentGraph, ~44k nodes, ~0.5 MB)
- Generating overlays: DEM hillshade (PNG + XYZ pyramid), streams overlay
- Generating MVT tiles (tippecanoe)

#### 3.1.2 Land Cover

**Sources:** GUGiK - BDOT10k (through Kartograf 0.15.0, `download_landcover`: automatic download of the whole package of each district, Polish *powiat*, into the store)
**Format:** GeoPackage
**Coordinate system:** EPSG:2180
**Extent:** The districts that cover the bbox
**Update:** Once a quarter (or on request)

**Categories (8, `land_cover.category`):**
- `woda`: surface waters
- `droga`: roads, railways and paved yards
- `zabudowa_przemysłowa`: industrial, storage and commercial land
- `zabudowa_mieszkaniowa`: residential land
- `grunt_orny`: arable land
- `łąka`: meadows, pastures and grassland
- `las`: forests
- `inny`: other land, among it the lawns of parks, sports grounds and airports ([ADR-078](decisions/0078-wetlands-are-soil-group-d-and-lawns-are-open-space.md))

**Preprocessing:**
- Import into PostGIS (table `land_cover`, ~112k objects): the PT layers split by their attributes, the industrial complexes, then the sports and recreation complexes and airports cut out of the grass ([ADR-074](decisions/0074-land-cover-from-the-bdot10k-partition-and-its-attributes.md), [ADR-078](decisions/0078-wetlands-are-soil-group-d-and-lawns-are-open-space.md)); each row keeps its source in `bdot_class`
- No CN is stored (migration 006): the CN of every piece where a land cover row lies on a soil group is the TR-55 value of Hydrolog's table for the cover of its category and source, computed at query time (`core/cn_tables.py`, [ADR-075](decisions/0075-cn-of-soil-cover-complexes.md))
- Serving as MVT (`/api/tiles/landcover/`)

#### 3.1.3 Stream Network

**Source:** Generated automatically from the DEM (flow accumulation thresholds since 2026-11-05: 10 000, 100 000, 1 000 000 and 10 000 000 m²)
**Format:** PostGIS (table `stream_network`)
**Attributes:**
- Strahler order
- Length [m]
- Upstream area [km²]
- Segment index (1-based per threshold)
- Threshold [m²]

**Matching to BDOT10k ([ADR-044](DECISIONS.md#adr-044-bdot10k-stream-matching-w-preprocessingu)):**
- Matching the DEM streams to the BDOT10k reference streams
- Table `bdot_streams` — the reference streams from BDOT10k
- Naming the streams on the basis of the geometric match

**Preprocessing:**
- Vectorization of the streams from the flow accumulation raster (pyflwdir)
- Splitting into segments at confluences and at changes of the Strahler order
- Geometry simplification (`simplify_tol = 2*cellsize`)
- Import into PostGIS with spatial indexes
- Serving as MVT (`/api/tiles/streams/`)

#### 3.1.4 Precipitation Data

**None since 0.12.0 (ADR-099):** the design rainfall depth is the user's (§2.1.3). Until 0.12.0 the bootstrap fetched IMGW-PIB's PMAXTP maximum precipitation of a 2 km grid through Obserwator into the table `precipitation_data`, and the design depth of a watershed was the mean of the grid points weighted by their Thiessen polygons inside it (ADR-069); migration 009 drops the table.

#### 3.1.5 Soil Data (HSG)

**Source:** ISRIC SoilGrids (clay, sand and silt of the layers of 0-100 cm) through Kartograf 0.15.0, which classifies the USDA texture of each layer and gives each cell the hydrologic soil group of its least permeable layer ([ADR-079](decisions/0079-soil-groups-from-the-least-permeable-layer.md); `soil.hsg_depth_rule: topsoil` takes the 0-5 cm layer)
**Format:** GeoTIFF (the HSG raster of Poland, a version of the Kartograf store) → polygons → PostGIS (table `soil_hsg`)
**Attributes:** Hydrologic Soil Group (A/B/C/D)
**Preprocessing:**
- Clipping to the DEM mosaic and warping to EPSG:2180 (250 m cells)
- Nearest-neighbour fill of the missing pixels (distance_transform_edt)
- Polygonization; the soil under the wetlands of the BDOT10k packages (`OT_OIMK_A`) becomes group D ([ADR-078](decisions/0078-wetlands-are-soil-group-d-and-lawns-are-open-space.md)) → import into PostGIS (~197 polygons)

---

### 3.2 ❌ Data Outside the MVP

**NOT in the MVP:**
- ❌ Measurement data from gauging stations
- ❌ Weather forecasts
- ❌ Data on retention reservoirs
- ❌ Data on the capacity of bridges/culverts
- ~~❌ Geological data (soil permeability)~~ — **DONE** (HSG from SoilGrids, section 3.1.5)
- ❌ Data on historical land use (changes in time)
- ❌ Satellite data (Sentinel, Landsat)
- ❌ LiDAR (point clouds)
- ❌ Cadastral data
- ❌ High-resolution orthophotos

---

### 3.3 Output Data Formats

**✅ In scope:**
- GeoJSON (watershed boundary, main stream)
- Shapefile (watershed boundary)
- CSV (watershed parameters, hydrograph)
- JSON (the full API response)

**❌ Out of scope:**
- GeoPackage
- KML/KMZ
- DWG/DXF
- GeoTIFF (result rasters)
- NetCDF
- HDF5

---

## 4. GEOGRAPHIC SCOPE

### 4.1 ✅ Area Covered by the System

**Spatial extent:**
- **Base area:** Chosen by the user during the setup
- **Area size:** typically 50-200 km²
- **Buffer:** +1 km beyond the municipal boundary

**Limits:**
- **Minimum area:** 2 cells of the DEM raster

**Coordinate systems:**
- **Internal:** EPSG:2180 (PL-1992)
- **Frontend (map):** EPSG:4326 (WGS84) - automatic transformation
- **API input/output:** WGS84 (lat/lon)

---

### 4.2 ❌ Areas Outside the Scope

**NOT in the MVP:**
- ❌ Areas outside Poland
- ❌ Adding new areas dynamically by the user
- ~~❌ Mountain areas > 1500 m a.s.l. (limits of the SCS model)~~

---

## 5. TECHNICAL SCOPE

### 5.1 ✅ Technologies and Tools

#### Backend
**Language:** Python 3.12+
**Framework:** FastAPI
**Database:** PostgreSQL 16+ with PostGIS 3.4+
**Libraries:**
- GeoPandas, Shapely (spatial operations)
- Rasterio, GDAL (raster preprocessing)
- NumPy, SciPy (numerical computation)
- pyflwdir (hydrological analysis — D8, flow accumulation)
- Pydantic (data validation)
- SQLAlchemy (ORM)
- Nogat's logging module (a copy in `core/nogat_logging.py`; access, application and lifecycle logs, DEV-12.4 to DEV-12.9)
- psutil (resource monitoring — admin panel)
- Alembic (database migrations)
**Own libraries:**
- Hydrolog 0.17.0 (tag `v0.17.0`, range `>=0.17.0,<0.18`; hydrological calculations)
- Kartograf 0.15.0 (tag `v0.15.0`, range `>=0.15.0,<0.16`; it selects the sheets by the features of `--geometry`; downloading the DEM, land cover, HSG, BDOT10k)
- Obserwator is no dependency (ADR-099): the form only names it as a place to look a design depth up, and the browser imports its series export as an own rainfall series
- Hydrograf 0.12.0 pins the tags Hydrolog `v0.17.0` and Kartograf `v0.15.0` (REL-5.3), and its ranges start at them; it does not depend on Obserwator (ADR-099).
- Hydrograf 0.11.0 pinned the tags Obserwator `v3.12.1`, Hydrolog `v0.17.0` and Kartograf `v0.14.1` (REL-5.3), and its ranges start at them.
- Hydrograf 0.10.0 pinned the tags Obserwator `v3.12.0`, Hydrolog `v0.16.0` and Kartograf `v0.14.0` of Nogat's release set v0.11.0 (REL-5.3, REL-6.4), and its ranges start at them.
- Hydrograf 0.8.4 pinned the tags Obserwator `v3.10.0`, Hydrolog `v0.14.2` and Kartograf `v0.12.0` of Nogat's release set v0.9.0 (candidate-24), the release round of 2026-12-13 (REL-5.3, REL-6.4), within unchanged ranges.
- Hydrograf 0.8.3 pins the tags Obserwator `v3.9.8`, Hydrolog `v0.14.2` and Kartograf `v0.12.0` of Nogat's release set v0.8.0 (candidate-23), the release round of 2026-12-11 (REL-5.3, REL-6.4), within unchanged ranges.
- Hydrograf 0.8.2 pins the tags Obserwator `v3.9.7`, Hydrolog `v0.14.1` and Kartograf `v0.12.0` of Nogat's release set v0.8.0 (candidate-22), the release round of 2026-12-11 (REL-5.2, REL-5.3, REL-6.4), with the ranges widened to `kartograf<0.13` and `hydrolog<0.15`; during the patch's work its branch pinned the tags Obserwator `v3.9.6`, Hydrolog `v0.14.0` and Kartograf `v0.11.0`.
- Hydrograf 0.8.1 pins the tags Obserwator `v3.5.1`, Hydrolog `v0.11.1` and Kartograf `v0.10.1` of Nogat's release set candidate-20, the release round of 2026-12-03 (REL-5.3, REL-6.4); during the patch's work its branch pinned Hydrolog's commit `20b3f67`. Hydrograf 0.8.0 pinned the tags Obserwator `v3.5.0`, Hydrolog `v0.11.0` and Kartograf `v0.10.0` of Nogat's release set candidate-19, the release round of 2026-12-01 (REL-5.2, REL-5.3, REL-6.4). Hydrograf 0.7.3 pinned the tags Obserwator `v3.3.2` and Hydrolog `v0.10.2` of Nogat's release set candidate-18, the release round of 2026-11-29, with Kartograf's tag `v0.9.0`, which the round keeps (REL-5.3, REL-6.4). Hydrograf 0.7.2 pinned Hydrolog's tag `v0.10.1` of Nogat's release set candidate-17, the release round of 2026-11-28, with the tags Obserwator `v3.3.1` and Kartograf `v0.9.0` (REL-5.3, REL-6.4). Hydrograf 0.7.1 pinned Obserwator's tag `v3.3.1` of Nogat's release set candidate-17, the release round of 2026-11-28, with the tags of Kartograf and Hydrolog, which the round keeps (REL-5.3, REL-6.4). Hydrograf 0.7.0 pinned the tags of the release round of 2026-11-25, with Kartograf's tag, which the round keeps (REL-5.2, REL-5.3, REL-5.6); during the round it pinned the commits Obserwator `2637350` and Hydrolog `d65472b` (Nogat's release set candidate-16). Hydrograf 0.6.1 pinned the tags Hydrolog `v0.9.1` (range `>=0.9.0,<0.10`), Kartograf `v0.9.0` and Obserwator `v3.2.1` of the release round of 2026-11-24; during the round it pinned the commits Kartograf `05052b3`, Obserwator `1ffe40d` and Hydrolog `1b25a91` (Nogat's release set candidate-13). Hydrograf 0.6.0 pinned the tags Hydrolog `v0.9.0`, Kartograf `v0.8.2` and Obserwator `v3.1.0`; during its round it pinned the commits Hydrolog `64f6e21` (0.9.0.dev6) and Obserwator `4bf0ce3` (3.1.0.dev0) of their `develop`; Hydrograf 0.5.2 pinned Kartograf `v0.8.2`, Obserwator `v3.0.1` and Hydrolog `v0.8.1`

#### Frontend
**Languages:** HTML5, CSS3, JavaScript (ES6+) — Vanilla JS, no framework
**Map:** MapLibre GL JS 6.14.0 ([ADR-092](decisions/0092-the-map-on-maplibre-gl-js.md); the same files as Obserwator and Archiwista), the base maps through the kit's `maplibreBasemap`, their names in Noto Sans 2.0 (`vendor/openmaptiles-fonts-2.0/`); it needs WebGL 2 (Chrome 56, Firefox 51, Edge 79, Safari 15), without which the panels work without a map
**Charts:** Nogat's kit `nogat-chart.js` and `nogat-chart.css` (DEV-15.16, [ADR-090](decisions/0090-charts-on-the-nogat-kit.md)): SVG in the tokens' classes, zoom and pan of a time, distance or share axis, readout by pointer, finger and keys, PNG with the providers' lines
**Libraries:** served by Hydrograf from `frontend/vendor/` with their licences and `integrity` (MapLibre's module and worker, loaded by `import()`, checked by their SHA-256 in the contract tests); the CSP allows scripts, styles and fonts from the site only, no CDN ([ADR-085](decisions/0085-gugik-and-soilgrids-lines-own-files-and-logs.md))
**UI framework:** none (own shell `chrome.css` + `app.css` on the main page; Nogat's kit `nogat-admin.css` and `admin/admin.css` on the admin page), in the tokens
**Nogat's GUI kit:** 1.3.0 in `frontend/nogat/` (`nogat-kit.json`; copied, never edited): the menu „Aplikacje”, the hand-off to Hydrolog, the strip of the providers' lines, the base maps and their catalogue ([ADR-089](decisions/0089-shared-base-maps-from-the-nogat-kit.md)), the charts (ADR-090), the regulamin template 1.1 and the admin panel; its command form is not used yet
**Style:** Nogat visual identity (DEV-15.3, ECO-055, [ADR-065](decisions/0065-nogat-visual-identity-and-archiwista-shell.md)): tokens in `css/tokens.css` (a copy of Nogat's `design/tokens.css`), the Archiwista shell (top bar, navigation rail, the panels „Warstwy” and „Zlewnia”, phone layout ≤ 860 px), light and dark theme
**Modules:** 25 JS modules of `js/` on `window.Hydrograf` (IIFE): api, map, charts, layers, profile, hydrograph, custom-rain, rain-export, info, info-texts, advanced, depressions, results, identify, coords, network, handoff, attribution, instance, nogat, terms, feedback, welcome, shell, app; the admin page's 5 modules in `frontend/admin/` (admin, resources, processing, cleanup, boundaries) on `window.Hydrograf.admin`; outside the namespace: `theme-init.js`, `theme-switch.js`
**Map base layers:** the entries of the kit's catalogue `nogat-basemaps.json` the deployment allows (`basemaps`, `basemap_mirrors`, `basemap_extra` of its nogat.toml; `GET /api/v1/basemaps`; ADR-089): OpenFreeMap grey (vector, the kit's grey style with Polish names), OSM GUGiK grey (Poland only), „Ortofotomapa GUGiK” (WMTS of geoportal.gov.pl, Poland only), no base layer; overlay: flood hazard map (MZP) of Wody Polskie (WMS)
**Pages:** `index.html` (main), `admin/index.html` (admin panel at `/admin/`), `guide/index.html` (user guide at `/guide/`, its former `/instrukcja/` answering 308; [ADR-093](decisions/0093-english-identifiers.md)), `terms.html` (the regulamin of a public deployment, filled by the API; [ADR-084](decisions/0084-public-service-terms-limit-and-statistics.md); its former `regulamin.html` answers 308)

#### Infrastructure
**Containerization:** Docker + Docker Compose (3 containers: db, api, nginx)
**Reverse proxy:** Nginx (alpine); it passes the pages and `/api/` to the API and sets no limit of its own
**Public service ([ADR-084](decisions/0084-public-service-terms-limit-and-statistics.md)):** Nogat's regulamin from `[nogat.operator]` of NOGAT_CONFIG, a request limit per client address in the API (one process), logs without client addresses that the API deletes after 14 days (`<state_dir>/hydrograf/logs`, Nogat DEV-12.4 to DEV-12.9; nginx keeps none), anonymous daily totals in `<data_dir>/hydrograf/stats.jsonl`, „Zgłoś uwagę” with the text and the view's context only
**Server:** Own
**CI/CD:** GitHub Actions (or GitLab CI)
**Monitoring:** The admin panel `/admin/` („Stan” and „Zasoby”: checks, uptime, CPU/RAM, DB pool) + the health check `/health`

---

### 5.2 ❌ Technologies Outside the Scope

**NOT in the MVP:**
- ❌ Kubernetes / orchestration
- ❌ Cloud hosting (AWS, Azure, GCP)
- ❌ Message queue (RabbitMQ, Kafka)
- ❌ Caching layer (Redis, Memcached)
- ❌ Load balancer
- ❌ CDN
- ❌ Elasticsearch (search)
- ❌ Microservices architecture
- ❌ GraphQL
- ❌ WebSockets (real-time updates) — note: SSE (Server-Sent Events) is used in the admin panel to stream the bootstrap logs
- ❌ Server-Side Rendering (SSR)
- ❌ Progressive Web App (PWA)

---

## 6. PERFORMANCE SCOPE

### 6.1 ✅ Guaranteed SLA (Service Level Agreement)

**API response time:**
- Watershed delineation: **< 10 seconds** (95th percentile)
- Physiographic parameters: **< 2 seconds**
- Hydrograph generation: **< 5 seconds**
- Map loading: **< 2 seconds**

**Throughput:**
- Concurrent users: **10** (MVP)
- Requests per minute: **50**

**Availability:**
- Uptime: **99%** (allowed downtime: ~7h/month)
- Planned maintenance: max 2h/week (at night)

**Data limits:**
- API timeout: **30 seconds**

---

### 6.2 ❌ Not Guaranteed

**NOT guaranteed in the MVP:**
- ❌ Support for > 10 concurrent users
- ❌ Response time < 1s for all operations
- ❌ 99.9% uptime (three nines)
- ❌ Horizontal scaling
- ❌ Disaster recovery < 1h
- ❌ Real-time backups (daily only)

---

## 7. CONSTRAINTS AND ASSUMPTIONS

### 7.1 Technical Constraints

**Preprocessing:**
- ⚠️ **One-off DEM preprocessing:** ~45 minutes (the bootstrap pipeline, measured on a bbox of ~400 km²)
- ⚠️ **Needs a server:** at least 8 GB RAM, 100 GB of disk
- ⚠️ **Can be started from the admin panel** (`/admin/` → „Przetwarzanie NMT”) or from the CLI (`bootstrap.py`)
- ⚠️ **Buildings are not raised yet:** `process_dem` can raise the DEM under the building footprints ([ADR-033](DECISIONS.md#adr-033-podniesienie-budynkow-w-nmt-building-raising)), but no script passes them, so the flow paths can cross buildings ([BACKLOG.md](BACKLOG.md))

**Hydrological model:**
- ⚠️ **SCS CN model:** For watersheds < 250 km²
- ⚠️ **Uniform precipitation:** A simplification for small watersheds
- ⚠️ **No routing:** The hydrograph is for the closing cross-section
- ⚠️ **AMC-II conditions:** Average moisture conditions

**Data:**
- ⚠️ **DEM quality:** Depends on GUGiK (artefacts are possible)
- ⚠️ **Currency of the data:** The land cover may be out of date

---

### 7.2 Business Assumptions

**Users:**
- ✓ Have a computer with a browser (Chrome, Firefox, Edge)
- ✓ Screen resolution: at least 1280 × 720 px
- ✓ Basic knowledge of maps and GIS
- ✓ Understand hydrological terms (or are willing to learn)

**Environment:**
- ✓ Public access over the internet (production behind a Cloudflare Tunnel) under the regulamin of the service, with the request limit and logs without client addresses ([ADR-084](decisions/0084-public-service-terms-limit-and-statistics.md), [ADR-085](decisions/0085-gugik-and-soilgrids-lines-own-files-and-logs.md)); the MVP assumed an internal network
- ✓ Stable network connection (10 Mbps)
- ✓ The server runs 24/7 (except maintenance)

**Support:**
- ✓ User documentation in Polish

---

### 7.3 Legal and Licensing Assumptions

**Data:**
- ✓ GUGiK data (NMT, BDOT10k): every product made with them carries the line G (the products, the years of their data, the days of download; [ADR-085](decisions/0085-gugik-and-soilgrids-lines-own-files-and-logs.md))
- ✓ IMGW-PIB and ČHMÚ data only in an own rainfall series the user imports (Obserwator's series export): a product made with it carries IMGW-PIB's lines S, P and the link to its terms RD, or ČHMÚ's C and CP ([ADR-083](decisions/0083-provider-attribution-in-every-product.md)); no PMAXTP data (ADR-099)
- ✓ ISRIC SoilGrids: CC BY 4.0, the line SG on every product made with the soil groups ([ADR-085](decisions/0085-gugik-and-soilgrids-lines-own-files-and-logs.md))
- ✓ OpenStreetMap: ODbL licence (attribution required)

**Code:**
- ✓ Source code: Proprietary (owned by the organization)
- ✓ Open-source libraries: Compliance with the licences (MIT, BSD, Apache)

**Responsibility:**
- ⚠️ The system is a tool that supports decisions
- ⚠️ The user is responsible for the interpretation of the results
- ⚠️ No guarantee of 100% accuracy (it depends on the input data)

---

## 8. SUCCESS CRITERIA

### 8.1 Definition of "Done" for the MVP

**Functionally:**
- ✅ All user stories (MUST HAVE) of [PRD.md](PRD.md) are implemented
- ✅ The system delineates a watershed for 95%+ of the clicks on streams
- ✅ It generates a hydrograph for every duration offered (5 min to 72 h) and a depth the user enters

**Quality:**
- ✅ Unit tests: > 80% coverage
- ✅ E2E tests: 100% of the critical paths pass
- ✅ Code review: all PRs approved
- ✅ Documentation: complete (user + technical docs)

**Performance:**
- ✅ 95% of the requests are within the time targets (10s, 5s, 2s)
- ✅ The system is stable for 10 concurrent users
- ✅ No critical bugs in production for 1 week

**Acceptance:**
- ✅ 3 test users accepted the system (UAT)
- ✅ The Product Owner accepted the MVP

---

### 8.2 Post-Launch Success Metrics

**Satisfaction:**
- 🎯 < 5 critical bug reports/month

**Performance:**
- 🎯 Mean response time < 5s
- 🎯 No timeouts in more than 1% of the requests

---

## 9. DEPENDENCIES

### 9.1 External Dependencies

**Data:**
- 🔗 **GUGiK Geoportal:** Availability of the DEM and BDOT10k data
- 🔗 **The user's design depth:** a design standard, a station statistic or IMGW-PIB's atlas (outside Hydrograf)
- 🔗 **OpenStreetMap:** The map base layer

**Infrastructure:**
- 🔗 **Physical server:** Availability and operation
- 🔗 **Internet connection:** For access to the APIs and maps

**Team:**
- 🔗 **Backend developer:** Full-time availability
- 🔗 **Frontend developer:** Full-time availability
- 🔗 **GIS specialist:** Part-time availability for the preprocessing

---

### 9.2 Internal Dependencies (Between Phases)

```
PHASE 0: Preprocessing
   ↓ (data in PostGIS)
PHASE 1: Watershed delineation
   ↓ (boundary GeoJSON)
PHASE 2: Physiographic parameters
   ↓ (CN, tc)
PHASE 3: Hydrograph generation
```

**Blockers:**
- ⚠️ Phase 1 needs Phase 0 (preprocessing) to be finished
- ⚠️ Phase 2 needs a working Phase 1 (watershed boundary)
- ⚠️ Phase 3 needs Phase 2 (CN, morphometric parameters)

---

## 10. RISKS & MITIGATION

### 10.1 High Risk

**Risk 1: A wrong design depth entered by the user**
- **Probability:** Medium
- **Impact:** High (a wrong hydrograph)
- **Mitigation:**
  - A depth above the envelope of the world's greatest point rainfalls for the duration is refused (a slip of units)
  - The result states P, the duration and the ARF; the form points to where a depth can be looked up

**Risk 2: DEM data quality**
- **Probability:** Medium
- **Impact:** High (wrong watershed boundaries)
- **Mitigation:**
  - Visual validation after the preprocessing
  - Comparison with reference data (topographic map, orthophoto)
  - Documenting the limitations for the user
  - Manual correction (future scope)

---

### 10.2 Medium Risk

**Risk 3: Performance for large watersheds**
- **Probability:** High
- **Impact:** Medium (time > 10s for watersheds > 200 km²)
- **Mitigation:**
  - Optimization of the algorithms (early termination)
  - Database indexes
- **Note:** For watersheds > 250 km² the SCS-CN hydrograph is not available (a limit of the method)

**Risk 4: Users lack experience**
- **Probability:** Medium
- **Impact:** Medium (incorrect use of the system)
- **Mitigation:**
  - An intuitive interface (user testing)
  - Tooltips and help text
  - User documentation with examples
  - Webinars/training after the deployment

---

### 10.3 Low Risk

**Risk 5: Server failure**
- **Probability:** Low
- **Impact:** High (downtime)
- **Mitigation:**
  - Daily backups
  - Monitoring (Prometheus + alerting)
  - Recovery procedure (< 4h)
  - A plan to migrate to a VPS (if the current server fails)

---

## 11. ACCEPTANCE CRITERIA - MVP Acceptance Criteria

### 11.1 Functional (Must Pass)

- ✅ **F1:** The user can click a point on the map and see the watershed boundary in < 10s
- ✅ **F2:** The system shows the physiographic parameters of the watershed
- ✅ **F3:** The user can enter a design depth for a duration of 5 min to 72 h, or an own rainfall series
- ✅ **F4:** The system generates a hydrograph in < 5s and shows the chart
- ✅ **F5:** The user can export the boundary as GeoJSON/Shapefile
- ✅ **F6:** The user can export the hydrograph as CSV
- ✅ **F7:** The system shows error messages for the edge cases (no stream or outside the area)

### 11.2 Non-Functional (Must Pass)

- ✅ **NF1:** The system works in Chrome, Firefox, Edge, Safari (latest versions); the map needs WebGL 2
- ✅ **NF2:** UI responsiveness < 100ms for interactions
- ✅ **NF3:** Test coverage > 80%
- ✅ **NF4:** The user documentation is complete (setup, usage, troubleshooting)
- ✅ **NF5:** The technical documentation is complete (architecture, API, deployment)
- ✅ **NF6:** No SQL injection vulnerabilities (security audit)
- ✅ **NF7:** Uptime > 99% in the first production week

### 11.3 User Acceptance Testing (UAT)

**Test scenarios:**
1. A new user can do a complete analysis (watershed → hydrograph) without help in < 5 minutes
2. The user can export the results and use them in another tool (QGIS)
3. The error messages are understandable and helpful

**Acceptance:**
- At least 3 test users must accept the system (rating ≥ 4/5)
- The Product Owner must accept all the functions
- Zero critical bugs in the UAT

---

## 12. HANDOFF CRITERIA

### 12.1 To Production

**Code:**
- ✅ All PRs merged into `main`
- ✅ Version tags (semantic versioning): `v1.0.0`
- ✅ [CHANGELOG.md](CHANGELOG.md) updated

**Deployment:**
- ✅ Docker images built and tested
- ✅ docker-compose.yml ready for production
- ✅ Environment variables (.env) configured
- ✅ Nginx as a reverse proxy
- ✅ HTTPS configured (Certbot)

**Database:**
- ✅ Preprocessing finished
- ✅ Backup strategy configured (cron job)
- ✅ Database migrations applied

**Monitoring:**
- ✅ Application logs work
- ✅ Health check endpoint: `/health`
- ✅ Prometheus metrics exposed (optional)

**Documentation:**
- ✅ README.md with deployment instructions
- ✅ User manual (PL) available
- ✅ API documentation (OpenAPI and its page `/api/v1/docs/`)
- ✅ Runbook for operations (restart, backup, restore)

---

### 12.2 To Maintenance

**Handoff to the maintenance team:**
- 📋 A list of the known limitations and workarounds
- 📋 Contacts of the developers (email, Slack)

**Monitoring and alerts:**
- 🔔 Alert: Downtime > 5 minutes
- 🔔 Alert: Response time > 30s
- 🔔 Alert: Disk usage > 80%
- 🔔 Alert: Database connection failures

---

## 13. OUT OF SCOPE - Summary

### What Is Definitely NOT in the MVP:

**Functions:**
- ❌ Routing, retention modelling, flood maps
- ❌ Multi-scenario analysis, calibration
- ❌ 3D visualizations, animations
- ❌ Real-time integrations, a public API

**Users:**
- ❌ Accounts, history, collaboration
- ❌ Roles and permissions
- ❌ Notifications, newsletters

**Data:**
- ❌ Field measurements, forecasts, satellite data
- ❌ Multiple regions, import of own data

**Technology:**
- ❌ Cloud hosting, Kubernetes, microservices
- ❌ Mobile applications, CLI, GraphQL

**Reports:**
- ❌ PDF generation, templates, batch export

---

## 14. CHANGE MANAGEMENT

### 14.1 How to Change the Scope?

**Process:**
1. **Proposal:** An issue on GitHub/GitLab with the tag `scope-change`
2. **Analysis:** Impact assessment (time, resources, risk)
3. **Discussion:** The team + the Product Owner
4. **Decision:** Go/No-Go
5. **Documentation:** Update SCOPE.md + [PRD.md](PRD.md) + [CHANGELOG.md](CHANGELOG.md)

**Acceptance criteria of a change:**
- ✅ Business justification
- ✅ Estimate of the effort (story points)
- ✅ No conflict with the existing scope
- ✅ Acceptance by the Product Owner
- ✅ Available resources (time, people)

---

### 14.2 Scope Creep Prevention

**Rules:**
- 🛑 **No new functions without documentation in SCOPE.md**
- 🛑 **Not "just a quick addition of X"** - always through the change management process
- 🛑 **MVP = Minimum Viable Product** - resist the temptation of "nice to have"
- ✅ **Feature requests → backlog** (not the MVP)
- ✅ **Re-prioritization every 2 weeks** (sprint planning)

---

## 15. GLOSSARY

| Term | Definition |
|------|------------|
| **MVP** | Minimum Viable Product - a basic version with the key functions |
| **In Scope** | A function/element covered by the scope of the project |
| **Out of Scope** | A function/element outside the scope of the project |
| **Future Scope** | A function planned for the future (post-MVP) |
| **SLA** | Service Level Agreement - a guaranteed level of service |
| **UAT** | User Acceptance Testing |
| **NMT** | Numeryczny Model Terenu - the digital elevation model (DEM) |
| **CN** | Curve Number - a parameter of the surface runoff |
| **SCS** | Soil Conservation Service - a hydrological method |
| **Pmax_PT** | Maximum precipitation of a given probability and duration (IMGW-PIB's PMAXTP; not used by Hydrograf since 0.12.0, ADR-099) |
| **HSG** | Hydrologic Soil Group - the hydrologic group of a soil (A/B/C/D) |
| **MVT** | Mapbox Vector Tiles - a format of vector tiles |
| **BFS** | Breadth-First Search - a graph search that goes level by level |
| **SSE** | Server-Sent Events - a protocol that streams data from the server |
| **ADR** | Architecture Decision Record |

---

**Document version:** 1.40
**Date of the last update:** 2026-12-24
**Current version:** v0.12.0 (`backend/pyproject.toml`): the tags Hydrolog `v0.17.0` and Kartograf `v0.15.0`; before it v0.11.0: the tags Obserwator `v3.12.1`, Hydrolog `v0.17.0` and Kartograf `v0.14.1`; before it v0.10.0: the tags Obserwator `v3.12.0`, Hydrolog `v0.16.0` and Kartograf `v0.14.0` of Nogat's release set v0.11.0; before it v0.9.0: the tags Obserwator `v3.11.1`, Hydrolog `v0.15.0` and Kartograf `v0.13.0`; before it v0.8.4: the tag Obserwator `v3.10.0` of Nogat's release set v0.9.0 (candidate-24), the release round of 2026-12-13, with Hydrolog `v0.14.2` and Kartograf `v0.12.0`, and a project's Kartograf store without `root` read as this host's store ([ADR-095](decisions/0095-a-project-store-without-root-is-this-hosts-store.md)); before it v0.8.3: the tags Obserwator `v3.9.8`, Hydrolog `v0.14.2` and Kartograf `v0.12.0` of Nogat's release set v0.8.0 (candidate-23), the release round of 2026-12-11; before it v0.8.2: the tags Obserwator `v3.9.7`, Hydrolog `v0.14.1` and Kartograf `v0.12.0` of Nogat's release set v0.8.0 (candidate-22), the release round of 2026-12-11; before it v0.8.1: English identifiers ([ADR-093](decisions/0093-english-identifiers.md): the guide at `/guide/`, the terms at `/terms.html`, `hyetograph_*` with `hietogram_*` deprecated), the start page's social preview ([ADR-094](decisions/0094-social-preview-of-the-start-page.md)), Nogat's kit 1.4.2
**Planned MVP version:** v1.0.0 (CP5)
**Status:** Approved — the project is in active development

**Change history:**
- 1.40 (2026-12-24): the user's design depth replaces PMAXTP (ADR-099): 1.1, the design rainfall of 2.1.3, the hyetographs without Euler II, 3.1.4 without precipitation data, 5.1 without Obserwator, the licences of 7.3, 8.1 and 9.1, the risk 1 of 10.1, F3 of 11.1 and the glossary
- 1.39 (2026-12-24): the current version v0.10.0 with its pins and ranges in 3.1.1, 3.1.2, 3.1.4, 3.1.5 and 5.1; the header and the footer 1.39
- 1.38 (2026-12-13): Kartograf 0.12.0, the pinned tag, in place of 0.8.2 in the sources of 3.1.1, 3.1.2 and 3.1.5; the header and the footer 1.38
- 1.37 (2026-12-13): the release of Hydrograf 0.8.4: the current version v0.8.4; the tag Obserwator `v3.10.0` of Nogat's release set v0.9.0 (candidate-24), with Hydrolog `v0.14.2` and Kartograf `v0.12.0` and within the unchanged ranges, in 3.1.4 and 5.1; the header and the footer 1.37
- 1.36 (2026-12-11): the release of Hydrograf 0.8.3: the current version v0.8.3; the tags Obserwator `v3.9.8` and Hydrolog `v0.14.2` of Nogat's release set v0.8.0 (candidate-23), with Kartograf `v0.12.0` and within the unchanged ranges, in 3.1.4 and 5.1; the header and the footer 1.36
- 1.35 (2026-12-11): the release of Hydrograf 0.8.2: the current version v0.8.2; the tags Obserwator `v3.9.7`, Hydrolog `v0.14.1` (range `>=0.11.0,<0.15`) and Kartograf `v0.12.0` (range `>=0.10.0,<0.13`) of Nogat's release set v0.8.0 (candidate-22) in 3.1.4 and 5.1; the header and the footer 1.35
- 1.34 (2026-12-03): the release of Hydrograf 0.8.1: the current version v0.8.1; the tags Obserwator `v3.5.1`, Hydrolog `v0.11.1` and Kartograf `v0.10.1` of Nogat's release set candidate-20, within the unchanged ranges, in 3.1.4 and 5.1; the header and the footer 1.34
- 1.33 (2026-12-01): the release of Hydrograf 0.8.0: the current version v0.8.0; the tags Obserwator `v3.5.0`, Hydrolog `v0.11.0` (range `>=0.11.0,<0.12`) and Kartograf `v0.10.0` (range `>=0.10.0,<0.11`) of Nogat's release set candidate-19 in 3.1.4 and 5.1; the header and the footer 1.33
- 1.32 (2026-11-30): the map on MapLibre GL JS 6.14.0 instead of Leaflet ([ADR-092](decisions/0092-the-map-on-maplibre-gl-js.md), for 0.8.0) in 5.1, without `sewer.js` (25 modules); WebGL 2 in 11.2 NF1; the header and the footer 1.32
- 1.31 (2026-11-29): the release of Hydrograf 0.7.3 (Nogat's kit 1.4.0, ECO-099): the tags Obserwator `v3.3.2` and Hydrolog `v0.10.2` of Nogat's release set candidate-18 in 3.1.4 and 5.1; the current version v0.7.3; the header and the footer 1.31
- 1.30 (2026-11-28): the release of Hydrograf 0.7.2: Hydrolog's tag `v0.10.1` of Nogat's release set candidate-17 in 5.1, the current version v0.7.2; the header and the footer 1.30 (the footer said 1.28)
- 1.29 (2026-11-28): the release of Hydrograf 0.7.1: Obserwator's tag `v3.3.1` of Nogat's release set candidate-17 in 3.1.4 and 5.1, the current version v0.7.1; the header 1.29
- 1.28 (2026-11-25): the release of Hydrograf 0.7.0: the tags of Nogat's release set candidate-16, Obserwator `v3.3.0` and Hydrolog `v0.10.0` (range `>=0.10.0,<0.11`) with Kartograf's tag `v0.9.0`, in 3.1.4 and 5.1, the current version v0.7.0; the header 1.28 like this history (it said 1.26)
- 1.27 (2026-11-25): the charts of Nogat's kit instead of Chart.js ([ADR-090](decisions/0090-charts-on-the-nogat-kit.md)) in 2.1.3 and 5.1: zoom, readout and PNG
- 1.26 (2026-11-25): the base maps of Nogat's kit 1.3.0 ([ADR-089](decisions/0089-shared-base-maps-from-the-nogat-kit.md)) in 2.1.1 and 5.1: the catalogue's entries the deployment allows, the kit's grey OpenFreeMap with vendored glyphs, the choice kept in the browser, the regulamin template 1.1
- 1.25 (2026-11-25): the release state of Hydrograf 0.6.1: the tags Kartograf `v0.9.0` (range `>=0.9.0,<0.10`), Obserwator `v3.2.1` and Hydrolog `v0.9.1` in 3.1.4 and 5.1, the current version v0.6.1
- 1.24 (2026-11-24): the pins of Nogat's release set candidate-13: Kartograf `05052b3` (0.9.0.dev0, range `>=0.9.0.dev0,<0.10`), Obserwator `1ffe40d` (3.2.1) and Hydrolog `1b25a91` (0.9.1) in 3.1.4 and 5.1; `develop` 0.6.1.dev0; the header 1.24 like this history (it said 1.21)
- 1.23 (2026-11-22): the release state of Hydrograf 0.6.0: the tags Hydrolog `v0.9.0`, Obserwator `v3.1.0` and Kartograf `v0.8.2` with their ranges in 3.1.4 and 5.1, the current version v0.6.0; Lutz's and Snyder's L the longest flow path, Euler II from the PMAXTP depth–duration curve and the whole time steps in 2.1.3; the file name of the statistics in 2.1.4
- 1.22 (2026-11-22): the pins of Nogat's release set candidate-11: Hydrolog `64f6e21` (0.9.0.dev6) and Obserwator `4bf0ce3` (3.1.0.dev0), Kartograf the tag `v0.8.2`
- 1.21 (2026-11-21): the producers of the release round of 2026-11-21: Hydrolog `dbbbdb5` (0.9.0.dev5) and Obserwator `1a11df5` (3.1.0.dev0), Kartograf the tag `v0.8.2`; Hydrograf 0.5.0 to 0.5.2 pinned tags, 0.5.2 Kartograf `v0.8.2`, Obserwator `v3.0.1` and Hydrolog `v0.8.1` of Nogat's release set candidate-10; the equal-area slope of the longest flow path in 2.1.2; v0.5.2 the latest release
- 1.20 (2026-11-17): the current version: v0.5.0 released, 0.5.1.dev0 on `fix/0.5.1`
- 1.19 (2026-11-14): the producers follow the release set candidate-4 of Nogat: Kartograf `c9afdd3`, Obserwator `0394af7`, Hydrolog `9e2cb61`
- 1.18 (2026-11-14): audit against the code of 2026-11-14: the header version; the data sources (no GIOŚ/RZGW, no CORINE); the point selection of „Wybierz zlewnię”; the sewer import from a file only; `waterbody_mode` in the admin API, not the panel's form; the network of 0–30 points, nodes J/P and two kinds of subcatchment; the base layers and TERYT notes of 2.3; Kartograf 0.8.0.dev0; the vendored libraries, Nogat's kit 0.7.0 and the 26 + 5 JS modules in 5.1; public access in 7.2; the provider lines G, PS/PP/M/RK and SG in 7.3; the current version
- 1.17 (2026-11-13): the public service ([ADR-084](decisions/0084-public-service-terms-limit-and-statistics.md)): the page `regulamin.html`, the module `terms` instead of `diagnostics`, nginx without its own limit, the request limit, the logs, the daily totals and the form in 5.1
- 1.16 (2026-11-11): the network preview is in scope (2.1.7, [ADR-081](decisions/0081-network-preview-on-the-catchment-graph.md): `POST /api/delineate-network/preview`; the mode computes the characteristics on confirmation)
- 1.15 (2026-11-10): the network delineation at control points is in scope (2.1.7, [ADR-080](decisions/0080-network-delineation-at-control-points.md): `POST /api/delineate-network` and the hand-off of a network to Hydrolog); routing stays out (2.2.1)
- 1.14 (2026-11-10): Hydrolog follows the release set candidate-3 of Nogat (`b0ac85b`): `930915d`
- 1.13 (2026-11-10): the soil groups of the least permeable SoilGrids layer of 0-100 cm (3.1.5; [ADR-079](decisions/0079-soil-groups-from-the-least-permeable-layer.md))
- 1.12 (2026-11-10): the accumulation thresholds of 2026-11-05, the land cover categories of the code with no stored CN ([ADR-074](decisions/0074-land-cover-from-the-bdot10k-partition-and-its-attributes.md), [ADR-075](decisions/0075-cn-of-soil-cover-complexes.md), migration 006), the lawns of KUSK/KUKO in `inny` and the soil under the wetlands as group D ([ADR-078](decisions/0078-wetlands-are-soil-group-d-and-lawns-are-open-space.md))
- 1.11 (2026-11-10): the producers follow the release set candidate-2 of Nogat (`587c909`): Kartograf `d0990c8`, Obserwator `f9f4ee7`, Hydrolog `759d7ef`
- 1.10 (2026-11-05): Hydrolog moves to `1ffcd6b` of `develop` (the official inputs of tc); Hydrograf computes tc only with Hydrolog
- 1.9 (2026-11-04): Obserwator moves to `1ee5457` of the release set (3.0.0.dev0)
- 1.8 (2026-11-03): the producers follow the release set of Nogat (Kartograf `9deaa31`, Obserwator `ea158dc`, Hydrolog `2eb8bd0`); the package `imgwtools` becomes `obserwator`
- 1.7 (2026-11-03): the producer IMGWTools is named Obserwator (its v3.0.0); the pin `71bae77` and the package `imgwtools` stay until after v0.5.0
- 1.6 (2026-11-02): merge of `feature/visual-identity`: Nogat visual identity and the Archiwista shell ([ADR-065](decisions/0065-nogat-visual-identity-and-archiwista-shell.md)) in 2.1.1 (base layers OpenFreeMap, OSM GUGiK, ESRI), 2.1.2 (the panel „Zlewnia”) and the frontend stack (MapLibre GL, tokens, Bootstrap only in `/admin`, 24 modules, MZP overlay, the guide `instrukcja/`); Kartograf pinned at `eab8612` (`feature/archiwista-projects`)
- 1.5 (2026-10-25): Kartograf 0.8.0 and the head commits of the three producers ([ADR-060](decisions/0060-pin-producer-heads-by-commit.md), [ADR-061](decisions/0061-kartograf-data-output.md)); the HSG source is SoilGrids (ISRIC), not PIG, and its preprocessing is the clip and warp of the HSG raster of Poland
- 1.4 (2026-10-25): the versions of Hydrolog and IMGWTools follow their pins by commit ([ADR-060](decisions/0060-pin-producer-heads-by-commit.md))
- 1.3 (2026-10-25): translated to English (DEV-2.1); the content is unchanged
- 1.2 (2026-03-25): last content update

---

*This document defines the scope of the MVP project. Every change requires a formal change management process and an update of this document.*
