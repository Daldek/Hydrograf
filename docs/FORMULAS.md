# Formulas of Hydrograf

<!-- Generated from the formula specs by nogat_formulas (CMP-2.6); do not edit. -->

## Tier A

| Formula | Function | Status | Version | Mutation score |
|---|---|---|---|---|

## Tier B

| Formula | Function | Definition | Constants | Convention | Source |
|---|---|---|---|---|---|
| `nmt_overlaps` | `utils.raster_utils.in_precedence` | The sheet that gives the height of a cell several sheets have | – | Day: the date of the flight in GUGiK's index, as Kartograf keeps it; a sheet without one counts as the oldest; Gaps: a height of any sheet before a gap; Sums: none; Order: the newer flight, then the smaller cell (to 1 cm), then the later path; the sheets are returned with the one that wins last | Hydrograf, the pipeline of the computations, 1.1, the mosaic of the sheets |
| `nmt_gaps` | `core.hydrology.fill_internal_nodata_holes` | Heights of the small holes of the terrain model [m] | missing_height = -9999.0 m (Hydrograf, the pipeline of the computations, 1.2, the holes of the terrain model) | Day: none; Gaps: -9999; a gap with 5 or more of its 8 neighbours known is filled, in at most 3 passes, any other stays a gap; Sums: the plain mean of the known neighbours before the pass, not rounded; Order: a height of the file before a filled one | Hydrograf, the pipeline of the computations, 1.2, the holes of the terrain model |
| `slopes_m_per_km` | `core.watershed_service.build_morph_dict_from_graph` | Relief of a watershed over the root of its area and over its perimeter [m/km]; core.network_delineation._element_watershed gives them by the same rule to a watershed closed at its point and to the elements of a network | – | Day: none; Gaps: no height in the watershed gives no index; Sums: metres over kilometres, the same number as per mille, to 4 decimal places; every other slope is in m/m; Order: none | Hydrograf, the pipeline of the computations, 3.4, the indices of the relief |
| `bdot10k_cover` | `scripts.import_landcover.prepare_records` | Land cover, its source and its imperviousness from BDOT10k | – | Day: none; Gaps: a kind the table does not have gets the class of its layer, a layer it does not have the class inny; Sums: the pieces of a polygon cover it exactly, so the areas sum to that of the PT layers; areas on the plane of EPSG:2180; Order: an industrial complex (KUPG) before the cover under it, except water and industrial land; then a park, a sports ground or an airfield (KUKO, KUSK) before grass alone; of two complexes the earlier one | Hydrograf, ADR-074, the categories of the layers and the complexes |
| `cover_shares` | `core.land_cover.summarize_complexes` | Shares of the land covers of a watershed and of assumed soil [%] | – | Day: none; Gaps: land without a soil group takes the groups of the rest of the watershed in their shares and counts as assumed; Sums: area over the area of all the land cover, times 100, to 0.1; the imperviousness is the mean weighted by the area, to 0.001; Order: none | Hydrograf, ADR-097, the soil groups |
| `package_dates` | `scripts.write_instance_info.bdot10k_dates` | Year a package of BDOT10k was made and day it was downloaded | – | Day: the day of the download in UTC, a time without a zone read as UTC; Gaps: a package without metadata counts the day of its file; Sums: none; Order: the year of the edition, then of Last-Modified, then of the newest last_change of the tables | Hydrograf, ADR-085, the years in the line of GUGiK |
| `outline_area` | `core.boundary.boundary_area_km2` | Area of an outline [km2] | – | Day: none; Gaps: none; Sums: on the plane of EPSG:2180, without a correction for its scale (0.9993 on the meridian 19 E); m2 over 1 000 000; Order: none | Hydrograf, the pipeline of the computations, 2.4, the area |
| `soil_groups` | `utils.soil_groups.soil_polygons` | Hydrologic soil groups of an area, on cells of 250 m | – | Day: none; Gaps: 0; the cell takes the group of the nearest cell with one and is marked as assumed; Sums: a cell takes the value at its centre, nothing is averaged; pieces below 50 m2 are left out; Order: the data before the group of soil.default_hsg, which counts only where the whole area has none | Hydrograf, ADR-097, the soil groups |
| `wetland_soils` | `scripts.import_landcover.soils_with_wetlands` | Soil group of the land under a wetland of BDOT10k | – | Day: none; Gaps: none; Sums: the pieces of a soil polygon cover it exactly; Order: the wetland (OIMK) before SoilGrids: group D, not assumed | Hydrograf, ADR-078, the wetlands |
| `rain_series` | `api.endpoints.hydrograph._custom_hyetograph` | Total of a rain series the user gives [mm] | – | Day: a value is the depth of the step that ends at its time, from 0; a daily export of Obserwator keeps the days of its provider, 1440 min each; Gaps: refused, never 0: a missing day, a sum of several days or a flag that is not known; no_phenomenon is 0 mm; Sums: the sum of the depths, not rounded; Order: none | Hydrograf, ADR-099, the series of the user |

## Delegated computations (CMP-1.2)

| Computation | Library | Versions | Smoke case | Test |
|---|---|---|---|---|
| Change of a horizontal system | pyproj (PROJ) | pyproj>=3.6.1 (3.8.0 locked, PROJ 9.8.1) | 52 deg N on the central meridian of EPSG:2180: easting 500000 m, northing from the arc of the meridian, within 1 mm | `tests/unit/test_cmp.py::test_pyproj_puts_a_point_where_the_meridian_arc_says` |
| Area and common part of polygons | shapely (GEOS) | shapely>=2.0.2 (2.2.0 locked, GEOS 3.14.1) | the control case bdot10k_cover: polygons of BDOT10k cut by a complex, by exact arithmetic, within 0.001 m2 | `tests/unit/test_cmp.py::test_a_piece_of_a_provider_s_file_gives_the_expected_result` |
| Area and common part of polygons in the database | PostGIS (ST_Area, ST_Intersection) | PostGIS 3.7 | squares of land cover cut by the boundary of a watershed | `tests/integration/test_land_cover_db.py::test_only_the_part_inside_the_boundary_counts` |
| Value of a grid at a point of another system | rasterio (GDAL warp, nearest) | rasterio>=1.3.9 (1.5.2 locked, GDAL 3.12.2) | the control case soil_groups: the cell of SoilGrids that holds the centre of a cell of 250 m | `tests/unit/test_cmp.py::test_a_piece_of_a_provider_s_file_gives_the_expected_result` |
| Nearest cell with a value | scipy.ndimage.distance_transform_edt | scipy>=1.12.0 (1.18.1 locked) | the control case soil_groups: four gaps and the cell beside each | `tests/unit/test_cmp.py::test_a_piece_of_a_provider_s_file_gives_the_expected_result` |
| Filling of depressions and flow accumulation | pyflwdir | pyflwdir>=0.6,<0.7 (0.6.0 locked) | a basin of 5 by 5 cells fills to its outlet, and all of its cells drain there | `tests/unit/test_cmp.py::test_pyflwdir_fills_a_basin_to_its_outlet` |
