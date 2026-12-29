# Integracja Hydrograf ↔ Hydrolog

**Data utworzenia:** 2026-01-20
**Ostatnia aktualizacja:** 2026-12-24 (the design depth is the user's, [ADR-099](../decisions/0099-the-users-design-depth-replaces-pmaxtp.md): Hydrograf no longer calls `thiessen_polygons`, `inverse_distance_weighting` and `EulerIIHyetograph`). 2026-12-24 (Hydrograf 0.10.0 pins the tag `v0.16.0`, Hydrolog 0.16.0, of Nogat's release set v0.11.0, within the range `>=0.16.0,<0.17`). 2026-12-13 (Hydrograf 0.8.4 kept the tag `v0.14.2` in Nogat's release set v0.9.0 (candidate-24) of the release round of 2026-12-13, within the unchanged range `>=0.11.0,<0.15`, and pins Obserwator `v3.10.0` itself; Hydrolog's own Obserwator pin (`v3.9.8`) belongs to its extras, which Hydrograf does not install; Hydrolog 0.14.2 validates the hand-off against the copy of Szkarpawa `v0.4.0` (Nogat's current file); Hydrograf's code does not change: the pin in the text, the table of changes and the repository section). 2026-12-11 (Hydrograf 0.8.3 pinned the tag `v0.14.2`, Hydrolog 0.14.2, Nogat's release set candidate-23 of the release round v0.8.0 of 2026-12-11, within the unchanged range `>=0.11.0,<0.15`: against `v0.14.1` only its Obserwator pin moves to `v3.9.8`, which Hydrograf pinned too; Hydrograf's code does not change: the pin in the text, the table of changes and the repository section). 2026-12-11 (Hydrograf 0.8.2 pinned the tag `v0.14.1`, Hydrolog 0.14.1, Nogat's release set candidate-22 of the release round v0.8.0 of 2026-12-11, range `>=0.11.0,<0.15` (was `>=0.11.0,<0.12`; during the patch the tag `v0.14.0`): Hydrograf's code does not change; 0.12.0 removes the deprecated names of the hyetograph (Hydrograf imports the new ones since 0.8.1), 0.13.0 moves its framework to Szkarpawa with `hydrolog.exceptions`, `hydrolog.catalog.NOTICES` and `hydrolog.nogat_formulas` under their names, 0.14.0 moves its general and meteorological statistics to Statystyk and Meteorolog, none of which Hydrograf imports, and brings the git dependencies Szkarpawa `v0.4.0`, Statystyk `v0.2.1` and Meteorolog `v0.1.1`, and 0.14.1 installs the Obserwator `v3.9.7` that Hydrograf pins too: the pin in the text, the table of changes and the repository section). 2026-12-03 (Hydrograf 0.8.1 pinned the tag `v0.11.1`, Hydrolog 0.11.1, Nogat's release set candidate-20 of the release round of 2026-12-03, within the unchanged range `>=0.11.0,<0.12` (was the commit `20b3f67` of Hydrolog's `hotfix/english-identifiers` on the patch's branch): Hydrograf imports the names of the hyetograph that 0.11.1 gives ([ADR-093](../decisions/0093-english-identifiers.md)), and against `20b3f67` the tag adds only its GUI's Open Graph tags and the Obserwator `v3.5.1` it installs, which Hydrograf pins too: the pin in the text, the table of changes and the repository section). 2026-12-01 (Hydrograf 0.8.0 pinned the tag `v0.11.0`, Hydrolog 0.11.0, Nogat's release set candidate-19 of the release round of 2026-12-01, range `>=0.11.0,<0.12` (was `>=0.10.0,<0.11`; REL-5.2, REL-5.6): against `v0.10.2` `runoff`, `precipitation`, `morphometry`, `time`, `exceptions` and `nogat_formulas` are those of 0.10.2 and `catalog.NOTICES` gains only `job_cancelled`, the notice of a job of its new REST server, which Hydrograf does not run (0.11.0 adds `hydrolog server`, the REST interface of its catalog, makes its GUI that server's client and installs Obserwator by the tag `v3.5.0` that Hydrograf pins too): the pin in the text, the table of changes and the repository section). 2026-11-29 (Hydrograf 0.7.3 pinned the tag `v0.10.2`, Hydrolog 0.10.2, Nogat's release set candidate-18 of the release round of 2026-11-29, range `>=0.10.0,<0.11` unchanged (REL-6.4): against `v0.10.1` `runoff`, `precipitation`, `morphometry`, `time`, `exceptions`, `catalog.NOTICES` and `nogat_formulas` are those of 0.10.1 (0.10.2 brings Nogat's GUI kit 1.4.0 and its chart readout over every series to its GUI, the copies of standard 1.4, `_errors.py` with `STANDARD_VERSION` 1.4 and the codes unchanged, and the Obserwator it installs, the tag `v3.3.2` that Hydrograf pins too): the pin in the text, the table of changes and the repository section). 2026-11-28 (Hydrograf 0.7.2 pinned the tag `v0.10.1`, Hydrolog 0.10.1, Nogat's release set candidate-17 of the release round of 2026-11-28, range `>=0.10.0,<0.11` unchanged (REL-6.4): against `v0.10.0` `runoff`, `precipitation`, `morphometry`, `time`, `exceptions`, `catalog.NOTICES` and `nogat_formulas` are those of 0.10.0 (0.10.1 changes only the Obserwator it installs, the tag `v3.3.1` that Hydrograf already pins): the pin in the text, the table of changes and the repository section). 2026-11-25 (Hydrograf 0.7.0 pinned the tag `v0.10.0`, Hydrolog 0.10.0, Nogat's release set candidate-16, range `>=0.10.0,<0.11` (was `>=0.9.0,<0.10`; REL-5.2, REL-5.6): against `v0.9.1` `runoff`, `precipitation`, `morphometry`, `time` and `exceptions` are unchanged, `catalog.NOTICES` gains the notice `interval_not_computed` and `nogat_formulas` the coverage checks of Nogat CMP-6.11 with `FormulaSpec` unchanged, and its envelope copy is the same: the pin in the text, the table of changes and the repository section; the commit of the round is history). 2026-11-25 (Hydrograf 0.6.1 pinned the tag `v0.9.1`, Hydrolog 0.9.1, range `>=0.9.0,<0.10`, of the release round of 2026-11-24: the pin in the text, the table of changes and the repository section; the commit of the round is history). 2026-11-24 (`develop`, 0.6.1.dev0, pinned the commit `1b25a91` of Hydrolog's `hotfix/0.9.1`, Hydrolog 0.9.1, Nogat's release set candidate-13, range `>=0.9.0,<0.10` unchanged: against `v0.9.0` it changes only `__version__` and the Obserwator of its extras, 3.2.1, so nothing Hydrograf calls changes, and its envelope copy is the same). 2026-11-22 (Hydrograf 0.6.0 pins the tag `v0.9.0`, Hydrolog 0.9.0, range `>=0.9.0,<0.10`, of the release set of the release round of 2026-11-21: the pin in the text, the table of changes, the repository section and the example's `hydrolog_version`; the commits of the round are history). 2026-11-22 (the pin `64f6e21`, Hydrolog 0.9.0.dev6, the head of Hydrolog's `develop` in Nogat's release set candidate-11, was `56771c6` earlier that day and `dbbbdb5` before it: of the modules Hydrograf calls only the tables of `route network --output-dir` change, now `hydrolog_node-hydrograph_<id>.csv` (Nogat DEV-19.21), with the description of a node's `id` in `hydrolog-network/1`; Hydrolog's extras pin Obserwator `4bf0ce3`, its copy of Nogat's error registry is that of standard 1.1 (`STANDARD_VERSION` of `_errors.py`), and the envelope copy is the same). 2026-11-21 (the pin `dbbbdb5`, Hydrolog 0.9.0.dev5, the development pin of the release round of 2026-11-21; Hydrograf 0.5.0 to 0.5.2 pinned Hydrolog's tags, 0.5.2 `v0.8.1` of Nogat's release set candidate-10: the equal-area slope `flow_path_equal_area_slope_m_per_m` handed over and read by Lutz as Jg with L the longest flow path, Snyder's L the longest flow path, Euler II from the PMAXTP depth-duration curve without `peak_position`, the whole-step checks of a design storm, Hydrolog's refusals and notices, `formula_versions` and `hydrolog_version`, the constants of 0.9.0, the envelope copy of Nogat `2bbb507`). 2026-11-15 (the pin `3ce7ee8` of Nogat's release set candidate-5, was `e5df06d`: of the modules Hydrograf calls only a docstring of `routing/network.py` changes, and the envelope copy is the same). 2026-11-15 (the pin `e5df06d` of Hydrolog's `develop`, 0.8.0.dev0 as set on 2026-11-14, after `9e2cb61` of Nogat's release set candidate-4: of the modules Hydrograf calls only two docstrings change). 2026-11-14 (the pin `9e2cb61` of Nogat's release set candidate-4, was `930915d`: the modules Hydrograf calls are unchanged; it reads the same envelope copy as Hydrograf and routes a flat reach as linear reservoirs). 2026-11-14 (audit against the code of 2026-11-14: the exchange format is Hydrograf's `MorphometricParameters` handed in the keys of Hydrolog's `WatershedParameters`; the provider lines of every hand-off (PMAXTP, G, SG) and the envelope copy of Nogat `b29eada`; the interpolation of the PMAXTP provenance; tc through `WatershedParameters.calculate_tc`, no `ConcentrationTime`; the Hydrolog imports of every module; the 27 probabilities; the inputs of the urban regression; `trace_main_channel`). 2026-11-11: the network hand-off with every control point a node, `J…` at a confluence and `P…` elsewhere, numbered from the closing section upward, the outlet `O` and the names and `node_provenance`; a second instance and a review instance run `930915d` with `develop` `a46adb4`; the names of the network hand-off after the two kinds of [ADR-080](../decisions/0080-network-delineation-at-control-points.md), and Hydrolog's `3aab136`; 2026-11-10: the hand-off of a network, ADR-080; Hydrolog `930915d` of `develop`, the release set candidate-3 of Nogat; was `759d7ef` of candidate-2, before it `4fad769`, the TR-55 rows of Hydrograf's covers and water at CN 98, which production then still ran
**Status:** ✅ Zaimplementowane (CP3+)

---

## Cel

Umożliwić łatwą wymianę danych między Hydrografem (analizy przestrzenne GIS) a Hydrologiem (obliczenia hydrologiczne), z możliwością integracji z innymi systemami.

---

## Podział odpowiedzialności

```
┌─────────────────────────────────────────────────────────────────┐
│                         HYDROGRAF                               │
│  Odpowiedzialność: ANALIZY PRZESTRZENNE (GIS)                   │
│                                                                 │
│  - Wyznaczanie zlewni z NMT (CatchmentGraph BFS)                │
│  - Obliczanie parametrów geometrycznych z boundary/cells        │
│  - Obliczanie statystyk wysokości z DEM (zonal_stats)           │
│  - Obliczanie CN z pokrycia terenu (cn_calculator + cn_tables)  │
│  - Opad projektowy: głębokość P [mm] podana przez użytkownika   │
│  - Śledzenie głównego cieku (trace_main_channel)                │
│                                                                 │
│  OUTPUT: JSON zgodny ze schematem WatershedParameters           │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
              ┌───────────────────────────────┐
              │  STANDARYZOWANY FORMAT JSON   │
              │  (WatershedParameters schema) │
              └───────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                         HYDROLOG                                │
│  Odpowiedzialność: OBLICZENIA HYDROLOGICZNE                     │
│                                                                 │
│  - Czas koncentracji (Kirpich, NRCS, Giandotti,                 │
│      FAA, Kerby, Kerby-Kirpich)                                 │
│  - Hydrogramy jednostkowe (SCS, Nash, Clark, Snyder)            │
│  - Transformacja opad→odpływ (splot)                            │
│  - Wskaźniki kształtu zlewni                                    │
│  - Krzywa hipsograficzna                                        │
│  - Hietogramy (Beta, Block; Euler II not used since 0.12.0)      │
│                                                                 │
│  INPUT: WatershedParameters.from_dict(json_data)                │
└─────────────────────────────────────────────────────────────────┘
```

---

## Format wymiany danych

### The morphometry and Hydrolog's `WatershedParameters`

Hydrograf gives the morphometry of a watershed as `MorphometricParameters`
(`backend/models/schemas.py`; `morphometry` of `GET /api/v1/watershed/delineate`; required
`area_km2`, `perimeter_km`, `length_km`, `elevation_min_m`, `elevation_max_m`). Hydrolog's
`WatershedParameters` (0.9.0) requires only `area_km2`; each method checks the fields it
needs (the Tc table below; Lutz's estimation `flow_path_length_km`, `Lc_km`,
`flow_path_equal_area_slope_m_per_m` and `manning_n`). `watershed_parameters()`
(`backend/core/handoff.py`) hands over the values Hydrolog has a key for: `area_km2`,
`perimeter_km`, `length_km`, the elevations, `mean_slope_m_per_m`, `channel_length_km`,
`channel_slope_m_per_m`, `cn`, `runoff_coeff`, `retardance`, `overland_length_km`,
`overland_slope_m_per_m`, `length_to_centroid_km` as `Lc_km`, `manning_n`, `urban_percent`,
`forest_percent`, `flow_path_length_km`, `flow_path_slope_m_per_m` and
`flow_path_equal_area_slope_m_per_m`. The other fields (the shape and relief indices,
`longest_flow_path_km`, `divide_flow_path_km`, `centroid_flow_path_km`, the hydraulic length,
the imperviousness) have no key in Hydrolog, and `source` and `crs` are left to the provenance.

### Przykład JSON (output z Hydrografa)

```json
{
  "name": "Zlewnia potoku X",
  "area_km2": 45.3,
  "perimeter_km": 32.1,
  "length_km": 12.5,
  "elevation_min_m": 150.0,
  "elevation_max_m": 520.0,
  "elevation_mean_m": 340.0,
  "mean_slope_m_per_m": 0.025,
  "channel_length_km": 8.2,
  "channel_slope_m_per_m": 0.045,
  "longest_flow_path_km": 14.2,
  "divide_flow_path_km": 13.8,
  "centroid_flow_path_km": 9.1,
  "cn": 72,
  "source": "Hydrograf",
  "crs": "EPSG:2180"
}
```

---

## Przekazanie do GUI Hydrologa (`nogat-handoff/1`, ADR-068)

GUI Hydrologa („Wczytaj z Hydrografa” w „Hydrogramie zlewni”) czyta kopertę Nogata
`nogat-handoff/1` (kopia: `schemas/nogat/handoff-1.schema.json`) z dokumentem
`hydrolog-network/1`: jedna zlewnia cząstkowa `Z1` (pola `WatershedParameters`,
`length_to_centroid_km` jako `Lc_km`) i wylot `OUT`. Buduje je `backend/core/handoff.py`:

- `GET /api/v1/watershed/delineate` → `handoff`: sama zlewnia, bez opadu i wyniku;
- the job `hydrograph generate` (`POST /api/v1/jobs`) → `handoff`: zlewnia z `runoff` (SCS-CN z użytym
  `tc_min`, n i K Nasha albo L, Lc, Ct, Cp Snydera, L being `flow_path_length_km`; AMC),
  `rainfall` (the user's design depth with the shape of the hietogram: `total_mm`,
  `duration_min`, `alpha` and `beta` of Beta, no `peak_position`; albo własny
  szereg), `timestep_min` i `result` (Qmax, czas do szczytu, objętość, `computed_with` with
  Hydrolog's `version` and the `formula_versions` of the response). Wartości są te, których
  użyło obliczenie, bez zaokrągleń: `hydrograph generate` Hydrologa daje z nich ten sam
  wynik (`backend/tests/unit/test_handoff.py`).

Pochodzenie (`provenance`): zlewnia z Hydrografa z ujściem i polami zmienionymi w trybie
zaawansowanym (pole żądania `morphometry_origin`; bez niego `user`), the rainfall `user`
(with `areal_reduction_factor` when the user gave one, `total_mm` then the reduced depth;
until 0.12.0 a PMAXTP rainfall was `pmaxtp`, ADR-099),
parametry odpływu (metoda tc, estymacja Nasha). W interfejsie: „Kopiuj do Hydrologa” i
„Plik przekazania” pod sekcjami panelu „Zlewnia” (strona w Latarniku).

Nash by Lutz travels as Lutz ([ADR-068](../decisions/0068-handoff-to-hydrolog-built-by-the-api.md), erratum 2026-11-05): the watershed carries Lutz's
inputs `flow_path_length_km` (L), `Lc_km`, `flow_path_equal_area_slope_m_per_m` (Jg),
`manning_n` (0.035), `forest_percent` and `urban_percent` (the land cover shares the computation
used) and the provenance of `runoff` is Hydrolog's own record `{"source": "hydrograf",
"method": "lutz"}`, so Hydrolog opens Nash in Lutz mode and its `uh nash` gives Hydrograf's
n and K; `runoff` keeps them for the recomputation.

Every hand-off carries the top-level `attribution` and `terms_notice` of Nogat DEV-20.6 and
DEV-20.7 ([ADR-083](../decisions/0083-provider-attribution-in-every-product.md), [ADR-085](../decisions/0085-gugik-and-soilgrids-lines-own-files-and-logs.md); the envelope copy of Nogat `2bbb507`): the lines the terms of the
providers of its data require (`backend/core/attribution.py`), left out when there are none.
A hydrograph of the user's design depth carries no rainfall line; one of an own series
exported by Obserwator (`custom_precipitation.derived_from`) carries IMGW-PIB's S and P in
`attribution` and the link to the terms of danepubliczne.imgw.pl in `terms_notice` (`imgw`),
or ČHMÚ's C and CP (`chmu`); a watershed of
Hydrograf's data adds G (GUGiK: NMT, BDOT10k, with the dates of `instance.json` `sources`) and,
with soil groups, SG (SoilGrids) to `attribution`. The hand-offs of a delineation and of a
network carry G (and SG) and no `terms_notice`. Hydrolog shows the lines with the loaded data
and carries them into its own products (since `9537463`, in the pinned 0.9.0).

---

## The hand-off of a network (the job `network delineate`, ADR-080)

The job `network delineate` (`POST /api/v1/jobs`) returns in `handoff` one `nogat-handoff/1` around one
`hydrolog-network/1` holding the whole network, for Hydrolog's „Sieć i trasowanie”
(`build_network_handoff` in `backend/core/handoff.py`). The envelope is the copy of
Nogat's schema, with the optional `node_provenance` (`schemas/nogat/README.md`).

Every control point is a node of the network, the closing section included: `J<n>` at a
confluence (a point drawn to one within 50 m, or a junction the network makes) and `P<n>`
elsewhere. The ids are the network's, numbered by a walk from the closing section upward,
each kind on its own (the closing section is `J1` or `P1`); the request's ids are only the
client's handles and never reach the hand-off.

- **Envelope:** `schema`, `created_at`, `producer` (`hydrograf` and its version),
  `subject` = the closing section's `name`, else `watershed_name` of its place, then „, sieć”
  and the number of subcatchments in parentheses („Kaczawa, sieć (3 zlewnie)”, „…, sieć
  (5 zlewni)”); `provenance.watershed` = `{source: "hydrograf", point: <the closing
  section's node id, J1 or P1>, latitude, longitude, threshold_m2}`, its snapped place and
  the network the points snapped to.
- **Payload:** `name` (= `subject`), `description` („Sieć zlewni do przekroju zamykającego
  J1 (Kaczawa), wyznaczona w Hydrografie: …”: the counts of subcatchments, reaches and
  junctions, and that the rainfall and the reach sections are given in Hydrolog) and
  `nodes`. Each node comes after every node it receives: at each node the trunk (the main
  river, the larger upstream area) first, then the branches by accumulation. For the closing
  section alone at a confluence: `Z1` (headwater, the main river), `Z2` (headwater), `J1`,
  `O`. For the closing section mid-river with a point up a tributary: the main river's
  headwater above the tributary's mouth, the headwater above the point, the point's `P2`,
  `R2` and its przyrzecze, `J1` (the mouth, a junction of the network), `R1` and its
  przyrzecze, `P1` (the closing section), `O`.
- **Subcatchment** (`Z…`): `watershed` in the keys of `WatershedParameters`
  (`watershed_parameters` of its morphometry), with `area_km2` exact to the cell
  (6 decimals), so the subcatchments sum to the closing section's catchment in Hydrolog too;
  `runoff` `{"model": "curve-number"}` with Hydrolog's defaults.
- **Reach** (`R…`): `method` `muskingum-cunge`, `from` (one node), `length_km` (the
  difference of the flow distances of its ends), `slope_m_per_m` (the NMT at its ends);
  no section. A reach whose NMT does not fall (slope 0.0001, „minimum”) is `method`
  `lag`, `from`, `lag_min` = max(1, round(1000 · `length_km` / 0.5 / 60)) instead (ADR-080
  D10a): Hydrolog `930915d` (candidate-3) refused a flat reach at any time step
  (`unstable_timestep`). The pinned 0.9.0 (since `3aab136`, its ADR-0026) routes a reach
  that Muskingum-Cunge cannot grid as linear reservoirs with the warning
  `diffusion_dominated` instead; the hand-off still writes the lag.
- **Junction** (`J…` and `P…`, one per node): `from`, its inflows, the trunk first.
  **Outlet** `O` (was `OUT`): `from` the closing section's node. Hydrolog finds the outlet by
  its type and labels the nodes by their ids, so its canvas shows `J…`, `P…` and `O`.
- **Descriptions** (Polish, at most 500 characters; control characters but the line feed
  become spaces): a headwater „Dopływ do J4 (ciek główny)” (the main river into a node),
  „Dopływ do J4” (another branch) or „Dopływ do P3” (above a `P`), by the node's id only (the
  name of the node's point is the node's own description); przyrzecze „Przyrzecze odcinka R4”,
  each followed by its area; reach „Odcinek od
  J1 do J2: 5,07 km, spadek 0,98 ‰ (NMT)” or „(minimalny)”, a lag followed by „Opóźnienie
  2 min (długość przy 0,5 m/s) zamiast Muskingum-Cunge, …”; a node „Zbieg: Paszówka” (a point
  drawn to a confluence; „Zbieg” without a name or made by the network), „Punkt: Nysa Mała”
  (a `P`; „Punkt” without a name) or „Przekrój zamykający: Kaczawa” (the closing section, at a
  confluence or not; „Przekrój zamykający” without a name).

`node_provenance` has an entry for every subcatchment, reach and junction and none for
`O`; `source` is `"hydrograf"` in each. Hydrolog's GUI reads `element`, `point` and `reach`
(`handoff/mapping.js`) and ignores the other keys:

| Node | Input | Origin parameters |
|---|---|---|
| subcatchment | `watershed` | `element` (`headwater`, `intermediate`), `point` (when it enters the node of a person's point: that node's id, which Hydrolog shows for a headwater as „dopływ do punktu J4”), `reach` (of a przyrzecze), `latitude`, `longitude` (its outlet) |
| reach | `node` | `element` `"reach"`, `length` `"flow_distance"`, `slope` `"nmt"` or `"minimum"`, `upstream_elevation_m` and `downstream_elevation_m` (the NMT at its ends, when known), `vector_length_km` with `vector_source` `"bdot10k"` (when the reach has a BDOT10k check length); a lag (slope `"minimum"`) also `length_km`, `slope_m_per_m`, `method` `"lag"`, `method_reason` `"flat"` and `lag_celerity_m_per_s` 0.5 |
| junction | `node` | `element` (`confluence` for one the network made, `point` for a person's point, `J` or `P`, `outlet` for the closing section), `name` (its point's, when it has one), `at_node` (only when true: the point was drawn to the node), `latitude`, `longitude` |

The hand-off carries no `rainfall`, `timestep_min`, `result`, reach section or `position`.
In Sieć the person sets the rainfall of the network (step „Sieć”) and gives each
Muskingum-Cunge reach its section (Manning's n, width) before the network is routed; Sieć
lays the network out from its structure. The hand-offs of `delineate-watershed` and
`generate-hydrograph` do not change: one subcatchment `Z1` into the outlet `OUT`.

The pin: Hydrograf 0.16.3 pins the tag `v0.20.1`, within `>=0.20.0,<0.21`; Hydrograf 0.16.0 to 0.16.2 pinned the tag `v0.20.0` within the same range; Hydrograf 0.15.0 pinned the tag `v0.19.0`, within `>=0.19.0,<0.20`; Hydrograf 0.13.1 pinned the tag `v0.18.1`, within `>=0.18.0,<0.19`; Hydrograf 0.13.0 pinned the tag `v0.18.0` within the same range; Hydrograf 0.11.0 and 0.12.0 pinned the tag `v0.17.0` (0.17.0), within the range `>=0.17.0,<0.18`: the first release with the
table `cover_cn`, which the curve numbers need; Hydrograf 0.10.0 pinned the tag `v0.16.0` (0.16.0, Nogat's release set v0.11.0), within the range
`>=0.16.0,<0.17`; Hydrograf 0.9.0 pinned `v0.15.0`, within `>=0.15.0,<0.16`; Hydrograf 0.8.3 and 0.8.4 pinned the tag `v0.14.2` (0.14.2, Nogat's release sets candidate-23 of the
release round v0.8.0 and v0.9.0, candidate-24; against `v0.14.1` only the Obserwator pin of its extras moves
to `v3.9.8`, while Hydrograf 0.8.4 pinned Obserwator `v3.10.0` itself; 0.14.2 validates a hand-off against the
copy of Szkarpawa `v0.4.0`, Nogat's current file, not the older copy here), within the unchanged range
`>=0.11.0,<0.15`; Hydrograf 0.8.2 pinned `v0.14.1` (0.14.1, Nogat's release set candidate-22 of the release
round v0.8.0; during the patch the tag `v0.14.0`, against which Hydrograf's suite passed, CI run
48783297083), with the range `>=0.11.0,<0.15` (was `>=0.11.0,<0.12`) and the names Hydrograf imports
since 0.11.1; Hydrograf 0.8.1 pinned `v0.11.1` (0.11.1, Nogat's release set candidate-20), with the names of
the hyetograph Hydrograf imports ([ADR-093](../decisions/0093-english-identifiers.md); on the patch's branch the commit `20b3f67` of Hydrolog's
`hotfix/english-identifiers`); Hydrograf 0.8.0 pinned `v0.11.0` (0.11.0, Nogat's release set candidate-19;
Hydrograf 0.7.3 pinned `v0.10.2`, 0.7.2 pinned `v0.10.1`, 0.7.0 pinned `v0.10.0`, 0.6.1 pinned `v0.9.1`, 0.6.0 `v0.9.0`, 0.5.2 `v0.8.1`) has the
`description` (and `position`) of every node in `hydrolog-network/1`, which a network's
hand-off needs (Hydrolog `46c743f` or later),
and reads the envelope copy of Nogat `2bbb507`, the same file as
`schemas/nogat/handoff-1.schema.json` here (the same SHA-256), with `node_provenance`,
`attribution` and `terms_notice` (since its `cead00a`).
`backend/tests/unit/test_network_endpoint.py` and
`backend/tests/integration/test_network_delineation_db.py` validate the hand-off against
the envelope copy and the pinned Hydrolog's `hydrolog-network/1`.

---

## Zaimplementowane komponenty

### 1. Moduł: `backend/core/morphometry.py`

**Status:** ✅ Zaimplementowane

Funkcje:
- `calculate_shape_indices(area_km2, perimeter_km, length_km)` - wskaźniki kształtu (Kc, Rc, Re, Ff, Cl, W)

Pozostałe parametry (powierzchnia, obwód, długość, wysokości, spadek, ciek główny, wskaźniki rzeźby i drenażu) liczy `build_morph_dict_from_graph()` w `core/watershed_service.py` z grafu zlewni cząstkowych; ciek główny wyznacza `CatchmentGraph.trace_main_channel()`.

### 2. Moduł: `backend/core/morphometry_raster.py`

**Status:** ✅ Zaimplementowane (CP4+)

Obliczenia rastrowe na numpy arrays:
- `gradient_strips`, `compute_slope_from_gradients`, `compute_aspect_from_gradients` - slope
  (Sobel) and aspect of the DEM, strip by strip
- `compute_twi(acc, slope, cellsize)` - Topographic Wetness Index
- `compute_strahler_from_fdir(flw, acc, threshold)` - Strahler order on the flow
  directions of the run

### 3. Moduł: `backend/core/catchment_graph.py`

**Status:** ✅ Zaimplementowane (CP4+)

In-memory graf zlewni (~44k nodes, ~0.5 MB):
- `traverse_upstream(node_idx)` - BFS w górę sieci
- `aggregate_stats(indices)` - agregacja parametrów (area, elevation, slope)
- `trace_main_channel(outlet_idx, upstream_indices)` - śledzenie głównego cieku (do channel_slope)
- `find_catchment_at_point(x, y, threshold, db)` - lokalizacja zlewni cząstkowej (ST_Contains)

### 4. Moduł: `backend/core/watershed_service.py`

**Status:** ✅ Zaimplementowane (CP4+)

Wspólna logika serwisowa:
- `build_morph_dict_from_graph(cg, indices, boundary, ...)` - buduje dict morfometryczny z CatchmentGraph
- `get_stream_info_by_segment_idx(segment_idx, threshold, db)` - info o segmencie po indeksie ([ADR-026](../DECISIONS.md#adr-026-selekcja-oparta-o-poligon-zlewni-2026-02-16))
- `merge_catchment_boundaries(segment_idxs, threshold, db)` - łączenie granic z wygładzaniem (Chaikin, [ADR-032](../DECISIONS.md#adr-032-wygladzanie-granic-zlewni-chaikin-smoothing))

### 5. Schematy Pydantic: `backend/models/schemas.py`

**Status:** ✅ Zaimplementowane

Dodane klasy:
- `MorphometricParameters` - parametry morfometryczne zgodne z Hydrolog
- `HydrographRequest` - request do generowania hydrogramu
- `HydrographResponse` - pełna odpowiedź z hydrogramem
- `PrecipitationInfo` - informacje o opadzie i hietogramie
- `HydrographInfo` - dane hydrogramu (times, discharge, peak, volume)
- `WaterBalance` - bilans wodny (CN, retention, effective rainfall)
- `HydrographMetadata` - metadane obliczeń (tc, metoda, model UH)

### 6. Endpoint: the job `hydrograph generate` (`POST /api/v1/jobs`)

**Status:** ✅ Zaimplementowane

**Plik:** `backend/api/endpoints/hydrograph.py`

**Importy Hydrologa:**
```python
from hydrolog import (
    AMC,
    SCSCN,
    BetaHyetograph,
    BlockHyetograph,
    HydrographGenerator,
    Hyetograph,
    HyetographResult,
    InvalidParameterError,
    NashIUH,
    WatershedParameters,
)
```

**Przepływ danych:**
1. Walidacja parametrów (`precipitation_mm`, `duration_min`) and of the design storm before anything is computed (`_design_storm`): the duration must be a whole number of steps of `timestep_min` (to 1e-9 of it), else 400 `storm_not_whole_steps` (reason `not_multiple`) (Hydrolog ADR-0046); a depth above the envelope of the world's greatest point rainfalls, 422 · D^0.475 mm with D in hours (Jennings 1950; `core/precipitation.py`), is a 400 `validation_error` at `/precipitation_mm` (ADR-099)
2. Transformacja współrzędnych WGS84 → PL-1992
3. Lokalizacja zlewni cząstkowej (CatchmentGraph + ST_Contains)
4. BFS w górę sieci (traverse_upstream)
5. Agregacja statystyk + sprawdzenie limitu 250 km²
6. Budowa granicy zlewni (merge + Chaikin smoothing)
7. Obliczenie CN z pokrycia terenu (land_cover + cn_tables)
8. Budowa dict morfometrycznego (build_morph_dict_from_graph)
9. Opad: the user's design depth P of the request, multiplied by the user's own `areal_reduction_factor` when given (ADR-099); Hydrograf holds no precipitation data
10. **Hydrolog:** `WatershedParameters.from_dict()` → `calculate_tc()`
11. **Hydrolog:** Hietogram (`_hyetograph`: Beta of the request's α and β, or Block) → `generate()`
12. **Hydrolog:** `HydrographGenerator` → `generate()`
13. Budowa odpowiedzi JSON, with `computed_with` and `formula_versions` (`core/formula_versions.py`)

A refusal of Hydrolog (`InvalidParameterError`) becomes a problem document through `refusal()` of `core/hydrolog_refusals.py` (below).

**Parametry wejściowe:**
- `latitude`, `longitude` - współrzędne WGS84
- `precipitation_mm` - the design rainfall depth P [mm] the user enters for the duration (> 0; required with `duration_min` unless `custom_precipitation` is given)
- `duration_min` - czas trwania opadu [min] (> 0, ≤ 4320 = 72 h; the GUI offers 5 min to 72 h)
- `areal_reduction_factor` - the user's own areal reduction factor (0 < ARF ≤ 1, optional), which multiplies P
- `timestep_min` - krok czasowy (default: 5 min, 1–60): the duration of a design storm must be a whole number of steps
- `tc_method` - metoda tc: kirpich, nrcs, giandotti, faa, kerby, kerby_kirpich
- `hyetograph_type` - typ hietogramu: beta, block
- `uh_model` - model hydrogramu jednostkowego: scs, snyder, nash
- `nash_estimation` - metoda estymacji Nash IUH: from_lutz, from_urban_regression
- `snyder_ct` - współczynnik opóźnienia Snydera (default: 1.5)
- `snyder_cp` - współczynnik szczytu Snydera (default: 0.6)
- `tc_runoff_coeff` - współczynnik spływu C metody FAA (0 < C ≤ 1, z tab. I FAA 1970, AC 150/5320-5B); wymagany dla `faa`, nigdy nie liczony z CN
- `tc_retardance` - współczynnik oporu N Kerby'ego (0,02–0,8, tabela Kerby'ego / TxDOT HDM); wymagany dla `kerby` i `kerby_kirpich`, bez wartości domyślnej
- `morphometry` - morfometria (tryb zaawansowany), w tym `flow_path_length_km`, `flow_path_slope_m_per_m`, `flow_path_equal_area_slope_m_per_m`, `overland_length_km`, `overland_slope_m_per_m`

**Ograniczenia:**
- Maksymalna powierzchnia zlewni: 250 km² (limit metody SCS-CN)

### 7. Endpoint: `GET /api/v1/hydrograph/scenarios`

**Status:** ✅ Zaimplementowane

Zwraca dostępne kombinacje parametrów hydrogramu (`max_duration_min`, `tc_methods`, `hyetograph_types`, `uh_models`, `snyder_defaults`, `nash_estimation_methods`, `amc`, `custom_precipitation_max_steps`, `area_limit_km2`); the route is in `api/endpoints/hydrograph.py`.

### 8. Rozszerzenie endpointu watershed

**Status:** ✅ Zaimplementowane

Endpoint `/api/v1/watershed/delineate` zwraca teraz `morphometry` w odpowiedzi.

### 9. Skrypt: `scripts/analyze_watershed.py`

**Status:** ✅ Zaimplementowane

Skrypt CLI do pełnej analizy zlewni (offline). Używa rozszerzonych importów Hydrologa:
```python
from hydrolog import (
    SCSCN,
    BetaHyetograph,
    HydrographGenerator,
    SCSUnitHydrograph,
    WatershedParameters,
)
```

---

## Moduły Hydrografa korzystające z Hydrologa

Every name comes from `hydrolog` itself, its public API (Nogat AGI-7.1); the tests also use the
builders of `hydrolog.testing`.

| Moduł | Importy z Hydrologa | Zastosowanie |
|-------|---------------------|--------------|
| `api/endpoints/hydrograph.py` | `InvalidParameterError`, `WatershedParameters`, `BetaHyetograph`, `BlockHyetograph`, `Hyetograph`, `HyetographResult`, `AMC`, `SCSCN`, `HydrographGenerator`, `NashIUH` | Endpoint API generowania hydrogramu; tc through `WatershedParameters.calculate_tc` |
| `core/hydrolog_notices.py` | `NOTICES` | Hydrolog's warnings of a hydrograph as the `notices` of its response, in Polish (E5b-06): a warning of Hydrolog is a `Warning` with `code()` and `details` whose code `NOTICES` lists, since its class `HydrologWarning` is only in the private `hydrolog._warnings` |
| `core/hydrolog_refusals.py` | `InvalidParameterError` | Hydrolog's refusals of a formula's inputs as problem documents by the standard's reasons (`refusal`) |
| `core/formula_versions.py` | `FormulaSpec`, the specs of `hyetograph`, `concentration`, `cn_lookup`, `cover_cn`, `scs_cn`, `unit_hydrograph`, `snyder_uh`, `nash_iuh`, `convolution`, `EQUAL_AREA_SLOPE` | The `formula_versions` of a hydrograph, of a delineated watershed and of the hand-off's `result.computed_with` (Nogat CMP-2.8) |
| `core/divide_flow_path.py` | `equal_area_slope`, `InvalidParameterError` | The equal-area slope of the profile of the longest flow path, Lutz's Jg (`profile_equal_area_slope`) |
| `scripts/analyze_watershed.py` | `WatershedParameters`, `BetaHyetograph`, `SCSCN`, `HydrographGenerator`, `SCSUnitHydrograph` | Skrypt CLI pełnej analizy |
| `core/cn_tables.py` | `AMC`, `SCSCN`, `cover_curve_number` | The CN of the land cover rows from Hydrolog's table of the BDOT10k classes ([ADR-097](../decisions/0097-one-rule-of-soil-group-and-curve-number.md)), the AMC conversion |
| `core/land_cover.py` | `calculate_weighted_cn` | The area-weighted CN of a watershed |
| `core/point_info.py` | `AMC`, `SCSCN` | The CN of a point at AMC I and III |
| `scripts/export_catchment_parameters.py` | `AMC` | The export of the catchment parameters |

---

## Lista zmian - podsumowanie

### Hydrograf (CP3+)

| Plik | Zmiana | Status |
|------|--------|--------|
| `backend/pyproject.toml` | + hydrolog (tag `v0.20.1`, range `>=0.20.0,<0.21`, Hydrograf 0.16.3; the tag `v0.20.0` in Hydrograf 0.16.0 to 0.16.2; the tag `v0.19.0` in Hydrograf 0.15.0; the tag `v0.18.1` in Hydrograf 0.13.1; the tag `v0.18.0` in Hydrograf 0.13.0; the tag `v0.17.0` in Hydrograf 0.11.0 and 0.12.0; the tag `v0.16.0` in Hydrograf 0.10.0; the tag `v0.15.0` in Hydrograf 0.9.0; the tag `v0.14.2` in Hydrograf 0.8.3 and 0.8.4 within `>=0.11.0,<0.15`; the tag `v0.14.1` in Hydrograf 0.8.2; during its work the tag `v0.14.0`; the tag `v0.11.1` in Hydrograf 0.8.1 within `>=0.11.0,<0.12`; during its work the commit `20b3f67` of `hotfix/english-identifiers`; the tag `v0.11.0` in Hydrograf 0.8.0; the tag `v0.10.2` in Hydrograf 0.7.3 within `>=0.10.0,<0.11`; the tag `v0.10.1` in Hydrograf 0.7.2; the tag `v0.10.0` in Hydrograf 0.7.0; during its round the commit `d65472b` of `chore/release-0.10.0`, Nogat's release set candidate-16; the tag `v0.9.1` in Hydrograf 0.6.1; during its round the commit `1b25a91` of `hotfix/0.9.1`; the tag `v0.9.0` in Hydrograf 0.6.0; during its round the commits `dbbbdb5` and `64f6e21` of `develop`; was the tag `v0.8.1` in Hydrograf 0.5.2, v0.6.3 before [ADR-060](../decisions/0060-pin-producer-heads-by-commit.md)) | ✅ |
| `backend/core/morphometry.py` | `calculate_shape_indices` (wskaźniki kształtu) | ✅ |
| `backend/core/morphometry_raster.py` | Obliczenia rastrowe (slope, aspect, TWI, Strahler) | ✅ |
| `backend/core/catchment_graph.py` | In-memory graf, BFS, trace_main_channel | ✅ |
| `backend/core/watershed_service.py` | build_morph_dict_from_graph, boundary smoothing | ✅ |
| `backend/core/cn_calculator.py` | Obliczanie CN z Kartografa (HSG + land cover) | ✅ |
| `backend/core/cn_tables.py` | Tablice CN dla BDOT10k + BUBD | ✅ |
| `backend/core/land_cover.py` | CN z tabeli land_cover (spatial intersection) | ✅ |
| `backend/models/schemas.py` | 7 klas Pydantic (MorphometricParameters, etc.) | ✅ |
| `backend/api/endpoints/watershed.py` | Unified endpoint — tryb precomputed (snap-to-stream + BFS) i precise (pyflwdir on-the-fly), morphometry w response ([ADR-050](../DECISIONS.md#adr-050-unified-delineate-watershed-endpoint)) | ✅ |
| `backend/api/endpoints/hydrograph.py` | Endpoint hydrogramu (CatchmentGraph BFS) | ✅ |
| `backend/api/main.py` | + router hydrograph | ✅ |
| `backend/api/endpoints/network.py`, `backend/core/handoff.py` | the command `network delineate` and `build_network_handoff`: the hand-off of a network ([ADR-080](../decisions/0080-network-delineation-at-control-points.md)) | ✅ |
| `backend/scripts/analyze_watershed.py` | Skrypt CLI pełnej analizy z Hydrologiem | ✅ |
| `backend/tests/unit/test_morphometry.py` | Testy wskaźników kształtu | ✅ |
| `backend/tests/integration/test_hydrograph.py` | Testy integracyjne endpointu | ✅ |

### Hydrolog

| Plik | Zmiana | Status |
|------|--------|--------|
| `hydrolog/morphometry/watershed_params.py` | WatershedParameters | ✅ |
| `hydrolog/morphometry/geometric.py` | + `from_dict()` | ✅ |
| `hydrolog/morphometry/terrain.py` | + `from_dict()` | ✅ |

---

## Uwaga: channel_slope vs stream_length vs flow_path

Od [ADR-029](../DECISIONS.md#adr-029-wyznaczanie-glownego-cieku-w-catchmentgraph-trace_main_channel) rozróżniamy dwa pomiary długości cieków:

- **`aggregate_stats()["stream_length_km"]`** = suma długości CAŁEJ sieci cieków (do drainage density)
- **`trace_main_channel()`** = długość GŁÓWNEGO cieku (do channel_slope i tc)

Różnica może wynosić 2-10x. Channel slope MUSI być obliczany z głównego cieku.

### Ścieżki spływu (flow path tracing)

Od migracji 023 dostępne są dodatkowe parametry długościowe oparte na ścieżkach spływu:

- **`longest_flow_path_km`** — najdłuższa ścieżka spływu w zlewni (hydraulic length). Agregacja `max_flow_dist_m` z subcatchments przez CatchmentGraph. Geometria dostępna jako `longest_flow_path_geojson`
- **`flow_path_equal_area_slope_m_per_m`** — the equal-area slope of the longitudinal profile of the same D8 path as `flow_path_length_km` (Lutz's Jg, Hydrolog ADR-0053): `profile_equal_area_slope` (`core/divide_flow_path.py`) takes the path's cells from its end up to its head, each at its flow distance from the end and its elevation on the filled DEM `dem_mosaic_02_filled` that the pipeline saved (read at request time by `compute_flow_paths`, beside the flow-path rasters; `cells.dem` of `core/cell_parameters.py` for a network element and the export), and Hydrolog's `equal_area_slope` gives S = 2A/L², A the trapezoid area of the profile above the elevation of its first point (the end cell below the outlet, or the cell above it when that one has no value), L its flow length; to 6 decimals. `null` without the saved filled DEM (or off the grid of the labels), for a gap in the profile, or for a profile without positive area (Hydrolog's `positive_area`), never 0
- **`divide_flow_path_km`** — najdłuższa droga spływu od granicy zlewni do ujścia: największa odległość spływu (`stream_distance.tif`) w komórkach granicy zlewni (komórki jej zlewni cząstkowych z rastra `dem_mosaic_10_subcatchments_<próg>.tif` z sąsiadem poza zlewnią) minus baza ujścia jak dla `longest_flow_path_km`, więc nigdy od niej dłuższa (`core/divide_flow_path.py`). `null`, gdy zaczyna się w komórce początkowej najdłuższej drogi spływu (to ta sama droga). Geometria `divide_flow_path_geojson` po kierunkach spływu D8 tylko do pierwszej komórki wspólnej z najdłuższą drogą spływu (dalej drogi D8 się pokrywają); właściwości `length_km` (cała droga) i `own_length_km` (pokazany odcinek). Nie wchodzi do Tc
- **`centroid_flow_path_km`** — odległość spływu z centroidu zlewni do ujścia. Point sampling `stream_distance.tif` na centroidzie. Dostępny dla modeli izochron (wewnętrzny, ukryty w GUI)

---

## Metody czasu koncentracji (Tc)

Tc liczy wyłącznie Hydrolog: `_calculate_tc` (`api/endpoints/hydrograph.py`) buduje `WatershedParameters.from_dict` z morfometrii (obszar użyty w obliczeniu, CN użyty w obliczeniu) i współczynnika metody z żądania i woła `calculate_tc(tc_method)`. Każda metoda bierze pola, które definiuje jej źródło, bez zastępników:

| Metoda | Klucz API | Pola zlewni (Hydrolog) | Z żądania | Źródło |
|--------|-----------|------------------------|-----------|--------|
| Kirpich | `kirpich` | `flow_path_length_km`, `flow_path_slope_m_per_m` | — | Kirpich 1940 (za Fang i in. 2005) |
| NRCS (lag) | `nrcs` | `flow_path_length_km`, `mean_slope_m_per_m`, `cn` | — | NEH 630 rozdz. 15 |
| Giandotti | `giandotti` | `channel_length_km`, `elevation_min_m`, `elevation_mean_m`, `area_km2` | — | Giandotti 1934 (za Grimaldi i in. 2012) |
| FAA | `faa` | `overland_length_km`, `overland_slope_m_per_m`, `runoff_coeff` | `tc_runoff_coeff` → `runoff_coeff` | FAA 1970, AC 150/5320-5B, rys. 7 i tab. I |
| Kerby | `kerby` | `overland_length_km`, `overland_slope_m_per_m`, `retardance` | `tc_retardance` → `retardance` | Kerby 1959; TxDOT HDM |
| Kerby-Kirpich | `kerby_kirpich` | `retardance`, `overland_*`, `flow_path_*` (koryto = `flow_path_length_km − overland_length_km`) | `tc_retardance` → `retardance` | Roussel i in. 2005; Cleveland i in. 2012 (TxDOT 0-6382-P1) |

**Pola zlewni** mierzy preprocessing ([ADR-070](../decisions/0070-flow-path-heads-measured-in-preprocessing.md)): `flow_path_length_km` (= `hydraulic_length_km`, najdłuższa droga spływu od punktu zlewni najdalszego hydraulicznie – zwykle na dziale wodnym, ale może leżeć na grzbiecie wewnątrz zlewni – do ujścia), `flow_path_slope_m_per_m` ((wysokość jej początku − wysokość ujścia) / długość), `overland_length_km` i `overland_slope_m_per_m` (odcinek od jej początku do pierwszej komórki sieci cieków progu wyznaczenia). Pole, którego nie da się zmierzyć, jest puste, nie 0 ani wartością domyślną; tryb zaawansowany może je podać.

**Brak danych:** Hydrologowy `InvalidParameterError` z `details.reason` `missing_field` staje się 400 `validation_error` z `details` `{"reason": "missing_field", "method": …, "missing": […]}` (nazwy pól morfometrii albo opcji żądania `tc_runoff_coeff`, `tc_retardance`) i komunikatem „Czas koncentracji metodą … wymaga: …” (`tc_inputs_missing`). Usunięte: wybór pól po stronie Hydrografu (długość hydrauliczna podstawiana pod `length_km`, spadek cieku dla Kirpicha, średni spadek terenu dla FAA i Kerby'ego, C z CN, N 0,4, długość BDOT10k i „L_max − L_k” w Kerby-Kirpich) oraz opcja żądania `tc_overland_length_km` (odcinek powierzchniowy podaje się razem ze spadkiem w `morphometry`).

**Przekazanie ([ADR-068](../decisions/0068-handoff-to-hydrolog-built-by-the-api.md)):** zlewnia niesie `flow_path_*` i `overland_*` (gdy niepuste) oraz `runoff_coeff`/`retardance` metody, która ich użyła; `runoff` niesie `tc_method` bez `tc_min`, więc Hydrolog liczy tc ponownie; `provenance.runoff.tc_min` zostaje do porównania.

---

## Typy hietogramów

| Typ | Klucz API | Parametry | Opis |
|-----|-----------|-----------|------|
| Beta | `beta` | `hyetograph_alpha` (default: 2.0), `hyetograph_beta` (default: 5.0) | Rozkład beta — elastyczny kształt, peak zależny od alpha/beta |
| Block | `block` | brak | Opad jednostajny (stała intensywność) |
| Euler II | — | — | Not offered since 0.12.0 (ADR-099): Euler type II of ATV-DVWK-A 118 needs a depth-duration curve, which a single depth does not give; a user may enter an Euler II storm as an own series |

Every hyetograph cuts the storm into n = D/Δt whole steps (Hydrolog ADR-0046): Hydrograf refuses a duration that is not a whole number of steps before it computes anything (400 `storm_not_whole_steps`, reason `not_multiple`).

---

## Estymacja parametrów Nash IUH

| Metoda | Klucz API | Parametry wymagane | Uwagi |
|--------|-----------|---------------------|-------|
| Lutz (domyślna) | `from_lutz` | `flow_path_length_km` (L), `length_to_centroid_km` (Lc, along the main channel), `flow_path_equal_area_slope_m_per_m` (Jg); `forest_percent`, `urban_percent` | Lutz (1984) after KZGW 2017, eq. 6.17 (Hydrolog ADR-0053: L the longest flow path to the divide, Jg the equal-area slope of its profile; was `channel_length_km` and `channel_slope_m_per_m` until Hydrolog 0.8.x); missing → 422 `lutz_parameters_missing` (reason `missing_morphometry`). Manning's n 0.035 (`LUTZ_MANNING_N`), W = share of forest (`las`), U = share of urbanised land (`zabudowa_mieszkaniowa`, `zabudowa_przemysłowa`, `droga`) from the land cover of the delineation, 0 without it; `area_km2` passed too. The hand-off carries `manning_n`, `forest_percent` and `urban_percent` in the watershed and `{"source": "hydrograf", "method": "lutz"}` as the provenance of `runoff`, so Hydrolog reopens Nash by Lutz ([ADR-068](../decisions/0068-handoff-to-hydrolog-built-by-the-api.md), erratum 2026-11-05) |
| Regresja zurbanizowana | `from_urban_regression` | `area_km2`, the imperviousness of the land cover as `urban_fraction` (0 without it), the effective rainfall and its duration of SCS-CN | Rao et al. (1972); the response gives the values in `nash_urban_fraction`, `nash_effective_precip_mm`, `nash_duration_h` |

**Removed 2026-11-05:** the estimation from the time of concentration (`nash_estimation: "from_tc"`, `NashIUH.from_tc()`, deprecated in Hydrolog since 0.6.2 and announced for removal in 1.0.0) and the request field `nash_n` it used. The relation $t_{lag} = 0.6·T_c$ of the SCS hydrograph has no ground in the Nash cascade, so Hydrograf no longer offers it: a request with `from_tc` gets 400 `validation_error` at `/body/nash_estimation` with the allowed values, `GET /api/scenarios` lists only `from_lutz` and `from_urban_regression`, and no Nash estimation computes Tc.

---

## Snyder Unit Hydrograph

**Model:** `uh_model: 'snyder'`

**Parametry:**
- `snyder_ct` — współczynnik opóźnienia (default: 1.5). Zależy od charakterystyki retencji zlewni
- `snyder_cp` — współczynnik szczytu (default: 0.6). Wpływa na wysokość szczytu hydrogramu

**Wymagane dane morfometryczne (z `morph_dict`):**
- `flow_path_length_km` — L, the longest flow path, to the divide (Hydrolog ADR-0043; `channel_length_km`, the main channel, until Hydrolog 0.8.x)
- `length_to_centroid_km` — odległość od ujścia do centroidu zlewni wzdłuż cieku

Missing → 422 `snyder_parameters_missing` (reason `missing_morphometry`).

**Implementacja:** `backend/api/endpoints/hydrograph.py`

**Hydrolog 0.8.0.dev0 ([ADR-060](../decisions/0060-pin-producer-heads-by-commit.md); numbered 1.0.0.dev0 until 2026-11-14):** `HydrographGenerator` builds the Snyder unit hydrograph for a duration equal to the time step (the duration correction of Snyder: `tLR = tL + 0.25 (D - tD)`, `tpR = tLR + D/2`, `qpR = qp tL / tLR`), not for the standard duration `tD = tL/5.5` as 0.6.3 did. Measured on the endpoint at a time step of 5 minutes (three catchments, six concentration-time methods, three hyetograph types): the peak is 11 to 12% higher, comes 25 to 70 minutes earlier, and the volume is the same. The SCS and Nash unit hydrographs give the numbers they gave before.

**Hydrolog 0.9.0 (from `dbbbdb5`, 0.9.0.dev5):** Snyder's L and Lutz's L and Jg as above; Euler II from the depth-duration curve; Kirpich's metric constant the exact 3.97560 (= 0.0078·(1000/0.3048)^0.77; was 3.981, −0.136 %), NRCS's SI constant 0.0141466 (= 100/7068.86; was 0.01416, −0.095 %); the SCS unit hydrograph's applicability ends at 51.8 km² (20 mi²; was 52).

**Dostępne modele hydrogramu jednostkowego:**
- `scs` — SCS Unit Hydrograph (domyślny)
- `snyder` — Snyder Unit Hydrograph
- `nash` — Nash IUH (Instantaneous Unit Hydrograph)

---

## TODO / Przyszłe rozszerzenia

1. ~~Obliczanie CN z pokrycia terenu~~ ✅ Zaimplementowane (cn_tables + cn_calculator + land_cover)

2. ~~Dodatkowe metody tc~~ ✅ Zaimplementowane (FAA, Kerby, Kerby-Kirpich — Hydrolog v0.6.3)

3. **Eksport wyników** - eksport hydrogramu do CSV/Excel

4. **Podwójna analiza NMT** - analiza z/bez obszarów bezodpływowych (backlog)

---

## Przykład użycia API

### Generowanie hydrogramu

```bash
curl -X POST http://localhost:8000/api/v1/jobs \
  -H "Content-Type: application/json" \
  -d '{
    "command": "hydrograph generate",
    "options": {
      "latitude": 52.23,
      "longitude": 21.01,
      "precipitation_mm": 45.0,
      "duration_min": 60,
      "tc_method": "kirpich",
      "hyetograph_type": "beta"
    }
  }'
```

The job answers `202`; `GET /api/v1/jobs/<id>/result` gives, once it has ended, the envelope
`{status, result, notices}` whose `result` is the document below, with `schema` first.

### Przykładowa odpowiedź

```json
{
  "watershed": {
    "boundary_geojson": {...},
    "outlet": {"latitude": 52.23, "longitude": 21.01, "elevation_m": 150.0},
    "area_km2": 45.3,
    "hydrograph_available": true,
    "morphometry": {
      "area_km2": 45.3,
      "perimeter_km": 32.1,
      "length_km": 12.5,
      "elevation_min_m": 150.0,
      "elevation_max_m": 520.0,
      "elevation_mean_m": 340.0,
      "mean_slope_m_per_m": 0.025,
      "channel_length_km": 8.2,
      "channel_slope_m_per_m": 0.045,
      "longest_flow_path_km": 14.2,
      "divide_flow_path_km": 13.8,
      "centroid_flow_path_km": 9.1,
      "flow_path_length_km": 14.2,
      "flow_path_slope_m_per_m": 0.0261,
      "cn": 72,
      "source": "Hydrograf",
      "crs": "EPSG:2180"
    },
    "longest_flow_path_geojson": {"type": "Feature", "geometry": {"type": "LineString", "coordinates": ["..."]}}
  },
  "precipitation": {
    "source": "depth",
    "design_depth_mm": 45.0,
    "areal_reduction_factor": null,
    "total_mm": 45.0,
    "duration_min": 60.0,
    "timestep_min": 5.0,
    "times_min": [5, 10, 15, "..."],
    "intensities_mm": [3.74, 8.11, 9.13, "..."]
  },
  "hydrograph": {
    "times_min": ["...", 20, 25, 30, "..."],
    "discharge_m3_per_s": ["...", 0.12, 0.50, 1.27, "..."],
    "peak_discharge_m3_per_s": 36.9,
    "time_to_peak_min": 100.0,
    "total_volume_m3": 232873
  },
  "water_balance": {
    "total_precip_mm": 45.0,
    "total_effective_mm": 5.14,
    "runoff_coefficient": 0.114,
    "cn_used": 72,
    "retention_mm": 98.8,
    "initial_abstraction_mm": 19.8
  },
  "metadata": {
    "tc_min": 124.8,
    "tc_method": "kirpich",
    "hyetograph_type": "beta",
    "uh_model": "scs"
  },
  "computed_with": {"tool": "hydrolog", "version": "0.17.0", "formula_versions": {...}},
  "formula_versions": {"beta_hyetograph": 1, "cover_cn": 1, "equal_area_slope": 1, "kirpich": 1, "scs": 1, "scs_cn_retention": 1, "scs_cn_runoff": 1, "tr55_cn": 1, "uh_convolution": 1}
}
```

The response also carries `handoff` (above) and the provider lines `attribution` and
`terms_notice` (`core/attribution.py`): G and SG of the watershed's data, and the lines of an
own series exported by Obserwator (IMGW-PIB's S, P and the link to its terms, or ČHMÚ's).

It also carries `notices` (E5b-06): the warnings Hydrolog gave while it computed the
hydrograph (`outside_applicability`, a value outside the applicability range of a formula,
`outside_typical_range` up to Hydrolog 0.8.x, and `outside_unverified_range`, outside a
typical range without a published source), each `level`, `code` and a Polish `message` from
their details, e.g. „Hydrogram jednostkowy SCS: powierzchnia zlewni = 100 km² – powyżej
zakresu stosowania 0–51,8 km². Wynik może być niewiarygodny.” or „…– powyżej typowego
zakresu …, który nie ma opublikowanego źródła i czeka na weryfikację. Wynik może być
niewiarygodny.”. One `warnings.showwarning` hook of the API (`core/hydrolog_notices.py`, put
in by the lifespan after the log starts) collects them into a list of the request's context
and passes every warning on to the log; the hydrograph's Hydrolog computations hold numba's
compiler lock (E5b-08), so a numba compile never takes them away from the hook.

`computed_with` names the installed Hydrolog and its version (`hydrolog_version()` of
`core/handoff.py`), and `formula_versions` the `formula_version` of each of Hydrolog's
formulas the hydrograph depends on, by the name of its spec, sorted (Nogat CMP-2.8;
`formula_versions(hydrograph_specs(...))` of `core/formula_versions.py`): the hyetograph of a
design storm, the SCS-CN retention and runoff, the
AMC conversion for AMC I and III, the time of concentration and the SCS unit hydrograph,
Snyder's lag and curve or Nash's IUH with Lutz's or the urban estimation, and the
convolution; on the full path joined by those of the delineated watershed. A watershed
(`GET /api/v1/watershed/delineate`, `watershed.formula_versions`) carries `tr55_cn` for a CN of
its land cover and `equal_area_slope` for a measured Jg (`watershed_specs`). The hand-off's
`result.computed_with` carries the same `version` and `formula_versions`.

A refusal of Hydrolog, `InvalidParameterError` with `details.reason` of Nogat's computation
standard (CMP-3.1, CMP-3.2), becomes a 400 `validation_error` with the same `reason` and the
`formula`, `constraint` or `option` it names (`refusal()` of `core/hydrolog_refusals.py`):
`outside_physical_range` of an input (`formula_input_outside_physical_range`, its value and
range) or of a physical condition between inputs (`formula_physical_condition`),
`invalid_type` (`formula_input_invalid_type`) and `precondition_failed`
(`formula_precondition_failed`), the two conditions with Hydrolog's statement of them; Lutz's
Lc ≤ L (`lutz_centroid_beyond_length`), U + W ≤ 100 (`lutz_shares_over_area`) and
Kerby–Kirpich's flow path longer than its overland segment
(`kerby_kirpich_overland_not_shorter`) have Polish sentences of their own. Any other refusal
keeps Hydrolog's message as `invalid_parameters`.

---

## Repozytorium Hydrologa

- **GitHub:** https://github.com/Daldek/Hydrolog.git
- **Tag:** `v0.20.1`, pinned by Hydrograf 0.16.3; `v0.20.0`, pinned by Hydrograf 0.16.0 to 0.16.2; `v0.19.0`, pinned by Hydrograf 0.15.0; `v0.18.1`, pinned by Hydrograf 0.13.1; `v0.18.0`, pinned by Hydrograf 0.13.0; `v0.17.0` (commit `914925c`), pinned by Hydrograf 0.11.0 and 0.12.0; Hydrograf 0.10.0 pinned the tag `v0.16.0` (on GitHub, tag object `e4dbd43`, commit `df37f7f`; Hydrograf 0.9.0 pinned the tag `v0.15.0`; Hydrograf 0.8.3 and 0.8.4 pinned the tag `v0.14.2`, tag object `7f83e03`, commit `d4a6cee`; Hydrograf 0.8.2 pinned the tag `v0.14.1`, tag object `1158e3c`, commit `a036f97`; Hydrograf 0.8.1 pinned the tag `v0.11.1`, commit `ef65601`; Hydrograf 0.8.0 pinned the tag `v0.11.0`, commit `fd52b37`; Hydrograf 0.7.3 pinned the tag `v0.10.2`; Hydrograf 0.7.2 pinned the tag `v0.10.1`; Hydrograf 0.7.0 pinned the tag `v0.10.0`, during its round the commit `d65472b` of `chore/release-0.10.0`; Hydrograf 0.6.1 pinned the tag `v0.9.1`, during its round the commit `1b25a91` of `hotfix/0.9.1`)
- **Wersja:** 0.20.1 (tag `v0.20.1`, range `>=0.20.0,<0.21`); it brings Szkarpawa `v0.9.1` and Statystyk `v0.6.1`. 0.20.0 (tag `v0.20.0`) brought Szkarpawa `v0.9.0` and Statystyk `v0.6.0`. 0.19.0 (tag `v0.19.0`, range `>=0.19.0,<0.20`); it brings Szkarpawa `v0.8.1` and Statystyk `v0.5.2`. 0.18.1 (tag `v0.18.1`, range `>=0.18.0,<0.19`), with the pins of 0.18.0. 0.18.0 (tag `v0.18.0`, range `>=0.18.0,<0.19`); it brings Szkarpawa `v0.8.0` and Statystyk `v0.5.0`. 0.17.0 (tag `v0.17.0`, commit `914925cb08734469e9851692679297755671de36`, range `>=0.17.0,<0.18`); it brings Szkarpawa `v0.7.0` and Statystyk `v0.4.0`. 0.16.0 (tag `v0.16.0`, commit `df37f7f8d7a1198c717df0d684c4519aac2fc756`, range `>=0.16.0,<0.17`), pinned by Hydrograf 0.10.0 in Nogat's release set v0.11.0; it brings Szkarpawa `v0.6.0` and Statystyk `v0.3.0`. 0.14.2 (tag `v0.14.2`, commit `d4a6cee4f24b7fd563802372334480a693aa0136`, range `>=0.11.0,<0.15`) was pinned by Hydrograf 0.8.3 from the release round v0.8.0 of 2026-12-11 (Nogat's release set candidate-23) and kept by Hydrograf 0.8.4 in Nogat's release set v0.9.0 (candidate-24): against `v0.14.1` only the Obserwator pin of its extras moves to `v3.9.8` (Hydrograf installs Hydrolog without extras and pins Obserwator itself since 0.8.4); it still brought Szkarpawa `v0.4.0`, Statystyk `v0.2.1` and Meteorolog `v0.1.1`, and Hydrograf's code does not change. 0.14.1 (tag `v0.14.1`, commit `a036f970a22b40f430017cb3b669fbd89453befe`, range `>=0.11.0,<0.15`) was pinned by Hydrograf 0.8.2 from the release round v0.8.0 of 2026-12-11 (Nogat's release set candidate-22; during the patch the tag `v0.14.0`): against `v0.11.1` 0.12.0 removes the deprecated names of the hyetograph and adds the parts of `stats homogeneity` and the short months of `meteo snow`, 0.13.0 moves the framework of its catalog, CLI, MCP server and REST server to Szkarpawa, under which `hydrolog.exceptions`, `hydrolog.catalog.NOTICES` and `hydrolog.nogat_formulas` keep their names, 0.14.0 moves its general statistics to Statystyk and its meteorological statistics to Meteorolog (fifteen commands are deprecated aliases until 0.15.0) with the git dependencies Szkarpawa `v0.4.0`, Statystyk `v0.2.1` and Meteorolog `v0.1.1`, and 0.14.1 installs Obserwator `v3.9.7` in its extras; Hydrograf imports none of the removed or moved names, its code does not change, and its suite passed against `v0.14.0` (CI run 48783297083). 0.11.1 (tag `v0.11.1`, range `>=0.11.0,<0.12`) was pinned by Hydrograf 0.8.1 from the release round of 2026-12-03 (Nogat's release set candidate-20): against `v0.11.0` the hyetograph's module and classes have English names (`precipitation.hyetograph`, `BetaHyetograph`, `BlockHyetograph`, `EulerIIHyetograph`, `Hyetograph`, `HyetographResult`; the former names deprecated aliases until 0.12.0, with the notice `deprecated`), the network document's design rainfall is read under both `hietogram_type` and `hyetograph_type` and written under the new name, and `runoff`, `morphometry`, `time`, `exceptions` and `nogat_formulas` compute as in 0.11.0. 0.11.0 (tag `v0.11.0`) was pinned by Hydrograf 0.8.0 from the release round of 2026-12-01 (Nogat's release set candidate-19): against `v0.10.2` `runoff`, `precipitation`, `morphometry`, `time`, `exceptions` and `nogat_formulas` are those of 0.10.2 and `catalog.NOTICES` gains only `job_cancelled`, the notice of a job of its new REST server, which Hydrograf does not run (0.11.0 adds `hydrolog server`, the REST interface of its catalog, makes its GUI that server's client and installs Obserwator by the tag `v3.5.0` that Hydrograf pins too). 0.10.2 (tag `v0.10.2`, range `>=0.10.0,<0.11`) was pinned by Hydrograf 0.7.3 from the release round of 2026-11-29 (Nogat's release set candidate-18): against `v0.10.1` `runoff`, `precipitation`, `morphometry`, `time`, `exceptions`, `catalog.NOTICES` and `nogat_formulas` are those of 0.10.1 (0.10.2 brings Nogat's GUI kit 1.4.0 and its chart readout over every series to its GUI, the copies of standard 1.4, `_errors.py` with `STANDARD_VERSION` 1.4 and the codes unchanged, and the Obserwator it installs, the tag `v3.3.2` that Hydrograf pins too). 0.10.1 (tag `v0.10.1`) was pinned by Hydrograf 0.7.2 from the release round of 2026-11-28 (Nogat's release set candidate-17): against `v0.10.0` `runoff`, `precipitation`, `morphometry`, `time`, `exceptions`, `catalog.NOTICES` and `nogat_formulas` are those of 0.10.0 (0.10.1 changes only the Obserwator it installs, the tag `v3.3.1` that Hydrograf already pins). 0.10.0 (tag `v0.10.0`) was pinned by Hydrograf 0.7.0 from the release round of 2026-11-25 (during the round the commit `d65472b5cdb54e0e9810728a5ef4f3350e67fd35` of `chore/release-0.10.0`, Nogat's release set candidate-16): against `v0.9.1` `runoff`, `precipitation`, `morphometry`, `time` and `exceptions` are unchanged; `catalog.NOTICES` gains the notice `interval_not_computed` (flow statistics) and `nogat_formulas` the coverage checks of Nogat CMP-6.11 with `FormulaSpec` unchanged. 0.9.1 (tag `v0.9.1`, range `>=0.9.0,<0.10`) was pinned by Hydrograf 0.6.1 from the release round of 2026-11-24 (during the round the commit `1b25a9184c2bfea07eebc4e8088d0b8aaf54a351` of `hotfix/0.9.1`, Nogat's release set candidate-13): against `v0.9.0` only `__version__` and the Obserwator 3.2.1 of its extras change. 0.9.0 (tag `v0.9.0`) was pinned by Hydrograf 0.6.0 from the release set of the release round of 2026-11-21: Lutz's Jg as the equal-area slope, ADR-0053; Snyder's L the longest flow path, ADR-0043; Euler II from a depth-duration curve, ADR-0042; hyetographs of whole steps, ADR-0046; formula specs with `formula_version`; the exact Kirpich and NRCS constants; the SCS unit hydrograph to 51.8 km². During the round Hydrograf pinned commits of Hydrolog's `develop`, last `64f6e219b0199e1ad237c6247e54ac87651c39a7` (0.9.0.dev6, the head in Nogat's release set candidate-11, 2026-11-22; against `56771c6`, pinned earlier that day, it changed only Nogat's error registry of standard 1.1, `_errors.py`'s `STANDARD_VERSION` and the Obserwator pin of its extras; against `dbbbdb5`, the development pin of the round, the modules Hydrograf calls changed only in the tables of `route network --output-dir`, now `hydrolog_node-hydrograph_<id>.csv`). Hydrograf 0.5.0 pinned `v0.8.0`, 0.5.1 and 0.5.2 `v0.8.1`, the latter of Nogat's release set candidate-10. Before the tags: `3ce7ee8` of Nogat's release set candidate-5, 2026-11-15; against `e5df06d` the modules Hydrograf calls change only in a docstring of `routing/network.py`; `e5df06d` was the version set on 2026-11-14, was 1.0.0.dev0; before: `develop` of Nogat's release set candidate-4: station statistics, the admin panel of its GUI, dead code removed, the logging gaps of Nogat DEV-12.5, DEV-12.7 and DEV-20.10 closed; was `930915d` of candidate-3, with the stages W1 and W2 of Hydrolog's network wizard, before it `759d7ef` of candidate-2 and `4fad769`, which added the TR-55 rows that `core/cn_tables.py` uses: water at 98, paved roads with open ditches, residential 1/4 acre, woods–grass; [ADR-075](../decisions/0075-cn-of-soil-cover-complexes.md) amendment 2026-11-09). Against `930915d` the modules Hydrograf calls are unchanged (`time/`, `runoff/` but `nash_iuh.py`, `morphometry/watershed_params.py`, `_ranges.py`, `precipitation/`); `nash_iuh.py` loses `LutzCalculationResult.tp_iuh_min` and `morphometry/terrain.py` `TerrainAnalysis.mean_elevation_from_dem`, neither used here, and `routing/document.py` takes `attribution` and `terms_notice` at the top of a network document. Against `759d7ef` the modules Hydrograf calls change only by additions: `WatershedParameters` gains `nash_parameters` (`NASH_INPUTS` in `_ranges.py`) and the `uh_params` of `HydrographGenerator` an optional `estimated` (default False); `time/concentration.py` and `runoff/cn_lookup.py` are unchanged. Against `4fad769` only the descriptions of `residential_low` and `residential_medium` in `runoff/cn_lookup.py` change; against `1ffcd6b` only `runoff/cn_lookup.py` changes the results of the modules Hydrograf calls
- **Dokumentacja:** `docs/INTEGRATION.md`
- **Instalacja:** zaleznosc w `backend/pyproject.toml` (`[tool.uv.sources]`: `hydrolog = { git = "https://github.com/Daldek/Hydrolog.git", tag = "v0.20.1" }`), instalowana przez `uv sync --locked`; the tag is on GitHub, so every machine resolves it, within the range `hydrolog>=0.16.0,<0.17`; it brings Szkarpawa `v0.6.0` and Statystyk `v0.3.0` as git dependencies pinned by their tags (REL-5.2, REL-5.3, REL-5.6)

---

**Ostatnia aktualizacja:** 2026-12-24
