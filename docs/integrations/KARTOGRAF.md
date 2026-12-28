# Kartograf integration

**Version:** 7.21
**Date:** 2026-12-24
**Status:** Active (Kartograf 0.19.0, pinned tag `v0.19.0`; [ADR-061](../decisions/0061-kartograf-data-output.md), [ADR-066](../decisions/0066-kartograf-store-shared-with-archiwista.md), [ADR-067](../decisions/0067-archiwista-sets-as-the-only-kartograf-input.md), [ADR-095](../decisions/0095-a-project-store-without-root-is-this-hosts-store.md))

---

## 1. Overview

Hydrograf uses [Kartograf](https://github.com/Daldek/Kartograf) to download spatial data from
Polish and European sources and to do the arithmetic of the map sheet codes (*godła*). Kartograf
is a library dependency used through its public API. Hydrograf 0.16.1 and 0.16.2 pin its tag `v0.19.0`
(0.19.0), with the range `>=0.19.0,<0.20`; Hydrograf 0.16.0 pinned `v0.18.0`, with `>=0.18.0,<0.19`; Hydrograf 0.15.0 pinned `v0.17.0`, with `>=0.17.0,<0.18`; Hydrograf 0.13.1 pinned `v0.16.1`, with `>=0.16.0,<0.17`; Hydrograf 0.13.0 pinned `v0.16.0` within the same range; Hydrograf 0.12.0 pinned `v0.15.0`, with `>=0.15.0,<0.16`; Hydrograf 0.11.0 pinned `v0.14.1` (commit `b965b8e`),
with `>=0.14.1,<0.15`. Hydrograf 0.10.0 pins the tag
`v0.14.0` (0.14.0, commit `cc95765`, Nogat's release set v0.11.0), with the range `>=0.14.0,<0.15`
(REL-5.2, REL-5.6); Hydrograf 0.9.0 pinned `v0.13.0`, with `>=0.13.0,<0.14`. Hydrograf 0.8.2 to 0.8.4 pinned its tag
`v0.12.0` (0.12.0, commit `6445d9b`, Nogat's release set candidate-22 of the release round v0.8.0 of
2026-12-11, kept by candidate-23 and by v0.9.0 of 2026-12-13; during the patch 0.8.2 the tag `v0.11.0`), with the range `>=0.10.0,<0.13` (was `>=0.10.0,<0.11`;
REL-5.2, REL-5.6). Kartograf 0.11.0 outlines the footprint of a unit file by its unit's boundary
and changes the cache of `file_footprint` (a breaking change for its callers); 0.12.0 adds the group
`sea` (EMODnet's bathymetry and coastline), the state territories of Estonia, Finland, Lithuania,
Latvia and Slovakia, moves `FILE_SUFFIX` to `kartograf.sources.descriptor` and fixes a parallel
download on macOS. Hydrograf calls neither `file_footprint` nor `FILE_SUFFIX`, and the functions it
calls keep their signatures: its code does not change, and its suite passed against `v0.11.0`
(CI run 48783297083) and ran against `v0.12.0`.
Hydrograf 0.8.1 pinned its tag
`v0.10.1` (0.10.1, Nogat's release set candidate-20 of the release round of 2026-12-03), with the range
`>=0.10.0,<0.11`. Kartograf 0.10.1 changes only its GUI (the terms at
`terms.html`, Nogat's kit 1.4.2, the start page's Open Graph tags), so the calls of Hydrograf do
not change. Hydrograf 0.8.0 pinned its tag `v0.10.0` (0.10.0, Nogat's release set candidate-19 of
the release round of 2026-12-01). Kartograf 0.10.0 adds its GUI (`gui serve`), the read-only
`kartograf server`, `script generate`, `commands parse` and `commands format`, writes the provider
lines G, SG and Z into the sidecars' `license.attribution` and into the `ATTRIBUTION.txt` of a plain
write (`-o DIR`) and cites CAMELS-PL in full; the functions Hydrograf calls keep their signatures,
Hydrograf writes into the store (`root=`), never a plain write, and writes its own G and SG lines
(`core/attribution.py`), so nothing it does changes. Hydrograf 0.6.1 to 0.7.3 pinned its tag
`v0.9.0` (0.9.0, the release round of 2026-11-24, kept by Nogat's release sets candidate-16 to candidate-18; during the round of 0.6.1 the commit `05052b3` of
`develop`, 0.9.0.dev0, Nogat's release set candidate-13, within `>=0.9.0.dev0,<0.10`), with the range
`>=0.9.0,<0.10` (REL-5.6). Kartograf 0.9.0 adds
CAMELS-PL and ZIP members read by range requests; the functions Hydrograf calls are unchanged.
Hydrograf 0.6.0 pinned its tag `v0.8.2` (the
release set of the release round of 2026-11-21;
pinned since Hydrograf 0.5.2, then of Nogat's release set candidate-10; 0.5.0 pinned `v0.8.0` and
0.5.1 `v0.8.1`, before them the commits of `develop` of the candidates, the last `e14bc78` of
candidate-5), with the range `>=0.8.0,<0.9` (REL-5.3, REL-5.6, [ADR-060](../decisions/0060-pin-producer-heads-by-commit.md), [ADR-061](../decisions/0061-kartograf-data-output.md)).

What Hydrograf takes from it:

| Data | Source | Used by |
|---|---|---|
| NMT (DEM), 5 m (or 1 m), EVRF2007, ESRI ASCII Grid | GUGiK OpenData | bootstrap step 2, `download_dem`, `prepare_area`, `analyze_watershed --download` |
| BDOT10k: one GeoPackage package per county (*powiat*), every layer | GUGiK | bootstrap steps 3 and 4, `download_landcover`, `prepare_area`, the CN calculation |
| HSG raster (hydrologic soil groups): Kartograf classifies the USDA texture of the SoilGrids clay, sand and silt rasters of the five layers of 0-100 cm and gives each cell the group of its least permeable layer (`soil.hsg_depth_rule`, [ADR-079](../decisions/0079-soil-groups-from-the-least-permeable-layer.md); `topsoil`: the 0-5 cm layer) | ISRIC SoilGrids | bootstrap step 5, the CN calculation |
| CORINE Land Cover (raster, 44 classes) | Copernicus | only `download_landcover --provider corine`; nothing in the pipeline reads it |
| Sheet codes and their frames | the PL-1992 sheet system | `utils/sheet_lookup.py`, bootstrap, `download_dem` |

### 1.1 What Kartograf does

- Parses map sheet codes of the 1992 and 2000 systems and finds the sheets that cover a bbox or a
  geometry file (`SheetParser`, `find_sheets_for_bbox`, `find_sheets_for_geometry`).
- Downloads the NMT and NMPT from GUGiK OpenData by sheet code, with the choice of the flight
  (campaign), and orthophotos; expands a coarse sheet code into the 1:10000 sheets (in Kartograf's
  labels) it consists of.
- Downloads land cover: BDOT10k per county and CORINE.
- Downloads SoilGrids and computes the HSG raster (`download_landcover`, `calculate_hsg`).
- Writes everything either into a **store** (versions, a marker, a sidecar per file, hard-linked
  standard paths) or as **plain files** into a directory, the two targets of the data output
  convention (ECO-051, DEV §19).
- Retries transport failures, caches the answers of the GUGiK sheet index in a SQLite metadata cache
  and reports every failure as a `KartografError` with a code of the Nogat error registry and a hint.

Hydrograf does not call the NMPT, the orthophoto or the WCS download by bbox (`download_bbox`,
see §7.4).

### 1.2 Why the integration

| Problem | Solution |
|---|---|
| Manual download of the NMT from Geoportal | Automatic download by Kartograf |
| The user has to know the sheet codes | Coordinates (point + buffer, bbox, boundary file) to sheet codes |
| Many sheets for a large watershed | The neighbouring sheets are downloaded together |
| Inconsistent formats | One format: AAIGrid (`.asc`) for the DEM, GeoPackage for BDOT10k |
| No CN data for hydrographs | BDOT10k land cover and SoilGrids HSG |
| A re-run downloads everything again | A store: a local version is used without a request |
| Buildings disturb the flow directions | Building raising ([ADR-033](../DECISIONS.md#adr-033-podniesienie-budynkow-w-nmt-building-raising), §13) |

---

## 2. Architecture

```
operator / admin panel
    │  bbox (WGS84), sheet codes or a boundary file
    ▼
scripts/bootstrap.py   (9 steps; steps 2-5 use Kartograf)
    │
    ├─ step 2  scripts/download_dem.py ........ GugikProvider + DownloadManager(provider, root=)
    ├─ step 3  utils/kartograf_store.py ....... download_landcover(product="bdot10k", root=)
    │          (the hydro layers of the counties of the mosaic, for stream burning)
    ├─ step 4  utils/kartograf_store.py ....... the same packages, imported into land_cover
    └─ step 5  calculate_hsg(root=, bbox=Poland, depth_rule="least-permeable")
                          │
                          ▼
        Kartograf store  <cache_dir>/kartograf/            metadata cache  <cache_dir>/kartograf_meta.db
          nmt/  landcover/  hsg/  soil/
                          │
    step 3: VRT mosaic of the sheet paths of step 2 ──► process_dem.py ──► PostGIS
            (stream_network, stream_catchments)
    step 4: import_landcover.py (county packages) ──► land_cover
    step 5: clip + warp + polygonize the HSG raster ──► soil_hsg

core/cn_calculator.py (CN on demand, `analyze_watershed`):
    calculate_hsg(output_dir=<temporary directory>)  ──► a plain file, nothing stays
    download_landcover(...)                          ──► the store, the same packages as bootstrap
```

These are the downloads into the private store; with `HYDROGRAF_KARTOGRAF_ROOT` set they refuse. A
run from a closed set of an Archiwista project (`--project`, `--set`) downloads nothing: steps 2 to
5 take the pinned files (§3.7, §4.5).

---

## 3. The store of the pipeline

### 3.1 Two targets (ADR-061)

Kartograf writes either into a store (`root`) or as plain files (`output_dir`); a call that names
neither would write the default store in the data directory of the user, so **every script of
Hydrograf passes `root=` or `output_dir=` and `cache=` explicitly** and none relies on
`KARTOGRAF_ROOT` or on the default store. The decision per call site:

| Call site | Target | Reason |
|---|---|---|
| NMT sheets (`download_dem.download_sheets`: bootstrap step 2, `analyze_watershed --download`, `prepare_area`, the `download_dem` script) | store, `DownloadManager(provider, root=)` | a re-run skips the local sheets; the newest flight is used also when it is partial (border and coast sheets); the standard path is stable |
| BDOT10k packages (bootstrap steps 3 and 4, `prepare_area`, the land cover of the CN calculation, the `download_landcover` script) | store, `download_landcover(product="bdot10k", root=)` | a county is 100 MB or more and is reused by the pipeline and by the CN calculation |
| HSG raster of Poland (bootstrap step 5) | store, `calculate_hsg(root=, bbox=, depth_rule="least-permeable")` (`soil.hsg_depth_rule`, [ADR-079](../decisions/0079-soil-groups-from-the-least-permeable-layer.md); `topsoil`: `depth="0-5cm"`) | fetched once, `reused` after |
| HSG raster of one analysis (`core.cn_calculator.soil_groups`) | plain files, `calculate_hsg(output_dir=<temporary directory>, depth_rule="least-permeable", cache=False)` | used once; the inputs go to Kartograf's staging directory and nothing stays |
| `prepare_area` | its own store `<output-dir>/kartograf` | a stand-alone script with a working directory |

The store of the pipeline is `<cache_dir>/kartograf` (`paths.cache_dir`, default `cache/`;
`bootstrap --cache-dir`). The store that `HYDROGRAF_KARTOGRAF_ROOT` names, shared with Archiwista,
is only read, through a set (§3.7, [ADR-067](../decisions/0067-archiwista-sets-as-the-only-kartograf-input.md)); the call sites above refuse while it is set. A store is
a directory of its own: Kartograf refuses a root that holds other
files (`conflict`, reason `not_empty`) and a root that has the layout of a store and no marker
(`store_unavailable`, hint `kartograf store init --root DIR`). A new or empty directory becomes a
store: Kartograf writes the marker on the first write.

A plain directory would leave out a sheet that has no full flight, would take an older full flight
for a sheet whose newest flight is partial, and would refuse a second run (`conflict`,
`output_exists`); that is why the NMT and the BDOT10k go to the store ([ADR-061](../decisions/0061-kartograf-data-output.md)).

### 3.2 Layout

Measured on the pinned Kartograf with the offline stubs of the tests:

```
<cache_dir>/kartograf/
├── kartograf-store.json                       marker: schema kartograf-store/1, tool, created_at, producer_version
├── nmt/pl_1992_5m_evrf2007/
│   ├── N-34/131/C/c/2/1/N-34-131-C-c-2-1.asc            standard path: a hard link to the newest flight
│   ├── N-34/131/C/c/2/1/N-34-131-C-c-2-1.asc.meta.json  its sidecar
│   ├── full_sheet/N-34/131/C/c/2/1/…                    link to the newest FULL flight (absent without one)
│   └── versions/N-34/131/C/c/2/1/2022-05-10_83233_0a7ed810/N-34-131-C-c-2-1.asc  (+ .meta.json)
├── landcover/pl_bdot10k_gpkg/
│   ├── teryt/1465.gpkg                                  the package of a county (+ .meta.json)
│   └── versions/teryt/2026-10-25_c7dda0dc/1465.gpkg     (+ .meta.json)
├── hsg/global_soilgrids_0-100cm_least-permeable_mean/   (soil.hsg_depth_rule topsoil: hsg/global_soilgrids_0-5cm_mean/)
│   ├── bbox/<minx>_<miny>_<maxx>_<maxy>.tif             the HSG raster of a bbox (+ .meta.json)
│   └── versions/bbox/2.0_c12e8726/…
└── soil/global_soilgrids_{clay,sand,silt}_{0-5cm,5-15cm,15-30cm,30-60cm,60-100cm}_mean/
    └── bbox/…  and  versions/bbox/…                     the SoilGrids inputs of the HSG raster
<cache_dir>/kartograf_meta.db  (+ -wal, -shm)  the metadata cache, beside the store
```

`nmt/pl_<system>_<resolution>_evrf2007/<hierarchy>/<sheet>.asc`: the hierarchy is the sheet code
split at the dashes without the last component (`N-34-131-C-c-2-1` is
`N-34/131/C/c/2/1/N-34-131-C-c-2-1.asc`). The 1 m DEM is `pl_1992_1m_evrf2007`. The last directory
of the hierarchy is the sheet of Kartograf's label `1:10000`, which is officially 1:5000 (§6).

### 3.3 Versions and sidecars

Every file is a **version** under `versions/` with a sidecar `<file>.meta.json` (schema
`kartograf-meta/1`); the standard path and the `full_sheet/` link are hard links to it, so the names
of one flight share one inode. The sidecar holds, among others: `dataset`
(`pl.gugik.nmt_5m`, `pl.gugik.bdot10k`, `global.isric.soilgrids`), `provider`, `horizontal_crs`,
`request`, `license`, `downloaded_at`, `kartograf_version`, `sha256`, `size_bytes` and `extra`:

- NMT: `extra.source` (the OpenData URL, the index layer, `acquisition_date`, `full_sheet`, ...),
  `extra.campaign` (`id`, `date`), `extra.version.label` (`<date>_<campaign>`), `extra.link`
  (`hardlink`) and `extra.link_target`.
- BDOT10k: `extra.source` (URL, `teryt`, `format`), `extra.http` and `extra.version.label`, which is
  the download date (BDOT10k publishes no version of its data).
- HSG: `extra.derived == "hsg"`, `depth`, `stat`, `classes` (`1=A, 2=B, 3=C, 4=D`), the
  `source_files` with their `sha256` and `extra.version.label` (the SoilGrids edition); a raster
  of the rule `least-permeable` has `depth` `0-100cm`, `depth_rule`, `depths` (the five layers),
  `ksat` and the `depth` of every source file.

A version is written once; a second run answers `local` and transfers nothing, `force=True`
(`update="force"` in 0.14; `--force`) fetches again and answers `unchanged` when the content is the same or writes a
new version. Hydrograf uses no other update mode: it does not fetch newer flights
(`update="upgrade"`).

**A store needs hard links.** The cache directory cannot be on FAT, exFAT or SMB. Copy the tree only
with the hard links preserved (`rsync -aH`, `cp -a`): a copy without them splits a standard path and
its version into independent files, which doubles the space.

### 3.4 Metadata cache

`<cache_dir>/kartograf_meta.db` (SQLite WAL) keeps the answers of the GUGiK sheet index and of the
county register, with a TTL of 7 days (the default of `MetadataCache`). It must be on a local disk,
never on a network share, and it stays **beside** the store, not in it: the store would refuse a
foreign file. The directory must exist: `download_dem` does not create it and raises
`NmtDownloadError` before any download (`open_metadata_cache` in `utils/kartograf_store.py` creates
it). A cache that SQLite disables (`on_disabled`) is an error of the NMT download, not a silent
degradation.

### 3.5 Cleaning

`python -m scripts.clean --include-cache` (and the `cache` target of the admin panel) removes the
large products of the store that Kartograf fetches again, `nmt/` and `landcover/`, with
`kartograf_meta.db*`, and keeps `hsg/`, `soil/` and the marker (small, Poland-wide, reusable), so
what is left is still a valid store. It also removes the directories of the 0.7.0 layout (§3.6). A
shared store (§3.7) stays whole: the clean removes only `kartograf_meta.db*` and the 0.7.0
directories of the cache.

### 3.6 No migration from the 0.7.0 layout

Kartograf 0.7.0 wrote `cache/nmt/pl_<system>_<res>_evrf2007/` (+ `kampanie/`),
`cache/bdot10k/bdot10k_teryt_<code>.gpkg` and `cache/soil_hsg/hsg_poland.tif`. The heads are
unreleased and there is no data migration: Hydrograf does not read these directories, the first run
downloads into `cache/kartograf/`, and the cache clean removes the old directories whole ([ADR-061](../decisions/0061-kartograf-data-output.md),
erratum of 2026-10-25). Data of the 0.6.1 layout (`nmt_1m/`, `nmt_5m/`) was not reusable even in
0.7.0.

### 3.7 A store shared with Archiwista, read through sets (ADR-066, ADR-067)

`HYDROGRAF_KARTOGRAF_ROOT` names a Kartograf store outside the cache directory that Archiwista
alone writes (since 2026-11-02; for example `/srv/data/kartograf`, the store of an Archiwista
instance). Hydrograf reads it only through a closed set of
an Archiwista project (`bootstrap --project PATH --set NAME`, §4.5); the metadata cache stays in
`<cache_dir>` (one per producer). The staging stack (`docker-compose.staging.yml`) mounts the
store that `HYDROGRAF_KARTOGRAF_STORE` names read-only at `/kartograf` in the API container, the
bootstrap included; mounting the store and the project's directory read-only at their host paths
is a later step.

- **Writers:** Archiwista only (its download jobs). While the variable is set,
  every download of Hydrograf refuses with `forbidden`, reason `shared_store_read_only`
  (`refuse_shared_store`, §4.1): `download_bdot10k`, `download_sheets`, `fetch_landcover` and
  steps 2 and 5 of the bootstrap's private path, so `download_dem`, `download_landcover`,
  `prepare_area`, `analyze_watershed --download` and the CN fallback refuse too; the admin panel's
  `POST /api/admin/bootstrap/start` answers `403` before it starts a process. Unset or empty, the
  private store `<cache_dir>/kartograf` downloads as before.
- **Input:** every Kartograf input of the bootstrap is a pin of the set, read whole and checked by
  size and SHA-256 before step 1; what the run needs (the sheets of the project's area, the
  counties of the mosaic, an HSG raster that covers the mosaic) must be pinned, one version per
  unit; a missing or changed input stops the run with a registry code and a hint naming the
  Archiwista action ([ADR-067](../decisions/0067-archiwista-sets-as-the-only-kartograf-input.md), decision 9).
- **Permissions:** POSIX ACL set by the owner of the store, read only for UID 999 ([ADR-067](../decisions/0067-archiwista-sets-as-the-only-kartograf-input.md), narrowed
  from the `rwX` of [ADR-066](../decisions/0066-kartograf-store-shared-with-archiwista.md)):
  `setfacl -R -m u:999:rX <dir>` and `setfacl -R -d -m u:999:rX,u:<writer>:rwX <dir>`
  (`<writer>`: the account that runs Archiwista), on the store and on the project's directory. The
  default entries keep the files that Archiwista writes
  under its umask 077 readable for the container. The parent directories stay as they are: a bind
  mount does not look them up.
- **No concurrency rule:** with one writer there is nothing to coordinate. A closed set does not
  change, its version paths never change, and the run checks every pin at its start, so Archiwista
  may download while a bootstrap runs.
- **Limit:** two writers of Kartograf, `_unpack_checked_layers` (the RCN transaction prices) and
  `_fetch_features` (WFS cut-outs), move a file from the system temporary directory with its mode,
  which narrows the ACL mask so that UID 999 cannot read it. Neither product is an input of
  Hydrograf; the BDOT10k packages, the NMT sheets, the SoilGrids inputs and the HSG raster are
  readable ([ADR-066](../decisions/0066-kartograf-store-shared-with-archiwista.md), erratum of fact 4).

**A store without `root`** ([ADR-095](../decisions/0095-a-project-store-without-root-is-this-hosts-store.md); Nogat DEV-18.7, Archiwista's ADR-066). A project's
Kartograf store may name no `root`; it is then this host's Kartograf store, so the project
survives a move of the storage (`host_store_root`, §4.1): `HYDROGRAF_KARTOGRAF_ROOT` when it is
set, else the root Kartograf itself resolves, `kartograf.store_root()` of DEV-19.2:
`KARTOGRAF_ROOT`, `root` of `[kartograf]` in `nogat.toml` (the file of `NOGAT_CONFIG`, else
`~/.config/nogat/nogat.toml`), else `<data_dir>/kartograf` with `data_dir` of `[nogat]`, the place
DEV-18.7 gives the store in a deployment, mounted at the same absolute path on every host. Archiwista
reads a producer's default root through the same accessor. The checks above do not change: a
marked store, the same directory as `HYDROGRAF_KARTOGRAF_ROOT` when that is set, every pin read
whole. This host's store that is not there is `store_unavailable` (reason `store_missing`, exit 8)
with the root and `details.setting`, the setting that gave it. `KARTOGRAF_ROOT` counts only here:
the downloads and the private store ignore it ([ADR-066](../decisions/0066-kartograf-store-shared-with-archiwista.md), option B). A root written in the file,
absolute or relative to the project, is read as before, and a project without a Kartograf store
stays refused. A container needs `NOGAT_CONFIG` (`docker-compose.yml` mounts the host's file at
`/config/nogat.toml`) and `data_dir` mounted read-only at its host path, which the compose files do
not do yet ([`docs/USAGE.md`](../USAGE.md), One-off scripts in the image).

---

## 4. Components

### 4.1 `utils/kartograf_store.py`

Where Kartograf writes and how its answers are read. It builds paths without importing Kartograf, so
a script that needs only a path does not load it.

| Name | Meaning |
|---|---|
| `store_dir(cache_dir)` | the store that the pipeline reads: the one `HYDROGRAF_KARTOGRAF_ROOT` names, else `<cache_dir>/kartograf` (the readers: the sheet listing of `analyze_watershed`, the cache clean) |
| `shared_store_root()` | the shared store of `HYDROGRAF_KARTOGRAF_ROOT`, or `None` for the private store |
| `host_store_root()` | this host's Kartograf store and the setting that names it, for a project store without `root` ([ADR-095](../decisions/0095-a-project-store-without-root-is-this-hosts-store.md)): `HYDROGRAF_KARTOGRAF_ROOT`, else `kartograf.store_root()` (`KARTOGRAF_ROOT`, `[kartograf] root` of `nogat.toml`, `<data_dir>/kartograf`) |
| `refuse_shared_store()` | raises `forbidden` (reason `shared_store_read_only`) while `HYDROGRAF_KARTOGRAF_ROOT` is set: every download calls it first ([ADR-067](../decisions/0067-archiwista-sets-as-the-only-kartograf-input.md)) |
| `private_store_dir(cache_dir)` | the store a download writes into, `<cache_dir>/kartograf`; calls `refuse_shared_store()` first |
| `metadata_cache_path(cache_dir)` | `<cache_dir>/kartograf_meta.db` |
| `open_metadata_cache(cache_dir)` | opens the `MetadataCache` (creates the directory; logs when SQLite disables it) |
| `SHEET_SYSTEM = "1992"` | the sheet grid of Hydrograf, PL-1992 (EPSG:2180); the find functions of Kartograf require it |
| `HSG_DEPTH_RULES`, `DEFAULT_HSG_DEPTH_RULE` | the rules of `soil.hsg_depth_rule` ([ADR-079](../decisions/0079-soil-groups-from-the-least-permeable-layer.md)): each an `HsgLayers` with the arguments of `calculate_hsg` (`depth` or `depth_rule`, the other `None`) and the store segment of its raster; `least-permeable` (the default) `depth_rule="least-permeable"`, `hsg/global_soilgrids_0-100cm_least-permeable_mean`; `topsoil` `depth="0-5cm"`, `hsg/global_soilgrids_0-5cm_mean`. `HsgLayers.command(box)` is the `kartograf soil hsg` command of the raster over a box (EPSG:2180, rounded outwards to whole metres) |
| `describe_error(error)` | the text of a failure for a log line: `<message> [<code>] <hint>` for a `KartografError` and for a `HydrografError` |
| `download_bdot10k(cache_dir, teryt=, bbox=)` | the packages of one county or of every county that a bbox intersects, in the private store, as `{teryt: path}`; a failed county is logged and left out; an area without counties gives `{}`; refuses while a shared store is set |

### 4.2 `utils/sheet_lookup.py`

Converts a point and a buffer into sheet codes. Since [ADR-057](../DECISIONS.md#adr-057-pozyskiwanie-danych-wylacznie-przez-kartograf) Hydrograf does not reimplement the
sheet arithmetic: the module is a thin wrapper over `kartograf.find_sheets_for_bbox()` (WGS84 to
EPSG:2180 with `transform_wgs84_to_pl1992()`, a `kartograf.BBox`, the call). It replaced the removed
`utils/sheet_finder.py`, which split a 1:25000 sheet into 1:10000 sheets with a 2 x 4 grid instead of
the nested 2 x 2 of GUGiK and returned wrong codes.

| Function | Meaning |
|---|---|
| `point_buffer_bbox(lat, lon, buffer_km)` | the square of `buffer_km` around the point, as a `BBox` in EPSG:2180; the land cover downloads use it too |
| `sheets_for_point_buffer(lat, lon, buffer_km, scale="1:10000")` | the sorted sheet codes that cover the square |

```python
from utils.sheet_lookup import sheets_for_point_buffer

sheets = sheets_for_point_buffer(52.23, 21.01, buffer_km=5)
# -> ["N-34-131-C-c-1-4", "N-34-131-C-c-2-1", "N-34-131-C-c-2-2", ...]
```

### 4.3 `scripts/download_dem.py`

Downloads the NMT into the store. `download_sheets(sheets, root, metadata_cache_path,
skip_existing=True, resolution="5m")` builds `GugikProvider(vertical_crs="EVRF2007",
resolution=..., cache=...)` and `DownloadManager(provider, root=root)`, calls
`download_sheets(sheets, update=None | "force")` and returns an `NmtDownloadReport`: `paths` (the
standard path of each sheet, new or already local), `no_coverage` and `unverified`.
`download_for_point` and `download_for_geometry` find the sheets first. `download_sheets` refuses
while `HYDROGRAF_KARTOGRAF_ROOT` is set (`forbidden`, `shared_store_read_only`; [ADR-067](../decisions/0067-archiwista-sets-as-the-only-kartograf-input.md)).

```bash
cd backend
python -m scripts.download_dem --latitude 52.23 --longitude 21.01 --buffer-km 5 \
    --root ../cache/kartograf --metadata-cache-file ../cache/kartograf_meta.db
python -m scripts.download_dem --sheet N-34-131-C-c-2-1,N-34-131-C-c-2-2 \
    --root ../cache/kartograf --metadata-cache-file ../cache/kartograf_meta.db
python -m scripts.download_dem --geometry ../data/boundary.gpkg \
    --root ../cache/kartograf --metadata-cache-file ../cache/kartograf_meta.db
```

| Option | Meaning | Default |
|---|---|---|
| `--latitude`, `--longitude`, `--buffer-km` | the centre (WGS84) and the buffer radius in km | buffer 5 |
| `--sheet` | sheet codes to download | - |
| `--geometry`, `--layer` | an SHP/GPKG file to select the sheets, and a GPKG layer | first layer |
| `--root` | the Kartograf store | `../cache/kartograf` |
| `--metadata-cache-file` | the SQLite metadata cache (local disk, outside `--root`) | required to download |
| `--scale` | the sheet scale in Kartograf's labels (`1:10000`, `1:25000`, `1:50000`, `1:100000`, §6) | `1:10000` |
| `--force` | fetch again although a version is local | off |
| `--check` | show the plan, download nothing | off |

The format is always ASC (ESRI ASCII Grid, OpenData); there is no `--format`.

### 4.4 `scripts/download_landcover.py`

`fetch_landcover(root, provider="bdot10k", teryt=, godlo=, lat=, lon=, buffer_km=, year=2018,
skip_existing=True, metadata_cache_path=)` calls `kartograf.download_landcover(product=..., root=...)`
with a `teryt`, a `sheet` or the `bbox` of the square around a point, and returns a
`LandCoverReport` (`files`, `failed`, `ok`). A bbox gets every county it intersects; the file of a
county is `landcover/pl_bdot10k_gpkg/teryt/<teryt>.gpkg`. `merge_hydro_gpkgs()` merges the hydro
layers of several packages (§12). `fetch_landcover` refuses while `HYDROGRAF_KARTOGRAF_ROOT` is set
([ADR-067](../decisions/0067-archiwista-sets-as-the-only-kartograf-input.md)).

```bash
python -m scripts.download_landcover --latitude 52.23 --longitude 21.01 --buffer-km 5 --root ../cache/kartograf
python -m scripts.download_landcover --teryt 1465 --root ../cache/kartograf
python -m scripts.download_landcover --latitude 52.23 --longitude 21.01 --provider corine --year 2018
```

| Option | Meaning | Default |
|---|---|---|
| `--teryt` / `--sheet` / `--latitude` + `--longitude` | the area: a 4-digit county code, a sheet code or a point | one is required |
| `--buffer-km` | the buffer radius in km | 5 |
| `--provider`, `-p` | `bdot10k` or `corine` | `bdot10k` |
| `--year` | the CORINE reference year (1990, 2000, 2006, 2012, 2018) | 2018 |
| `--root` | the Kartograf store | `../cache/kartograf` |
| `--metadata-cache-file` | the SQLite metadata cache | none |
| `--force` | fetch again although a version is local | off |
| `--check` | show the plan, download nothing | off |

The exit code is 10 when some of the counties failed and 11 when all did.

### 4.5 `scripts/bootstrap.py`

The orchestrator of the whole preprocessing (9 steps: infrastructure, NMT, DEM processing, land
cover, HSG, depressions, MVT tiles, overlays, server). Steps 1-3 are critical, steps
4-10 are optional and the pipeline continues when one fails.

| Step | Kartograf | On failure |
|---|---|---|
| area | `SheetParser(code).get_bbox()` for `--sheet`; `find_sheets_for_bbox(bbox, scale, sheet_system="1992")` for `--bbox`; `find_sheets_for_geometry` for an SHP/GPKG `--geometry`, the bbox of the geometry for other formats; all three refused while `HYDROGRAF_KARTOGRAF_ROOT` is set | an invalid bbox or sheet code is a CLI error (exit 2); a shared store: `forbidden`, exit 12 |
| 2 NMT | `download_sheets(sheets, private_store_dir(cache_dir), <cache>/kartograf_meta.db, resolution=--resolution)` | the step fails, the exit code is that of the cause (5) |
| 3 DEM | the VRT mosaic is built **from the paths that step 2 returned** (never from a directory scan: the store keeps every version under `versions/`); then `download_bdot10k` for the extent of the mosaic and `merge_hydro_gpkgs` for stream burning | a failed hydro download only logs a warning: no burning |
| 4 land cover | `download_bdot10k(cache_dir, bbox=mosaic)`: the packages that step 3 stored are local and are not requested again; each is imported by `import_landcover` | the step fails, `describe_error` gives the code and the hint; the pipeline continues |
| 5 HSG | `calculate_hsg(root=, bbox=<Poland>, depth_rule="least-permeable", cache=)` into the private store (the arguments of `soil.hsg_depth_rule`, [ADR-079](../decisions/0079-soil-groups-from-the-least-permeable-layer.md); `topsoil`: `depth="0-5cm"`): the raster of Poland is a version of the store; then clip to the mosaic, warp to EPSG:2180 at 250 m, nearest-neighbour fill, polygonize, make the soil under the wetlands (`OT_OIMK_A`) of the BDOT10k packages of step 4 group D ([ADR-078](../decisions/0078-wetlands-are-soil-group-d-and-lawns-are-open-space.md)) and import into `soil_hsg` (a DELETE limited to the bbox first) | a `KartografError` ends the step as "skipped" with its code; any other error fails it; the pipeline continues |
| set: before step 1 | `--project`, `--set`: the checks of `utils/kartograf_set.set_inputs` (below) | a refusal of [ADR-067](../decisions/0067-archiwista-sets-as-the-only-kartograf-input.md): the error document as the last line of standard error, the registry's exit code |
| set: 2 NMT | nothing is downloaded: every pinned sheet of `nmt/pl_1992_<--resolution>_evrf2007/versions/`, by its version path; reports `N/N arkuszy z zestawu` | - |
| set: 3 DEM | the mosaic of the pinned sheets; the streams of the pinned BDOT10k packages for burning | as above |
| set: 4 land cover | the pinned BDOT10k packages, imported by `import_landcover` | as above |
| set: 5 HSG | the pinned HSG raster of the rule, clipped to the mosaic and processed as above | as above |

When one of steps 1-3 failed the exit code is that of its cause. Whether a failed step 5 should stop the
bootstrap and whether the HSG fallback "B" is right are open ([BACKLOG](../BACKLOG.md)).

**Bootstrap from a set ([ADR-067](../decisions/0067-archiwista-sets-as-the-only-kartograf-input.md)).** `python -m scripts.bootstrap --project PATH --set NAME`
(`PATH` is the project's directory or its `archiwista-project.json`) takes every Kartograf input
from a closed set of an Archiwista project; `--check` stops after the checks and prints the
project, the set's state, the area's SHA-256, `pins_sha256`, the store, the pins and steps 2 to 5.
Steps 6 to 9 do not change. Two modules read the set:

| Module | Contents |
|---|---|
| `utils/archiwista_project.py` | the reader of `archiwista-project/1`: `read_project` (the directory or the file; a store's `root` may be absent or null, [ADR-095](../decisions/0095-a-project-store-without-root-is-this-hosts-store.md)), `read_set` (a closed set by its name, NFC, trimmed, case-folded; `state` absent or `closed`), `pins_digest` (`pins_sha256`: SHA-256 of the sorted lines `<producer>\t<version>\t<sha256>\n`), `project_area` (the area file with its SHA-256), `kartograf_root` (the project's store, absolute or relative to the project, or without `root` this host's store of `host_store_root`; Kartograf's `store_state` must be `marked`, and the same directory as `HYDROGRAF_KARTOGRAF_ROOT` when that is set), `verify_pins` (every pin read whole, size and SHA-256) |
| `utils/kartograf_set.py` | `set_inputs(...) -> SetInputs`: the pins by product (the segment of the version: NMT, BDOT10k, HSG of `soil.hsg_depth_rule`; other Kartograf pins, an HSG raster of the other rule too, verified, not used; pins of other producers not read), one version per unit (the file's stem); the requirements: the sheets of the area (`find_sheets_for_geometry(<area>, "1:10000", sheet_system="1992")`) among the NMT pins, the counties that `Bdot10kProvider(cache=).teryts_for_area` names for the box of the pinned sheets' frames (`SheetParser`) among the BDOT10k pins, exactly one HSG pin of the rule's segment whose requested box (`read_sidecar(...).request`, `transform_bbox` to EPSG:2180) covers the mosaic, else `set_hsg_missing` with the segment and the `kartograf soil hsg` command over the box of the mosaic ([ADR-079](../decisions/0079-soil-groups-from-the-least-permeable-layer.md)); `SetInputs.identity()`, what the log line `Bootstrap from a set: {json}` and `<output>/bootstrap_set.json` (`hydrograf-bootstrap-set/1`) record |

### 4.6 `scripts/prepare_area.py`

A pipeline for one area (point + buffer): NMT download, VRT mosaic, optional BDOT10k hydro for burning
(`--hydro`), `process_dem`, optional land cover (`--landcover`). Its store is
`<output-dir>/kartograf` with `--output-dir` defaulting to `../data/nmt` (a temporary directory with
`--no-keep-downloads`), and its metadata cache is `<output-dir>/kartograf_meta.db`. It uses
`utils.nmt_coverage.sheets_bbox_2180` (Kartograf's `SheetParser`) and `BBox` to get the bbox of
the sheets. There is no `--landcover-provider` (CORINE by county never
worked in 0.7.0).

### 4.7 `core/cn_calculator.py`

The land cover and the CN of a watershed from Kartograf's data in memory, by the rule of the
pipeline ([ADR-097](../decisions/0097-one-rule-of-soil-group-and-curve-number.md)). `determine_cn()` (`core/land_cover.py`) calls it as the third source, after an
explicit CN and the database, when `use_kartograf` is true and `cache_dir` is given; only
`scripts/analyze_watershed.py` calls it.

| Function | Meaning |
|---|---|
| `land_cover_from_kartograf(boundary, cache_dir, teryt=None)` | the summary of `core.land_cover` (the CN, the shares, the share of the assumed soil) of a watershed in EPSG:2180: the BDOT10k packages of the store (`download_bdot10k`) read by kind as the import reads them, on the soil groups with group D under the wetlands. A `KartografError` of the request reaches the caller; None without land cover |
| `soil_groups(bounds)` | `calculate_hsg(output_dir=<temporary directory>, bbox=, depth_rule="least-permeable", cache=False)` of the bounds and 5 km around them (the default rule; this path reads no configuration), as polygons (`utils/soil_groups.py`); none, with an error in the log, when SoilGrids gave no file |
| `overlay(boundary, records, soils)` | the land cover cut to the watershed and to the soil polygons |

### 4.8 `scripts/analyze_watershed.py`

`--download` downloads the NMT through `download_nmt_data` into `<cache_dir>/kartograf`
(`AnalysisConfig.cache_dir`, default `../cache`, next to `data_dir`, default `../data`).
`find_existing_nmt_files(cache_dir, resolution)` reads the store through its read API: the standard
paths (`kind == "link"`) of the segments `nmt/pl_*_<resolution>_evrf2007` from `iter_store` and
`list_segments`, so it lists neither `versions/` nor `full_sheet/` nor other resolutions.

### 4.9 `utils/raster_utils.py`

`normalize_crs(files, output_dir)` reprojects PUWG 2000 sheets to EPSG:2180 into `output_dir`, a
directory of Hydrograf (the bootstrap: `data/nmt/reprojected/`); EPSG:2180 sheets pass through and
nothing is written next to them, so the store stays as Kartograf wrote it. The ASC sheets of the
store have no `.prj`: `create_vrt_mosaic(..., target_crs="EPSG:2180")` assigns the CRS to the mosaic
(`gdalbuildvrt -a_srs EPSG:2180 -allow_projection_difference`, or the CRS of the GeoTIFF of the
`rasterio.merge` fallback when the GDAL tools are absent). It builds the mosaic from the list it is
given; the old directory scan `discover_asc_files()` is gone. Where sheets overlap the later one of the
list wins, both ways; `in_precedence(sheets)` puts the newest flight last (`data_date` of the sidecar),
then the smaller cell, then the later path.

---

## 5. Modules that use Kartograf

| Module | From Kartograf | Use |
|---|---|---|
| `utils/sheet_lookup.py` | `BBox`, `find_sheets_for_bbox` | point + buffer to sheet codes ([ADR-057](../DECISIONS.md#adr-057-pozyskiwanie-danych-wylacznie-przez-kartograf)) |
| `utils/kartograf_store.py` | `MetadataCache`, `KartografError`, `NoCoverageError`, `download_landcover`, `BBox`, `store_root` | the store, this host's store of a project store without `root` ([ADR-095](../decisions/0095-a-project-store-without-root-is-this-hosts-store.md)) and the BDOT10k download |
| `scripts/download_dem.py` | `DownloadManager`, `GugikProvider`, `MetadataCache`, `find_sheets_for_geometry` | NMT download |
| `scripts/download_landcover.py` | `MetadataCache`, `download_landcover` | land cover download |
| `scripts/bootstrap.py` | `BBox`, `find_sheets_for_bbox`, `find_sheets_for_geometry`, `calculate_hsg`, `KartografError`, `ParseError`, `ValidationError` | the orchestrator; the box of the sheets through `utils/nmt_coverage.py`; a run from a set reads through `utils/kartograf_set.py` |
| `utils/archiwista_project.py` | `store_state`, `KartografError` | the project file and the pins of a set ([ADR-067](../decisions/0067-archiwista-sets-as-the-only-kartograf-input.md)) |
| `utils/kartograf_set.py` | `find_sheets_for_geometry`, `BBox`, `Bdot10kProvider.teryts_for_area`, `read_sidecar`, `transform_bbox`, `KartografError` | the inputs of a bootstrap from a set ([ADR-067](../decisions/0067-archiwista-sets-as-the-only-kartograf-input.md)); the box of the pinned sheets through `utils/nmt_coverage.py` |
| `utils/nmt_coverage.py` | `SheetParser`, `BBox`, `find_sheets_for_bbox` | the frames and the box of the sheets (`sheet_frame`, `sheets_bbox_2180`, the one box of the bootstrap, a set and `prepare_area`) and the check that the NMT sheets cover the area (`nmt_coverage`, [ADR-076](../decisions/0076-bootstrap-refuses-nmt-sheets-that-leave-the-area-uncovered.md)) |
| `scripts/prepare_area.py` | `BBox` | the area pipeline |
| `scripts/write_instance_info.py` | `read_sidecar`, `Sidecar`, `InvalidSidecarError` | the `sources` of `instance.json`: when the NMT, BDOT10k and SoilGrids files the run used were created and downloaded, from their sidecars; the API reads them for the provider line G of GUGiK's data (`core/data_sources.py`, `core/attribution.py`, Nogat DEV §20) |
| `scripts/analyze_watershed.py` | `iter_store`, `list_segments` | the NMT sheets of the store |
| `core/cn_calculator.py` | `BBox`, `calculate_hsg`, `download_landcover` | the CN calculation |
| `utils/raster_utils.py` | none (works on the `.asc` files) | CRS normalisation and the VRT mosaic |
| `tests/` | `kartograf.testing` (`build_fixture_store`, `PL_SEGMENT`), the provider classes (stubbed) | §10 |

---

## 6. The sheet system

### 6.1 Hierarchy

The official PUWG-1992 nomenclature (sheet code, sheet size):

```
1:1 000 000  │  N-34                    │  4° × 6°
1:500 000    │  N-34-A                  │  2° × 3°
1:100 000    │  N-34-131                │  20' × 30'
1:50 000     │  N-34-131-C              │  10' × 15'
1:25 000     │  N-34-131-C-c            │  5' × 7'30"
1:10 000     │  N-34-131-C-c-1          │  2'30" × 3'45"
1:5 000      │  N-34-131-C-c-1-1        │  1'15" × 1'52.5"
```

**Kartograf's scale labels are shifted by one level** against this nomenclature.
`SheetParser(...).scale` and the parameter `target_scale` of `find_sheets_for_bbox()` and
`find_sheets_for_geometry()` use Kartograf's own labels:

| Sheet code pattern (components) | `scale` in Kartograf | Official scale |
|---|---|---|
| `N-34-A` (3, a letter A-D) | `"1:500000"` | 1:500 000 (not shifted) |
| `N-34-131` (3, a number) | `"1:200000"` | **1:100 000** |
| `N-34-131-C` (4) | `"1:100000"` | **1:50 000** |
| `N-34-131-C-c` (5) | `"1:50000"` | **1:25 000** |
| `N-34-131-C-c-1` (6) | `"1:25000"` | **1:10 000** |
| `N-34-131-C-c-1-1` (7) | `"1:10000"` | **1:5 000** |

Checked on `05052b3`, the commit of the round before the tag `v0.9.0` (2026-11-24; and on `v0.8.2`, 2026-11-21): `SheetParser("N-34-131").scale == "1:200000"` and
`SheetParser("N-34-131-C-c-1-1").scale == "1:10000"`. So `target_scale="1:10000"`, which Hydrograf
uses by default (`sheet_lookup.py`, `download_dem --scale 1:10000`), returns 7-component codes,
officially 1:5000 sheets: the grid of the NMT files of GUGiK OpenData.

The find functions require `sheet_system` (Hydrograf passes `"1992"`). `DownloadManager.download_sheets()`
expands a code coarser than the label `"1:10000"` into all its descendants of that label: a sheet
labelled `"1:25000"` (6 components) gives 4 sheets, one labelled `"1:50000"` (5 components) gives 16.

### 6.2 Subdivision

- 1:100 000 sheets are numbered 001-144 in a 12 × 12 grid on a 1:1 000 000 sheet (row by row).
- 1:50 000: four sheets of a 1:100 000 sheet, `A B / C D`.
- 1:25 000: four sheets of a 1:50 000 sheet, `a b / c d`.
- 1:10 000 and 1:5 000: four sheets each, `1 2 / 3 4` (1 = NW, 2 = NE, 3 = SW, 4 = SE), the same
  code at both levels. A full 1:5 000 code nests both: `N-34-131-C-c-1-1` is `N-34-131-C-c` + `1`
  (the 1:10 000 quadrant) + `1` (the 1:5 000 quadrant).

---

## 7. NMT download from GUGiK (OpenData)

### 7.1 Call chain

Hydrograf downloads the NMT by sheet code only (OpenData), never by bbox:

```
scripts/bootstrap.py / scripts/download_dem.py
    -> kartograf.MetadataCache(<cache_dir>/kartograf_meta.db, on_disabled=...)
    -> kartograf.GugikProvider(vertical_crs="EVRF2007", resolution="5m", cache=...)
    -> kartograf.DownloadManager(provider, root=<cache_dir>/kartograf)
        -> .download_sheets(sheets, update=None | "force")
            (a code coarser than the label "1:10000" is expanded, §6.1)
            -> the GUGiK sheet index: the newest flight of each sheet
            -> the file as a version of the store; the standard path is a hard link to it
        -> DownloadResult: files, failed, no_coverage, hard_failures, unverified, ...
```

### 7.2 Parameters

| Parameter | Value in Hydrograf | Where |
|---|---|---|
| `root` | `<cache_dir>/kartograf` | `download_sheets(sheets, root, ...)` |
| `resolution` | `"5m"` (the 5 m NMT exists in EVRF2007 only); `"1m"` by `bootstrap --resolution` | `download_dem.download_sheets`, bootstrap `--resolution` |
| `vertical_crs` | `"EVRF2007"` (`VERTICAL_CRS`) | `scripts/download_dem.py` |
| `update` | `None` (a local version is used without a request) or `"force"` (`--force`) | `download_sheets(..., skip_existing=)` |
| `cache` | `MetadataCache(<cache_dir>/kartograf_meta.db)` | `--metadata-cache-file`, bootstrap |
| the flight | the newest, partial or not | Kartograf's default |
| format | ASC (ESRI ASCII Grid), fixed for OpenData | `GugikProvider` |
| horizontal CRS | EPSG:2180 (PL-1992); PUWG 2000 sheets are reprojected by `normalize_crs()` | `utils/raster_utils.py` |

### 7.3 Error policy of Hydrograf (`download_sheets()` → `NmtDownloadReport` / `NmtDownloadError`)

- `hard_failures` (network, 429/5xx after 3 attempts, an error of the sheet index layer) raise
  `NmtDownloadError` with the full list of sheets after all sheets were tried; bootstrap: step 2
  fails, exit code 5.
- `no_coverage` for some sheets (outside Poland, the sea) is a warning with the list, and a count in
  the detail of step 2; for every sheet it is an `NmtDownloadError`.
- `unverified` (the index was unavailable, the local version was used without checking for a newer
  one) is a warning per sheet and a count.
- A metadata cache that SQLite disabled (`on_disabled`) is an `NmtDownloadError` after the download.
- A metadata cache whose directory does not exist and an empty sheet list are an `NmtDownloadError`
  before any download.
- An invalid sheet code is a `kartograf.ParseError` before the download; in bootstrap it is a CLI
  error (exit 2).
- A store that refuses the write (`conflict`, `store_unavailable`) is a `KartografError` that the
  scripts print through `describe_error`.

### 7.4 The WCS path (not used)

Kartograf also offers `GugikProvider.download_bbox()` / `DownloadManager.download_bbox()`: any bbox
(not aligned to the sheet grid) through WCS `GetCoverage`. **Hydrograf does not call it** (no
occurrence in `api/`, `core/`, `scripts/`, `utils/`). The path exists for the 1 m resolution only and
returns GeoTIFF, PNG or JPEG: there is no ASC through WCS.

---

## 8. Errors

### 8.1 Classes and codes

Every failure of Kartograf is a `KartografError` with a `code` of the Nogat error registry, a
`reason` and often a `hint`. Hydrograf catches `KartografError` where it used to catch `Exception`
to mean "the download failed", so an API change is no longer reported as "no land cover".

| Class | Code | Cause | Reaction of Hydrograf |
|---|---|---|---|
| `ValidationError`, `ParseError` | `validation_error` | an inverted or degenerate bbox, a bad sheet code, an invalid argument | fix the input; CLI error (exit 2) in bootstrap |
| `DownloadError` | `source_unavailable` | network, 429/5xx after 3 attempts, an error of the sheet index | `NmtDownloadError`; run again |
| `NoCoverageError` (a `DownloadError`) | `no_data` | GUGiK has no data for the sheet (or no county for the area) | a report, an error only for all sheets |
| `ConflictError` | `conflict` | a store root with foreign files (`not_empty`), a store inside a store, an existing plain target | the script prints it; give the store a directory of its own |
| `StoreUnavailableError` | `store_unavailable` | a root with the layout of a store and no marker | the hint: `kartograf store init --root DIR` |
| `InvalidLayoutError` | `data_error` | a damaged layout of the store | the script prints it with its hint |

`describe_error()` prints `<message> [<code>] <hint>`; the scripts show it in the log and in the
detail of a bootstrap step.

### 8.2 Retries

`kartograf.transport.http` makes up to 3 attempts with an exponential backoff (2 s, 4 s) and only for
network errors, 429 and 5xx; one HTTP transport is shared.

---

## 9. Usage examples

### 9.1 Preparing the data for a new area

```bash
cd backend

# 1. Which sheets are needed
.venv/bin/python -c "
from utils.sheet_lookup import sheets_for_point_buffer
sheets = sheets_for_point_buffer(52.23, 21.01, buffer_km=5)
print(f'Sheets: {len(sheets)}')
for s in sheets:
    print(f'  {s}')
"

# 2. Download and process
.venv/bin/python -m scripts.prepare_area --latitude 52.23 --longitude 21.01 --buffer-km 5
```

### 9.2 Full bootstrap

```bash
.venv/bin/python -m scripts.bootstrap --bbox "20.8,52.1,21.2,52.4"
.venv/bin/python -m scripts.bootstrap --bbox "20.8,52.1,21.2,52.4" --check
.venv/bin/python -m scripts.bootstrap --bbox "20.8,52.1,21.2,52.4" --no-tiles
# From a closed set of an Archiwista project (the shared store, ADR-067)
.venv/bin/python -m scripts.bootstrap --project /path/to/project --set "Hydrograf 2020" --check
```

### 9.3 A given region

```bash
# All 1:10 000 sheets of one quarter of a 1:100 000 sheet
.venv/bin/python -m scripts.download_dem \
    --sheet N-34-131-A-a-1-1,N-34-131-A-a-1-2,N-34-131-A-a-1-3,N-34-131-A-a-1-4 \
    --sheet N-34-131-A-a-2-1,N-34-131-A-a-2-2,N-34-131-A-a-2-3,N-34-131-A-a-2-4 \
    --root ../cache/kartograf --metadata-cache-file ../cache/kartograf_meta.db
```

### 9.4 In Python

```python
from pathlib import Path

from scripts.download_dem import download_sheets
from utils.kartograf_store import metadata_cache_path, store_dir
from utils.sheet_lookup import sheets_for_point_buffer

cache_dir = Path("../cache")
sheets = sheets_for_point_buffer(52.23, 21.01, buffer_km=5)

# The standard paths of the sheets, e.g.
# ../cache/kartograf/nmt/pl_1992_5m_evrf2007/N-34/131/C/c/1/1/N-34-131-C-c-1-1.asc
report = download_sheets(sheets, store_dir(cache_dir), metadata_cache_path(cache_dir))
print(f"Ready: {len(report.paths)}, no coverage: {report.no_coverage}")
```

The BDOT10k packages of an area:

```python
from kartograf import BBox
from utils.kartograf_store import download_bdot10k

bbox = BBox(450000, 550000, 460000, 560000, crs="EPSG:2180")
packages = download_bdot10k(cache_dir, bbox=bbox)   # {"1465": Path(".../teryt/1465.gpkg"), ...}
```

---

## 10. Tests

The tests run the **real Kartograf**, offline: `tests/kartograf_offline.py` replaces only what would
leave the machine, the provider classes (the GUGiK sheet index, BDOT10k and SoilGrids), so the
reports and the files are those of the pinned version: a real store with a marker, versions,
sidecars and links. The fixture `offline` fails any call that reaches a socket. The stores that a test
only reads are built by `kartograf.testing.build_fixture_store`.

```bash
cd backend
uv run pytest tests/unit/test_sheet_lookup.py -v          # sheet lookup vs kartograf.find_sheets_for_bbox
uv run pytest tests/unit/test_kartograf_store.py -v       # describe_error, download_bdot10k, no download while a shared store is set
uv run pytest tests/unit/test_download_dem_report.py tests/unit/test_download_dem.py -v   # NMT download, report, errors, --geometry
uv run pytest tests/unit/test_download_landcover.py -v    # fetch_landcover, merge_hydro_gpkgs
uv run pytest tests/unit/test_bootstrap_nmt.py tests/unit/test_bootstrap_bbox.py -v      # steps 2-3, bbox validation
uv run pytest tests/unit/test_bootstrap_set.py -v         # bootstrap from a set: every refusal, the requirements, the digest, a store without root
uv run pytest tests/unit/test_analyze_watershed_nmt_files.py -v   # find_existing_nmt_files on a fixture store
uv run pytest tests/unit/test_clean_cache.py -v           # the cache clean
uv run pytest tests/unit/test_cn_calculator.py tests/unit/test_soil_groups.py tests/unit/test_land_cover.py tests/unit/test_cn_tables.py -v
uv run pytest tests/unit/test_building_raising.py tests/unit/test_tiles_landcover.py -v
```

`tests/unit/test_download_dem.py` also guards a regression of `find_sheets_for_geometry()`, which
needs a `pathlib.Path` (it calls `filepath.suffix`). No test has the `live` marker: **a real download
is not covered**; the offline suite proves the calls against the library, not the servers of GUGiK,
Copernicus or ISRIC.

---

## 11. Land cover

### 11.1 Sources

| Source | Description | Scale / resolution |
|---|---|---|
| **BDOT10k** | the Topographic Objects Database of GUGiK; the whole package of a county, every layer, as a GeoPackage | 1:10 000 |
| **CORINE** | CORINE Land Cover (Copernicus), a raster | 100 m |

### 11.2 BDOT10k layers used

The `PT*` layers (land cover), split by their attributes, the industrial complexes of
`OT_KUPG_A` and, cut out of the grass after them, the sports and recreation complexes of
`OT_KUSK_A` and the airports of `OT_KUKO_A` are imported into `land_cover`
(`scripts/import_landcover.py`, [ADR-074](../decisions/0074-land-cover-from-the-bdot10k-partition-and-its-attributes.md), [ADR-078](../decisions/0078-wetlands-are-soil-group-d-and-lawns-are-open-space.md); every source with its category in
`backend/scripts/README.md`); the wetlands of `OT_OIMK_A` make the soil under them group D in
bootstrap step 5 (ADR-078). The CN of `cn_calculator.py` reads the same layers by the same functions. The `SW*` layers and `PTWP` serve stream burning (§12).

| Code | Description | Hydrograf category |
|---|---|---|
| PTLZ | forests | `las` |
| PTTR | grass / arable land (`RODZAJ`) | `łąka` / `grunt_orny` |
| PTUT, PTRK | permanent crops, shrubs | `łąka` |
| PTWP | surface waters | `woda` |
| PTZB | houses, flats, other buildings / industrial, commercial (`RODZAJ`) | `zabudowa_mieszkaniowa` / `zabudowa_przemysłowa` |
| PTNZ | industrial yards / technical land (`RODZAJ`) | `zabudowa_przemysłowa` / `inny` |
| PTKM, PTPL | transport land, squares (unpaved squares: `inny`) | `droga` |
| PTGN, PTSO, PTWZ | unused land, dumps, pits and spoil heaps | `inny` |
| KUPG | plants, fuel depots, gasworks, CHP plants, waste treatment (cut out of PT) | `zabudowa_przemysłowa` |
| KUSK, KUKO | sports and recreation complexes, parks, botanical and zoological gardens, airports (cut out of the grass) | `inny` |
| OIMK | wetlands | (soil group D, bootstrap step 5) |
| BUBD | buildings | (building raising, §13) |
| SWRS, SWKN, SWRM | rivers, canals, drainage ditches | (hydro, stream burning) |

### 11.3 Land cover MVT tiles

The collection `hydrograf-land-cover` of `/ogcapi/` serves the `land_cover` table as Mapbox Vector Tiles
(`ST_AsMVTGeom`, generated on request). The attributes in a tile are `category` and
`bdot_class`.

### 11.4 Import into the database

```bash
.venv/bin/python -m scripts.import_landcover \
    --input-file ../cache/kartograf/landcover/pl_bdot10k_gpkg/teryt/1465.gpkg
```

### 11.5 Complete pipeline with land cover

```bash
.venv/bin/python -m scripts.prepare_area --latitude 52.23 --longitude 21.01 --buffer-km 5 --landcover
```

### 11.6 Python API

```python
import kartograf
from kartograf import BBox

bbox = BBox(450000, 550000, 460000, 560000, crs="EPSG:2180")

# BDOT10k: by a county code, a sheet code or an area (every county the area intersects)
report = kartograf.download_landcover(product="bdot10k", root="../cache/kartograf", teryt="1465")
report = kartograf.download_landcover(product="bdot10k", root="../cache/kartograf", bbox=bbox)
for item in report.files:            # one item per county
    print(item.unit, item.file.path)
for failure in report.failed:
    print(failure.unit, failure.error)

# CORINE
report = kartograf.download_landcover(product="corine", root="../cache/kartograf", bbox=bbox, year=2018)
```

`kartograf.discover_teryts_for_bbox()` (the counties of an area, without the data) is public in
0.8.0; Hydrograf does not call it, because `download_landcover(bbox=)` finds the counties itself.
This closed the private `Bdot10kProvider._get_teryt_for_point` exception of [ADR-057](../DECISIONS.md#adr-057-pozyskiwanie-danych-wylacznie-przez-kartograf).

---

## 12. BDOT10k hydro

### 12.1 Hydrographic layers

A county package holds every BDOT10k layer. The hydrographic ones:

| Code | Description | Geometry |
|---|---|---|
| **SWRS** | rivers and streams | LineString |
| **SWKN** | canals | LineString |
| **SWRM** | drainage ditches | LineString |
| **PTWP** | surface waters (lakes, ponds) | Polygon |

### 12.2 Filtering

Kartograf has no category parameter for the hydro layers; `merge_hydro_gpkgs()` in
`scripts/download_landcover.py` keeps only these layers when it merges the packages of several
counties into one GeoPackage (`hydro_merged.gpkg`), with the constant:

```python
HYDRO_LAYER_PREFIXES = ("SWRS", "SWKN", "SWRM", "PTWP")
```

### 12.3 Use in Hydrograf

- **Stream burning**: the streams are burned into the NMT for better flow directions
  (`core/hydrology.py: burn_streams_into_dem()`), then smoothed monotonically in the direction
  of flow of each line: towards the mouth of its MPHP watercourse, else down the DEM of its whole
  watercourse, else the way it is digitized unless the DEM along it rises by more than 2 m
  ([ADR-041](../DECISIONS.md#adr-041-monotoniczne-wygładzanie-cieków), [ADR-072](../decisions/0072-stream-smoothing-follows-the-digitized-direction.md), [ADR-077](../decisions/0077-burned-lines-flow-the-way-of-their-watercourse.md)).
- **Validation of the stream network**: the generated network is compared with the BDOT10k streams
  (`is_real_stream`, table `bdot_streams`, [ADR-044](../DECISIONS.md#adr-044-bdot10k-stream-matching-w-preprocessingu)).
- **Supplementary information**: the names and the classification (river, canal, ditch).
- Bootstrap exports the hydro layers as GeoJSON for the front end (`export_bdot_geojson`).

---

## 13. Building raising (ADR-033)

### 13.1 Problem

Buildings in the NMT are not high enough: in the model the water flows through them, which gives
unrealistic flow directions.

### 13.2 Solution

`raise_buildings_in_dem()` in `core/hydrology.py` reads the footprints from the first layer of a
GeoPackage (a file of the BUBD footprints of BDOT10k), rasterises them onto the DEM grid and raises
the DEM under them by 5 m:

```python
from core.hydrology import raise_buildings_in_dem

dem = raise_buildings_in_dem(
    dem=dem_array,
    transform=rasterio_transform,
    building_gpkg="buildings.gpkg",
    building_raise_m=5.0,
    nodata=-9999.0,
)
```

### 13.3 Pipeline

`process_dem()` takes the file as `building_gpkg` and raises the buildings after the DEM is read and
before stream burning and depression filling. **No script passes `building_gpkg` today**: the
bootstrap and `prepare_area` do not raise buildings, so the function is tested
(`tests/unit/test_building_raising.py`) and available, and the pipeline does not use it yet. A
BDOT10k county package cannot be passed as it is: it has a layer per object class and the function
takes the first one, so with `OT_ADMS_A` before `OT_BUBD_A` it raised every cell of a test DEM. What
the wiring needs, and why it is not done, is in [BACKLOG.md](../BACKLOG.md) (Bugs and diagnoses).

---

## 14. HSG, the hydrologic soil groups

### 14.1 Overview

`calculate_hsg()` of Kartograf downloads the SoilGrids rasters (clay, sand and silt, mean) of one
depth or, with `depth_rule="least-permeable"` (Kartograf's ADR-061), of the five layers of
0-100 cm, computes the USDA texture class of each cell and classifies it into a hydrologic soil
group (`uint8`: 0 no data, 1-4 are A-D); with the rule every cell takes the group of its layer
with the lowest class Ksat of Rawls et al. (1982). The inputs are versions of the store (`soil/`),
the result is a version of `hsg/`. Hydrograf asks
for the rule of `soil.hsg_depth_rule` ([ADR-079](../decisions/0079-soil-groups-from-the-least-permeable-layer.md)): `least-permeable` by default, `topsoil` the
0-5 cm layer.

### 14.2 Use in Hydrograf

Two integration points:

1. **Bootstrap step 5**: on the private path the raster of Poland of the rule (EPSG:2180 bbox
   `167000 29000 860000 814000`) is fetched once into the store, `reused` after; from a set, the
   pinned HSG raster of the rule's segment whose requested box covers the mosaic ([ADR-067](../decisions/0067-archiwista-sets-as-the-only-kartograf-input.md),
   [ADR-079](../decisions/0079-soil-groups-from-the-least-permeable-layer.md); the Kaczawa set: Poland's box plus 100 km, `67000 -71000 960000 914000`). The step
   clips it to the mosaic, warps it to EPSG:2180 at 250 m, gives the cells without data the
   group of the nearest one and marks them `assumed` (`utils/soil_groups.py`, [ADR-097](../decisions/0097-one-rule-of-soil-group-and-curve-number.md); an area
   without any data takes `soil.default_hsg`, by default none), polygonizes it (the fragments under 50 m² are dropped), makes the soil
   under the wetlands group D ([ADR-078](../decisions/0078-wetlands-are-soil-group-d-and-lawns-are-open-space.md)) and imports it into `soil_hsg`, replacing the polygons
   of the bbox. It also writes `soil_hsg.geojson` for the front end.
2. **`cn_calculator.py`**: the CN on demand for one watershed, with a plain raster in a temporary
   directory (§4.7).

### 14.3 The `soil_hsg` table

| Column | Type | Description |
|---|---|---|
| id | SERIAL | PK |
| hsg_group | VARCHAR(1) | HSG group (A, B, C, D), `CHECK (hsg_group IN ('A','B','C','D'))` |
| area_m2 | DOUBLE PRECISION NOT NULL | polygon area [m²] |
| assumed | BOOLEAN | true: SoilGrids has no data there, the group is the nearest one or the one of `soil.default_hsg` ([ADR-097](../decisions/0097-one-rule-of-soil-group-and-curve-number.md)); NULL: imported before migration 008 |
| geom | GEOMETRY(MultiPolygon, 2180) | geometry |

As in `backend/migrations/versions/001_initial_schema.py`, `008_soil_hsg_assumed.py` and [`docs/DATA_MODEL.md`](../DATA_MODEL.md) §3.7. The table is
read by `core/soil_hsg.py: get_hsg_for_boundary()`, a spatial intersection with the watershed
boundary that gives the dominant group.

---

## 15. Filtering by geometry

Kartograf limits a download to a spatial extent:

```python
from pathlib import Path
from kartograf import find_sheets_for_geometry

# The sheets that cover a geometry file (SHP or GPKG). The path must be a
# pathlib.Path: the readers call filepath.suffix, a str raises AttributeError
# (a regression fixed in 382c5f3, guarded by tests/unit/test_download_dem.py).
sheets = find_sheets_for_geometry(
    Path("boundary.gpkg"), target_scale="1:10000", sheet_system="1992"
)
```

```bash
python -m scripts.download_dem --geometry ../data/watershed_boundary.gpkg \
    --root ../cache/kartograf --metadata-cache-file ../cache/kartograf_meta.db
```

Other formats (GeoJSON) of `bootstrap --geometry` fall back to the bbox of the geometry.

---

## 16. Open items

- **NMPT**: Kartograf downloads it, no analysis of Hydrograf uses it.
- **Parallel download**: `DownloadManager(workers=)` exists; Hydrograf downloads sequentially (the
  default).
- **Building raising** in the scripts (§13.3).
- **A real download** is not tested (§10).
- **Versions of the DEM flights**: the store keeps every flight as a version with its campaign and
  its sidecar; the ADR on how Hydrograf records and updates them is still to be decided
  ([BACKLOG](../BACKLOG.md)).

---

**Document version:** 7.20
**Last update:** 7.21 (2026-12-24): the bootstrap has 9 steps, without the precipitation (ADR-099); the header and the footer 7.21. 7.20 (2026-12-24): the pin and the range of Hydrograf 0.10.0 (the header, §1); the header and the footer 7.20. 7.19 (2026-12-24): one rule of soil group and CN ([ADR-097](../decisions/0097-one-rule-of-soil-group-and-curve-number.md)): §4.7 the CN from Kartograf's data, §14 the gaps and `soil_hsg.assumed`, `hsg_statistics` no longer used. 7.18 (2026-12-13): Hydrograf 0.8.3 and 0.8.4 keep the tag `v0.12.0` (Nogat's release sets candidate-23 and v0.9.0) within the unchanged range (§1); the header and the footer 7.18. 7.17 (2026-12-12): a project's Kartograf store without `root` is this host's store ([ADR-095](../decisions/0095-a-project-store-without-root-is-this-hosts-store.md), Nogat DEV-18.7): `HYDROGRAF_KARTOGRAF_ROOT`, else the root of `kartograf.store_root()` (`KARTOGRAF_ROOT`, `[kartograf] root` of `nogat.toml`, `<data_dir>/kartograf`), the checks unchanged (§3.7); `host_store_root` and Kartograf's `store_root` (§4.1, §4.5, §5); the header and the footer 7.17. 7.16 (2026-12-11): Hydrograf 0.8.2 pins the tag `v0.12.0` of Nogat's release set candidate-22 (the release round v0.8.0) with the range `>=0.10.0,<0.13` (was `>=0.10.0,<0.11`); what 0.11.0 and 0.12.0 change and why the calls of Hydrograf do not change (§1); the header and the footer 7.16. 7.15 (2026-12-03): Hydrograf 0.8.1 pins the tag `v0.10.1` of Nogat's release set candidate-20 within the unchanged range `>=0.10.0,<0.11`; 0.10.1 changes only Kartograf's GUI (§1); the header and the footer 7.15. 7.14 (2026-12-01): Hydrograf 0.8.0 pins the tag `v0.10.0` of Nogat's release set candidate-19 with the range `>=0.10.0,<0.11` (was `>=0.9.0,<0.10`); what 0.10.0 adds and why the calls of Hydrograf do not change (§1); the header and the footer 7.14. 7.13 (2026-11-25): Hydrograf 0.7.0, of Nogat's release set candidate-16, keeps the tag `v0.9.0` with the range `>=0.9.0,<0.10` (§1); the header and the footer 7.13 (the footer said 7.10). 7.12 (2026-11-25): the release state of Hydrograf 0.6.1, which pins the tag `v0.9.0` with the range `>=0.9.0,<0.10` (§1). 7.11 (2026-11-24): the pin is the commit `05052b3` of `develop` (0.9.0.dev0) of Nogat's release set candidate-13, with the range `>=0.9.0.dev0,<0.10`; the functions Hydrograf calls are unchanged against `v0.8.2` (§1). 7.10 (2026-11-22): the release state of Hydrograf 0.6.0, which pins the tag `v0.8.2` of the release set of the release round of 2026-11-21 (§1). 7.9 (2026-11-21): the pin is the tag `v0.8.2` (Nogat's release set candidate-10, since Hydrograf 0.5.2; 0.5.0 `v0.8.0`, 0.5.1 `v0.8.1`), not the commit `e14bc78` of candidate-5, with the range `>=0.8.0,<0.9`; the release round of 2026-11-21 keeps it (§1). 2026-11-14: the pin follows the release set candidate-4 of Nogat: the head `c9afdd3` of `develop` (was `d0990c8`): dead code removed and duplicates merged (none of the removed functions is called here), CI fixes, a Windows cleanup race fixed; the public API Hydrograf calls is unchanged. 7.7 (2026-11-14): audit against the code of 2026-11-14: the pin `d0990c8` is that of the release set candidate-3 of Nogat; no undated deployment state in the status; the shared store and its staging mount as `docker-compose.staging.yml` gives them (§3.7); the box of the sheets through `utils.nmt_coverage.sheets_bbox_2180` and the modules `utils/nmt_coverage.py` and `scripts/write_instance_info.py` (§4.5, §4.6, §5); `raise_buildings_in_dem` takes `nodata` (§13.2).
**History:** 7.6 (2026-11-10): the soil groups are those of the least permeable SoilGrids layer of 0-100 cm, Kartograf's `calculate_hsg(depth_rule="least-permeable")`, by default (`soil.hsg_depth_rule`, [ADR-079](../decisions/0079-soil-groups-from-the-least-permeable-layer.md)): step 5 of the private store, the pin of a set (refused with the `kartograf soil hsg` command when the set lacks the raster of the rule) and the CN on demand (§1, §2, §3, §4.1, §4.5, §4.7, §14). 7.5 (2026-11-10): the pin follows the release set candidate-2 of Nogat: the head `d0990c8` of `develop` (0.8.0.dev0; was `9deaa31`, which production and a second instance still run); bootstrap step 5 makes the soil under the wetlands group D, the land cover takes the KUSK and KUKO complexes ([ADR-078](../decisions/0078-wetlands-are-soil-group-d-and-lawns-are-open-space.md)), the smoothing follows [ADR-077](../decisions/0077-burned-lines-flow-the-way-of-their-watercourse.md); Kartograf's `--depth-rule least-permeable` (in the pin since `e49eaad0`) is not used yet. 7.4 (2026-11-03): the pin follows the release set of Nogat (candidate-1): the head `9deaa31` of `develop` (0.8.0.dev0; was `eab8612`); the signatures of the functions Hydrograf calls did not change. 7.3 (2026-11-02): Archiwista's sets as the only Kartograf input of the shared store ([ADR-067](../decisions/0067-archiwista-sets-as-the-only-kartograf-input.md)): `bootstrap --project --set` with its checks and refusals, `utils/archiwista_project.py` and `utils/kartograf_set.py` (§4.5), every download refused while `HYDROGRAF_KARTOGRAF_ROOT` is set (`refuse_shared_store`, `private_store_dir`), read-only ACL, no concurrency rule; `writes_in_progress` and the guard of step 2 removed (§3.7, §4.1). 7.2 (2026-11-02): the store shared with Archiwista ([ADR-066](../decisions/0066-kartograf-store-shared-with-archiwista.md)): `HYDROGRAF_KARTOGRAF_ROOT`, the ACL of the store, the concurrency rule and the guard of step 2 (§3.7); the cache clean leaves a shared store whole; `normalize_crs` writes nothing next to the sheets and `create_vrt_mosaic(target_crs=)` assigns the CRS (§4.9). 7.1 (2026-11-02): the pin of the head `eab8612` (`feature/archiwista-projects`, the commit Archiwista pins): `find_sheets_for_geometry` selects the sheets that the features of a geometry file meet, not every sheet of their envelopes; the signatures of the functions Hydrograf calls did not change ([ADR-061](../decisions/0061-kartograf-data-output.md), erratum). 7.0 (2026-10-25): Kartograf 0.8.0 (ADR-061): the store `cache/kartograf/` (marker, versions, sidecars, hard links), `download_landcover`, `calculate_hsg` and `hsg_statistics` instead of `LandCoverManager` and `HSGCalculator`, `KartografError` codes, the pin of the head `c655639`; the document is in English. 6.0 (2026-10-08): Kartograf 0.7.0 (campaigns, `MetadataCache`, loud download errors, the `cache/nmt/...` layout).
