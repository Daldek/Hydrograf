# ADR-097: One rule of soil group and curve number, and no value without data

**Date:** 2026-12-24
**Status:** accepted. Amends [ADR-075](0075-cn-of-soil-cover-complexes.md) (decision 2, the
source of the TR-55 cover; the group and the CN assumed without data; decision 6, the CN from
Kartograf) and [ADR-079](0079-soil-groups-from-the-least-permeable-layer.md) (decision 5).

## Context

The curve number (CN) of a catchment depended on the tool and the path that computed it.
Hydrograf mapped the BDOT10k classes to the covers of TR-55 in its own code, Hydraulik in its
own table with other values (arable land 81 against 75 on group B, transport land 98 against
89). Inside Hydrograf there were two rules: the pipeline intersects the kinds of land cover with
the soil groups, while the CN from Kartograf's data (`analyze_watershed` without a database)
read whole layers, so a commercial district counted as detached houses, and took the soil groups
in their shares of the bounding box, without wetlands.

Missing data gave a number nobody could tell from a computed one. SoilGrids has no data in towns
and on waters; step 5 filled the gap with the nearest group and did not record it (79 % of the
catchment of the Rawa). A watershed without soil data was group B, one without land cover got CN
75, and the CN from Kartograf assumed a whole land cover.

Hydrolog's `cover_curve_number` (formula `cover_cn`) now holds the cover of every BDOT10k class,
the map of ADR-075 class by class, and Hydraulik uses the same table.

## Options considered

The gaps of the soil data:

- **The nearest group, marked and reported (chosen).** The soil of a town continues the soil
  around it, and the reader sees how much of the CN rests on that.
- **Group B or D for urban land:** rejected. NEH 630 chapter 7 classifies disturbed soil by
  its own properties; one group for every town is a guess that hides the data beside it.
- **No CN with any gap:** rejected; most catchments have a gap (0.1 to 5.5 % in the table below).

A watershed without any soil data:

- **No CN until a group is given (chosen).** The request gives the CN (`morphometry.cn`, the
  advanced mode, `--cn`), or the operator the group (`soil.default_hsg`).
- **Group B with a notice, CN 75 with a notice:** rejected. A default in a formula as sensitive
  to the CN as SCS-CN is a result without data.

The CN from Kartograf's data:

- **The same functions in memory (chosen).** The packages have the kinds, so the path can follow
  the rule: it reads them as the import does and overlays them as the query does.
- **Refusing the path:** rejected; the script works without a database only through it.

## Decision

1. **The cover** of a land cover row is Hydrolog's for its BDOT10k class. `core/cn_tables.py`
   (`BDOT10K_CLASS`) names the layer and the attribute value of each `bdot_class`; a source
   that is no class of BDOT10k has no CN, and the log says so. `cover_cn` stands beside
   `tr55_cn` in `formula_versions`.
2. **A gap of the soil data** takes the group of the nearest cell with data
   (`utils/soil_groups.py`), and `soil_hsg.assumed` (migration 008) marks it. The soil under a
   wetland is group D by the map of the wetlands, so it is not assumed there.
3. **The share** of the land cover on assumed soil is `land_cover_stats.hsg_assumed_pct`, a row
   of the panel's section „Grupy glebowe (HSG)” and `lc_without_hsg_pct` of the export. It is
   null for soil groups imported before migration 008. A sliver of the land cover outside
   `soil_hsg` still takes the shares of the rest of the watershed (ADR-075) and counts there.
4. **Without any soil data** step 5 imports no group and the watershed has no CN:
   `weighted_cn`, `cn_value` and `morphometry.cn` are null, the point card says so, and the
   hydrograph is refused (`no_data`, reason `cn_missing`). `soil.default_hsg` (`A` to `D`, by
   default `null`) gives the group of such an area, marked as assumed. The defaults B, 75 and
   the assumed land cover are gone.
5. **The CN from Kartograf** (`core/cn_calculator.py`) reads the packages by kind with the
   complexes, fills the gaps as step 5 does, makes the wetlands D and goes through the same
   summary. It reads the soil 5 km around the watershed to find the nearest group.
6. The groups of the textures stay those of Kartograf. *(Erratum of 2026-12-24, Hydrolog's
   [ADR-0088](https://github.com/Daldek/Hydrolog/blob/develop/docs/decisions/0088-loam-silt-loam-and-silt-are-soil-group-c.md):
   this point named loam, silt loam and silt as group B, which holds for Kartograf up to
   0.14.x. A later Kartograf puts them in C, and step 5 must run again with it.)*

## Consequences

- The CN of the pipeline does not change: the table is the map it had. New is the share of the
  assumed soil. Step 5 must run once after the migration to record it.
- The CN from Kartograf's data changes. Measured on BDOT10k and SoilGrids 2.0 for 11 gauged
  catchments of CAMELS-PL; the peak is Hydrolog's SCS unit hydrograph for 100 mm in 12 h (Beta
  2, 5), tc = 240 (A/50)^0.4 min:

  | Catchment | A [km²] | CN before | CN now | Peak before [m³/s] | Peak now [m³/s] | Soil assumed [%] |
  |---|---|---|---|---|---|---|
  | Kamienica (Łabowa) | 64.7 | 59.9 | 56.7 | 59.5 | 48.0 | 0.1 |
  | Lubieńka | 47.6 | 65.9 | 63.4 | 64.7 | 56.6 | 1.5 |
  | Łupia-Skierniewka | 98.1 | 76.6 | 75.4 | 190.1 | 181.2 | 0.7 |
  | Mleczka | 138.3 | 66.6 | 64.1 | 160.2 | 140.3 | 0.6 |
  | Prądnik | 68.7 | 73.2 | 71.8 | 123.4 | 116.2 | 0.8 |
  | Przepiórka | 32.7 | 71.7 | 71.6 | 61.4 | 61.1 | 0.5 |
  | Rawa | 82.8 | 69.6 | 73.1 | 122.7 | 143.3 | 79.0 |
  | Rudawa | 283.1 | 71.4 | 70.1 | 347.7 | 327.5 | 5.5 |
  | Rypienica | 96.1 | 70.6 | 67.6 | 145.2 | 126.0 | 1.5 |
  | Skawica | 46.1 | 61.0 | 58.4 | 48.0 | 40.8 | 0.1 |
  | Wilga | 49.0 | 70.8 | 66.0 | 83.6 | 66.5 | 3.1 |

- Breaking for a client of the API: the CN fields may be null, and a request without a CN for
  such a watershed is refused instead of computed with 75.
- The backend needs a Hydrolog that has `cover_curve_number` (after 0.16.0).

## References

- USDA-NRCS (2004). *National Engineering Handbook*, Part 630, chapters 9 and 10.
- USDA-NRCS (2009). *National Engineering Handbook*, Part 630, chapter 7.
- USDA-SCS (1986). *Urban Hydrology for Small Watersheds*, TR-55, tables 2-2a to 2-2c.
