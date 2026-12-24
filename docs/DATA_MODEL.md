# DATA_MODEL.md - Model Danych
## System Analizy Hydrologicznej

**Wersja:** 1.11
**Data:** 2026-12-24
**Status:** Approved

**History:**
- 1.11 (2026-12-24): §9.2 names the tables only the database holds, without the dump commands
- 1.10 (2026-11-22): the release of 0.6.0 (Hydrolog 0.9.0): §6.4 the example's `hydrolog_version` 0.9.0 (it named a development version) and its `formula_versions` with `equal_area_slope` and `tr55_cn`, which the full path joins from the delineated watershed of §6.2; `precipitation.times_min` the ends of the steps, 5 to 60 min.
- 1.9 (2026-11-21): Hydrolog 0.9.0 ([ADR-088](decisions/0088-lutz-jg-at-request-time-and-the-euler-ii-curve-scaled-by-the-areal-reduction-factor.md)): §6.2 `flow_path_equal_area_slope_m_per_m` in the morphometry and the watershed's `formula_versions`; §6.3 the whole steps of a design storm (`storm_not_whole_steps`, `euler_ii_step_below_curve`); §6.4 the notice `outside_applicability`, `hydrolog_version` and `formula_versions`, Euler II's `depth_duration_mm` in the hand-off.
- 1.8 (2026-11-14): audit against the code of 2026-11-14: the ERD and §4–§5 with `feedback`, `processing_runs` and `processing_units` and the partial indexes of migration 004; `stream_network.source` without a default (`DEM_DERIVED` only), `precipitation_data.source` `IMGW_PMAXTP` only, `sewer_network.source` VARCHAR(255); `perimeter_km` and `hydraulic_length_km` of `stream_catchments` written but no longer read; the limit of `feedback.context` in bytes; §6 the models of `models/schemas.py`; §7 without the data classes that do not exist; no maintenance job.

---

## 1. Wprowadzenie

### 1.1 Cel Dokumentu
Ten dokument definiuje kompletny model danych systemu analizy hydrologicznej:
- Schemat bazy danych (tabele, kolumny, typy, constraints)
- Relacje między tabelami
- Indeksy i optymalizacje
- Formaty danych wejściowych i wyjściowych
- Struktury JSON/GeoJSON dla API

### 1.2 Konwencje
- **Tabele:** `snake_case`, liczba mnoga (np. `stream_network`)
- **Kolumny:** `snake_case`, liczba pojedyncza (np. `elevation`)
- **Klucze obce:** `nazwa_tabeli_id` (np. `downstream_segment_idx`)
- **Geometrie:** zawsze z SRID (Spatial Reference ID)
- **Jednostki:** zawsze w metrycznych (m, km, mm, m³/s)
- **Comments:** the `COMMENT ON` lines of §3 document the columns; the database holds column comments only on `feedback` (migration 007) and `soil_hsg.assumed` (008).

---

## 2. Schemat Bazy Danych

### 2.1 Entity Relationship Diagram (ERD)

```
┌─────────────────────┐
│   flow_network      │  <-- USUNIETA (ADR-028, migracja 015)
├─────────────────────┤
│ (DROP TABLE)        │
└─────────────────────┘

┌─────────────────────┐       ┌─────────────────────────┐
│ precipitation_data  │       │      land_cover          │
├─────────────────────┤       ├─────────────────────────┤
│ id (PK)             │       │ id (PK)                  │
│ geom                │       │ geom                     │
│ duration            │       │ category                 │
│ probability         │       │ imperviousness           │
│ precipitation_mm    │       │ bdot_class               │
│ source              │       └─────────────────────────┘
│ updated_at          │
└─────────────────────┘
                                ┌─────────────────────────┐
┌─────────────────────┐         │     soil_hsg             │
│  stream_network     │         ├─────────────────────────┤
├─────────────────────┤         │ id (PK)                  │
│ id (PK)             │         │ geom                     │
│ geom                │         │ hsg_group                │
│ name                │         │ area_m2                  │
│ length_m            │         └─────────────────────────┘
│ strahler_order      │
│ source              │         ┌─────────────────────────┐
│ upstream_area_km2   │         │     bdot_streams         │
│ mean_slope_percent  │         ├─────────────────────────┤
│ threshold_m2        │         │ id (PK)                  │
│ segment_idx         │ ──┐     │ geom                     │
│ is_real_stream      │   │     │ layer_type               │
│ is_sewer_augmented  │   │     │ name                     │
└─────────────────────┘   │     │ length_m                 │
    ↑ spatial matching    │     └─────────────────────────┘
    (bufor 15m, ADR-044)  │
                          │
                          │  (threshold_m2, segment_idx)
┌──────────────────────────┐
│    stream_catchments     │
├──────────────────────────┤
│ id (PK)                  │
│ geom                     │
│ segment_idx              │ <── lookup z stream_network
│ threshold_m2             │
│ area_km2                 │
│ mean_elevation_m         │
│ mean_slope_percent       │
│ strahler_order           │
│ downstream_segment_idx   │ --> segment_idx (graf splywu)
│ elevation_min_m          │
│ elevation_max_m          │
│ perimeter_km             │
│ stream_length_km         │
│ elev_histogram (JSONB)   │
│ hydraulic_length_km      │
│ max_flow_dist_m          │
│ longest_flow_path_geom   │
│ divide_flow_path_geom    │
└──────────────────────────┘

┌─────────────────────┐
│    depressions      │
├─────────────────────┤
│ id (PK)             │
│ geom                │
│ volume_m3           │
│ area_m2             │
│ max_depth_m         │
│ mean_depth_m        │
└─────────────────────┘

┌─────────────────────────┐       ┌─────────────────────────┐
│      sewer_nodes         │       │     sewer_network        │
├─────────────────────────┤       ├─────────────────────────┤
│ id (PK)                  │ ◄──── │ node_from_id (FK)       │
│ geom                     │ ◄──── │ node_to_id (FK)         │
│ node_type                │       │ id (PK)                  │
│ component_id             │       │ geom                     │
│ depth_m                  │       │ diameter_mm              │
│ invert_elev_m            │       │ width_mm                 │
│ dem_elev_m               │       │ height_mm                │
│ burn_elev_m              │       │ cross_section_shape      │
│ fa_value                 │       │ invert_elev_start_m      │
│ total_upstream_fa        │       │ invert_elev_end_m        │
│ root_outlet_id (FK self) │       │ material                 │
│ nearest_stream_segment_idx│      │ manning_n                │
│ source_type              │       │ length_m                 │
│ rim_elev_m               │       │ slope_percent            │
│ max_depth_m              │       │ source                   │
│ ponded_area_m2           │       │ updated_at               │
│ outfall_type             │       └─────────────────────────┘
│ updated_at               │
└─────────────────────────┘

┌─────────────────────────┐   ┌─────────────────────────┐       ┌─────────────────────────┐
│         feedback        │   │     processing_runs     │       │     processing_units    │
├─────────────────────────┤   ├─────────────────────────┤       ├─────────────────────────┤
│ id (PK)                 │   │ id (PK)                 │ ◄──── │ run_id (PK, FK)         │
│ created_at              │   │ status                  │       │ owner_code (PK)         │
│ message                 │   │ input_fingerprint       │       │ catchment_keys          │
│ contact (old form)      │   │ source_raster           │       │ status                  │
│ page_url (old form)     │   │ pgw_path                │       │ row_start, row_stop     │
│ user_agent (old form)   │   │ config                  │       │ col_start, col_stop     │
│ diagnostics (old form)  │   │ created_at              │       │ halo_m                  │
│ is_read                 │   │ activated_at            │       │ outputs                 │
│ context                 │   │ superseded_at           │       │ created_at              │
└─────────────────────────┘   │ failed_at               │       │ routed_at               │
                              │ error                   │       │ completed_at            │
                              │ published_counts        │       └─────────────────────────┘
                              └─────────────────────────┘
```

---

## 3. Definicje Tabel

### 3.1 ~~Tabela: `flow_network`~~ — USUNIETA (ADR-028)

> **USUNIETA w migracji 015 (2026-02-17).** Tabela przechowywala dane kazdego piksela DEM (~39.4M wierszy dla 8 arkuszy). Ladowanie trwalo ~17 min (58% pipeline). Zadne API endpoint nie czytalo z niej w runtime — wszystkie endpointy korzystaja z `stream_network`, `stream_catchments` i CatchmentGraph. Patrz [ADR-028](DECISIONS.md#adr-028-eliminacja-tabeli-flow_network-2026-02-17).

---

### 3.2 Tabela: `precipitation_data`

**Opis:** Dane opadowe z IMGW - maksymalne opady dla różnych czasów trwania i prawdopodobieństw.

**Schemat SQL:**
```sql
CREATE TABLE precipitation_data (
    id SERIAL PRIMARY KEY,
    geom GEOMETRY(Point, 2180) NOT NULL,
    duration VARCHAR(10) NOT NULL,
    probability DOUBLE PRECISION NOT NULL,  -- migracja 020: zmiana z INT na DOUBLE PRECISION
    precipitation_mm DOUBLE PRECISION NOT NULL,
    source VARCHAR(50) NOT NULL,  -- IMGW_PMAXTP, the only source scripts/preprocess_precipitation.py writes
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT valid_duration CHECK (duration IN (
        '5min','10min','15min','30min','45min','1h','1.5h','2h',
        '3h','6h','12h','18h','24h','36h','48h','72h'
    )),  -- migracja 019/020: rozszerzono z 7 do 16 wartości
    CONSTRAINT valid_probability CHECK (probability IN (
        0.01,0.02,0.03,0.05,0.1,0.2,0.3,0.5,1,2,3,5,10,20,30,40,50,60,70,80,90,95,98,98.5,99,99.5,99.9
    )),  -- migracja 020: zmiana z 6 INT na 27 FLOAT
    CONSTRAINT positive_precipitation CHECK (precipitation_mm >= 0),
    CONSTRAINT unique_precipitation_scenario UNIQUE (geom, duration, probability)
);

-- Indeksy
CREATE INDEX idx_precipitation_geom ON precipitation_data USING GIST(geom);
CREATE INDEX idx_precipitation_scenario ON precipitation_data(duration, probability);
CREATE INDEX idx_precipitation_duration ON precipitation_data(duration);
CREATE INDEX idx_precipitation_probability ON precipitation_data(probability);

-- Komentarze
COMMENT ON TABLE precipitation_data IS 'Maksymalne opady projektowe';
COMMENT ON COLUMN precipitation_data.duration IS 'Czas trwania opadu: 5min..72h (16 wartości)';
COMMENT ON COLUMN precipitation_data.probability IS 'Prawdopodobieństwo przewyższenia [%]: 0.01..99.9 (27 wartości FLOAT)';
COMMENT ON COLUMN precipitation_data.precipitation_mm IS 'Wysokość opadu [mm]';
```

**Kolumny - szczegóły:**

| Kolumna | Typ | Nullable | Default | Opis | Dozwolone wartości |
|---------|-----|----------|---------|------|-------------------|
| `id` | SERIAL | NO | auto | Unikalny identyfikator | 1..∞ |
| `geom` | GEOMETRY | NO | - | Punkt siatki precipitation | EPSG:2180 |
| `duration` | VARCHAR(10) | NO | - | Czas trwania | '5min','10min','15min','30min','45min','1h','1.5h','2h','3h','6h','12h','18h','24h','36h','48h','72h' |
| `probability` | DOUBLE PRECISION | NO | - | Prawdopodobieństwo [%] | 0.01,0.02,0.03,0.05,0.1,0.2,0.3,0.5,1,2,3,5,10,20,30,40,50,60,70,80,90,95,98,98.5,99,99.5,99.9 |
| `precipitation_mm` | DOUBLE PRECISION | NO | - | Opad [mm] | ≥ 0 |
| `source` | VARCHAR(50) | NO | - | Źródło danych | `IMGW_PMAXTP` (the only value `scripts/preprocess_precipitation.py` writes) |
| `updated_at` | TIMESTAMP | YES | NOW() | Data aktualizacji | timestamp |

**Przykładowe rekordy:**
```sql
INSERT INTO precipitation_data (geom, duration, probability, precipitation_mm, source) VALUES
(ST_SetSRID(ST_Point(520000, 610000), 2180), '1h', 10, 38.5, 'IMGW_PMAXTP'),
(ST_SetSRID(ST_Point(520000, 610000), 2180), '24h', 10, 65.2, 'IMGW_PMAXTP'),
(ST_SetSRID(ST_Point(525000, 615000), 2180), '1h', 10, 40.1, 'IMGW_PMAXTP');
```

**Liczba rekordów:**
- Scenariusze: 16 czasów × 27 prawdopodobieństw = 432 na punkt
- Total: ~432,000 - 2,160,000 rekordów

---

### 3.3 Tabela: `land_cover`

**Description:** the land cover of the BDOT10k county packages, a partition of the area
(the rows do not overlap and cover every imported county): the PT layers split by their
attributes, with the industrial complexes of `OT_KUPG_A` cut out of them ([ADR-074](decisions/0074-land-cover-from-the-bdot10k-partition-and-its-attributes.md)) and
then the lawns of the sports and recreation complexes and airports (`OT_KUSK_A`,
`OT_KUKO_A`) cut out of their grass ([ADR-078](decisions/0078-wetlands-are-soil-group-d-and-lawns-are-open-space.md); `scripts/import_landcover.py`). An import
replaces the rows of its package's area.

**Schemat SQL:**
```sql
CREATE TABLE land_cover (
    id SERIAL PRIMARY KEY,
    geom GEOMETRY(MultiPolygon, 2180) NOT NULL,
    category VARCHAR(50) NOT NULL,
    imperviousness DOUBLE PRECISION,
    bdot_class VARCHAR(20),

    CONSTRAINT valid_imperviousness CHECK (imperviousness IS NULL OR (imperviousness >= 0 AND imperviousness <= 1)),
    CONSTRAINT valid_category CHECK (category IN (
        'las', 'łąka', 'grunt_orny', 'zabudowa_mieszkaniowa',
        'zabudowa_przemysłowa', 'droga', 'woda', 'inny'
    ))
);

-- Indeksy
CREATE INDEX idx_land_cover_geom ON land_cover USING GIST(geom);
CREATE INDEX idx_category ON land_cover(category);

-- Komentarze
COMMENT ON TABLE land_cover IS 'Land cover of BDOT10k, a partition of the area (ADR-074)';
COMMENT ON COLUMN land_cover.category IS 'Category: las, łąka, grunt_orny, etc.';
COMMENT ON COLUMN land_cover.imperviousness IS 'Imperviousness of the source (0 = pervious, 1 = impervious)';
COMMENT ON COLUMN land_cover.bdot_class IS 'Source: the BDOT10k layer, with the attribute value that decided the category (PTLZ, PTZB:przem.-skład., KUPG:baza paliw, KUSK:park)';
```

**Categories and their sources ([ADR-074](decisions/0074-land-cover-from-the-bdot10k-partition-and-its-attributes.md), [ADR-078](decisions/0078-wetlands-are-soil-group-d-and-lawns-are-open-space.md)):**

| Category | Sources (`bdot_class`) | Imperviousness |
|-----------|----------------|------|
| `las` | `PTLZ` | 0.0 |
| `łąka` | `PTTR:trawiasta` (grass), `PTUT` (orchards, plantations, nurseries, allotments), `PTRK` (shrubs) | 0.0 |
| `grunt_orny` | `PTTR:grunty orne` | 0.1 |
| `zabudowa_mieszkaniowa` | `PTZB:jednorodzinna`, `PTZB:pozostała`; `PTZB:wielorodzinna` | 0.30; 0.65 |
| `zabudowa_przemysłowa` | `PTZB:przem.-skład.`, `PTNZ:przem.-skład.`, `KUPG:<kind>`; `PTZB:handl.-usług.` | 0.72; 0.85 |
| `droga` | `PTKM`, `PTPL:utwardzony` | 0.95 |
| `woda` | `PTWP` | 1.0 |
| `inny` | `PTNZ:urządzenia`, `PTPL:nieutwardzony`, `PTWZ`, `PTGN`, `PTSO`; `KUSK:<kind>`, `KUKO:lotnisko` (the lawns of parks, sports grounds and airports) | 0.2; 0.0 |

The urban imperviousness is the average of the TR-55 districts (USDA-SCS 1986, table
2-2a): residential 1/3 acre 30%, 1/8 acre 65%, industrial 72%, commercial and business
85%. A plain layer code (`PTZB`, `PTTR`, `PTNZ`, `PTPL`) marks a polygon without the
attribute or with another value: it takes the layer's first category
(`zabudowa_mieszkaniowa`, `grunt_orny`, `inny`, `droga`). The `KUPG`, `KUSK` and `KUKO`
kinds are listed in `backend/scripts/README.md`. The table holds no CN: the CN of a row
is that of its soil-cover complex, the TR-55 cover of its source in Hydrolog's table
(`core/cn_tables.py`) on its soil group of `soil_hsg` ([ADR-075](decisions/0075-cn-of-soil-cover-complexes.md)); migration 006 dropped
the column `cn_value`, one CN per category.

**Przykładowe rekordy:**
```sql
INSERT INTO land_cover (geom, category, imperviousness, bdot_class) VALUES
(ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((500000 600000, 500100 600000, 500100 600100, 500000 600100, 500000 600000)))'), 2180),
 'las', 0.0, 'PTLZ'),
(ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((500100 600000, 500200 600000, 500200 600100, 500100 600100, 500100 600000)))'), 2180),
 'grunt_orny', 0.1, 'PTTR:grunty orne');
```

---

### 3.4 Tabela: `stream_network`

**Opis:** Sieć rzeczna - osie cieków jako linie.

**Schemat SQL:**
```sql
CREATE TABLE stream_network (
    id SERIAL PRIMARY KEY,
    geom GEOMETRY(LineString, 2180) NOT NULL,
    name VARCHAR(100),
    length_m DOUBLE PRECISION,
    strahler_order INT,
    source VARCHAR(50),                             -- DEM_DERIVED, the only value the pipeline writes (core/db_bulk.py)
    upstream_area_km2 DOUBLE PRECISION,                        -- migracja 003
    mean_slope_percent DOUBLE PRECISION,                       -- migracja 003
    threshold_m2 INT NOT NULL,                        -- migracja 005/017 (active thresholds since 2026-11-05: 10000, 100000, 1000000, 10000000; PIPELINE_THRESHOLDS_M2)
    segment_idx INTEGER,                            -- migracja 014 (ADR-026)
    is_real_stream BOOLEAN,                         -- migracja 021 (ADR-044)
    is_sewer_augmented BOOLEAN DEFAULT FALSE,       -- migracja 025 (ADR-051)

    CONSTRAINT positive_length CHECK (length_m IS NULL OR length_m > 0),
    CONSTRAINT valid_strahler CHECK (strahler_order IS NULL OR strahler_order > 0)
);

-- Indeksy
CREATE INDEX idx_stream_network_geom ON stream_network USING GIST(geom);
CREATE INDEX idx_stream_name ON stream_network(name);
CREATE INDEX idx_strahler_order ON stream_network(strahler_order);
CREATE UNIQUE INDEX idx_stream_unique ON stream_network
    (COALESCE(name, ''), threshold_m2, ST_GeoHash(ST_Transform(geom, 4326), 12));
                                                    -- migracja 010: dodano threshold_m2
CREATE INDEX idx_stream_threshold ON stream_network
    (threshold_m2, strahler_order);                 -- migracja 005
CREATE INDEX idx_stream_upstream_area ON stream_network
    (upstream_area_km2);                            -- migracja 006
CREATE INDEX idx_stream_threshold_segidx ON stream_network
    (threshold_m2, segment_idx);                    -- migracja 014 (ADR-026)
CREATE INDEX idx_stream_geom_dem_derived ON stream_network
    USING GIST(geom) WHERE source = 'DEM_DERIVED'; -- migracja 009
-- Partial indexes per threshold (migracja 011, prog 100 usuniety w migracji 017):
CREATE INDEX idx_stream_geom_t1000 ON stream_network USING GIST(geom)
    WHERE threshold_m2 = 1000;
CREATE INDEX idx_stream_geom_t10000 ON stream_network USING GIST(geom)
    WHERE threshold_m2 = 10000;
CREATE INDEX idx_stream_geom_t100000 ON stream_network USING GIST(geom)
    WHERE threshold_m2 = 100000;
CREATE INDEX idx_stream_geom_t1000000 ON stream_network USING GIST(geom)
    WHERE threshold_m2 = 1000000;                -- migration 004
CREATE INDEX idx_stream_geom_t10000000 ON stream_network USING GIST(geom)
    WHERE threshold_m2 = 10000000;               -- migration 004

-- Komentarze
COMMENT ON TABLE stream_network IS 'Sieć rzeczna - osie cieków';
COMMENT ON COLUMN stream_network.name IS 'Nazwa cieku (może być NULL dla bezimiennych)';
COMMENT ON COLUMN stream_network.length_m IS 'Długość odcinka [m]';
COMMENT ON COLUMN stream_network.strahler_order IS 'Rząd Strahlera (hierarchia sieci)';
```

**Kolumny - szczegóły:**

| Kolumna | Typ | Nullable | Default | Opis |
|---------|-----|----------|---------|------|
| `id` | SERIAL | NO | auto | Unikalny identyfikator |
| `geom` | GEOMETRY(LineString, 2180) | NO | - | Linia reprezentujaca odcinek cieku |
| `name` | VARCHAR(100) | YES | NULL | Nazwa cieku |
| `length_m` | DOUBLE PRECISION | YES | NULL | Dlugosc [m] (obliczana: ST_Length(geom)) |
| `strahler_order` | INT | YES | NULL | Rzad Strahlera (1=zrodlowy, wyzsze=wieksze) |
| `source` | VARCHAR(50) | YES | NULL | Data source: `DEM_DERIVED`, the only value the pipeline writes (`core/db_bulk.py`) |
| `upstream_area_km2` | DOUBLE PRECISION | YES | NULL | Powierzchnia zlewni na koncu segmentu [km2] (migracja 003) |
| `mean_slope_percent` | DOUBLE PRECISION | YES | NULL | Sredni spadek wzdluz segmentu [%] (migracja 003) |
| `threshold_m2` | INT | NO | - | Prog akumulacji przeplywu [m2] (migracja 005/017). Active thresholds since 2026-11-05: 10000, 100000, 1000000, 10000000 (`core/constants.py` `PIPELINE_THRESHOLDS_M2`) |
| `segment_idx` | INTEGER | YES | NULL | Indeks segmentu spojny z `stream_catchments.segment_idx` (migracja 014, [ADR-026](DECISIONS.md#adr-026-selekcja-oparta-o-poligon-zlewni-2026-02-16)) |
| `is_real_stream` | BOOLEAN | YES | NULL | Czy segment pokrywa sie z ciekiem BDOT10k (spatial matching, bufor 15m, overlap >= 50%). NULL = nie matchowano, false = splywy algorytmiczne, true = ciek rzeczywisty (migracja 021, [ADR-044](DECISIONS.md#adr-044-bdot10k-stream-matching-w-preprocessingu)) |
| `is_sewer_augmented` | BOOLEAN | YES | FALSE | Czy flow accumulation segmentu zostala zmodyfikowana przez siec kanalizacyjna (migracja 025, [ADR-051](DECISIONS.md#adr-051-integracja-kanalizacji-deszczowej-2026-03-27)) |

**Przykładowe rekordy:**
```sql
INSERT INTO stream_network (geom, name, length_m, strahler_order, source, threshold_m2, segment_idx) VALUES
(ST_SetSRID(ST_GeomFromText('LINESTRING(500000 600000, 500050 600010, 500100 600005)'), 2180),
 'Ciek Bezimienni', 111.8, 1, 'DEM_DERIVED', 10000, 1),
(ST_SetSRID(ST_GeomFromText('LINESTRING(500100 600005, 500200 600020, 500300 600015)'), 2180),
 'Rzeka Przykładowa', 223.6, 2, 'DEM_DERIVED', 10000, 2);
```

---

### 3.5 Tabela: `stream_catchments`

**Opis:** Zlewnie czastkowe — poligony odpowiadajace segmentom sieci cieków (migracja 007, rozszerzenie migracja 012).

**Schemat SQL:**
```sql
CREATE TABLE stream_catchments (
    id SERIAL PRIMARY KEY,
    geom GEOMETRY(MULTIPOLYGON, 2180) NOT NULL,
    segment_idx INTEGER NOT NULL,
    threshold_m2 INTEGER NOT NULL,
    area_km2 DOUBLE PRECISION NOT NULL,
    mean_elevation_m DOUBLE PRECISION,
    mean_slope_percent DOUBLE PRECISION,
    strahler_order INTEGER,
    -- Nowe kolumny (migracja 012):
    downstream_segment_idx INTEGER,              -- graf: do którego segmentu spływa
    elevation_min_m DOUBLE PRECISION,            -- min wys. w zlewni
    elevation_max_m DOUBLE PRECISION,            -- max wys. w zlewni
    perimeter_km DOUBLE PRECISION,               -- obwód poligonu [km]
    stream_length_km DOUBLE PRECISION,           -- długość cieku w zlewni [km]
    elev_histogram JSONB,                        -- histogram wysokości (stały interwał 1m)
    -- Nowa kolumna (migracja 022):
    hydraulic_length_km FLOAT,                   -- max droga spływu z flow direction (pyflwdir stream_distance)
    -- Nowe kolumny (migracja 023):
    max_flow_dist_m DOUBLE PRECISION,            -- odległość najdalszej komórki do globalnego ujścia [m]
    longest_flow_path_geom GEOMETRY(LINESTRING, 2180), -- geometria najdłuższej ścieżki spływu
    -- Nowa kolumna (migracja 024):
    divide_flow_path_geom GEOMETRY(LINESTRING, 2180),  -- geometria ścieżki spływu z działu wód (granica zlewni → ujście)
    -- Nowa kolumna (migracja 003, 2026-08-02, ADR-054):
    outlet_flow_dist_m DOUBLE PRECISION,          -- odległość spływu w punkcie ujścia podzlewni [m] (baza dla hydraulic_length_km)
    -- Nowe kolumny (migracja 004, 2026-11-05, ADR-070), na NMT po wypełnieniu zagłębień:
    flow_path_head_elev_m DOUBLE PRECISION,       -- wysokość początku (najdalszej komórki) najdłuższej drogi spływu [m n.p.m.]
    overland_length_m DOUBLE PRECISION,           -- długość jej odcinka powierzchniowego do pierwszej komórki cieku progu [m]
    overland_drop_m DOUBLE PRECISION,             -- spadek wysokości na tym odcinku [m]
    stream_head_elev_m DOUBLE PRECISION           -- wysokość górnego końca odcinka cieku podzlewni (źródło cieku 1. rzędu) [m n.p.m.]
);

-- Indeksy
CREATE INDEX idx_catchments_geom ON stream_catchments USING GIST(geom);
CREATE INDEX idx_catchments_threshold ON stream_catchments(threshold_m2, strahler_order);
CREATE INDEX idx_catchments_area ON stream_catchments(area_km2);
CREATE INDEX idx_catchments_downstream                   -- migracja 012
    ON stream_catchments(threshold_m2, downstream_segment_idx);
CREATE INDEX idx_catchments_threshold_segment             -- migracja 018
    ON stream_catchments(threshold_m2, segment_idx);
-- Partial indexes per threshold (migracja 011, prog 100 usuniety w migracji 017):
CREATE INDEX idx_catchment_geom_t1000 ON stream_catchments USING GIST(geom)
    WHERE threshold_m2 = 1000;
CREATE INDEX idx_catchment_geom_t10000 ON stream_catchments USING GIST(geom)
    WHERE threshold_m2 = 10000;
CREATE INDEX idx_catchment_geom_t100000 ON stream_catchments USING GIST(geom)
    WHERE threshold_m2 = 100000;
CREATE INDEX idx_catchment_geom_t1000000 ON stream_catchments USING GIST(geom)
    WHERE threshold_m2 = 1000000;                -- migration 004
CREATE INDEX idx_catchment_geom_t10000000 ON stream_catchments USING GIST(geom)
    WHERE threshold_m2 = 10000000;               -- migration 004
CREATE INDEX idx_catchments_flow_path_geom ON stream_catchments USING GIST(longest_flow_path_geom)
    WHERE longest_flow_path_geom IS NOT NULL;    -- migration 023
CREATE INDEX idx_catchments_divide_flow_path_geom ON stream_catchments USING GIST(divide_flow_path_geom)
    WHERE divide_flow_path_geom IS NOT NULL;     -- migration 024
```

**Nowe kolumny (migracja 012) — szczegóły:**

| Kolumna | Typ | Nullable | Opis |
|---------|-----|----------|------|
| `downstream_segment_idx` | INTEGER | YES | Segment do którego spływa (NULL = outlet) |
| `elevation_min_m` | DOUBLE PRECISION | YES | Minimalna wysokość w zlewni [m n.p.m.] |
| `elevation_max_m` | DOUBLE PRECISION | YES | Maksymalna wysokość w zlewni [m n.p.m.] |
| `perimeter_km` | DOUBLE PRECISION | YES | Perimeter of the sub-catchment polygon [km]; written by the pipeline, read by nothing: the API takes the perimeter of a watershed from its merged boundary |
| `stream_length_km` | DOUBLE PRECISION | YES | Długość cieku w zlewni [km] |
| `elev_histogram` | JSONB | YES | Histogram wysokości: `{"base_m": 120, "interval_m": 1, "counts": [45, 82, ...]}` |
| `hydraulic_length_km` | FLOAT | YES | Largest flow distance of the sub-catchment to the outlet of the whole processed area [km] (`pyflwdir.stream_distance()`, migration 022); written by the pipeline, read by nothing (`CatchmentGraph.load` does not load it): the hydraulic length of a watershed comes from `max_flow_dist_m` and `outlet_flow_dist_m` |

**Nowe kolumny (migracja 023) — ścieżki spływu:**

| Kolumna | Typ | Nullable | Opis |
|---------|-----|----------|------|
| `max_flow_dist_m` | DOUBLE PRECISION | YES | Odległość najdalszej komórki do globalnego ujścia [m] (z `pyflwdir.stream_distance`) |
| `longest_flow_path_geom` | GEOMETRY(LINESTRING, 2180) | YES | Geometria najdłuższej ścieżki spływu w zlewni cząstkowej (z batch `flw.path()`) |

**Nowa kolumna (migracja 024) — ścieżka spływu z działu wód:**

| Kolumna | Typ | Nullable | Opis |
|---------|-----|----------|------|
| `divide_flow_path_geom` | GEOMETRY(LINESTRING, 2180) | YES | Geometria ścieżki spływu z działu wód (granica zlewni → ujście) |

**Nowa kolumna (migracja 003, [ADR-054](DECISIONS.md#adr-054-baza-odniesienia-dla-hydraulic_length_km--outlet_flow_dist_m)) — baza dla hydraulic_length_km:**

| Kolumna | Typ | Nullable | Opis |
|---------|-----|----------|------|
| `outlet_flow_dist_m` | DOUBLE PRECISION | YES | Flow distance at the outlet point of the sub-catchment [m], sampled from `stream_distance.tif` (`pyflwdir.stream_distance()`). The baseline of the hydraulic length of a watershed, which `CatchmentGraph.aggregate_stats` computes as `(max(max_flow_dist_m[indices]) − outlet_flow_dist_m[outlet]) / 1000` instead of the absolute distance to the outlet of the whole basin (tester's feedback #11, [ADR-054](DECISIONS.md#adr-054-baza-odniesienia-dla-hydraulic_length_km--outlet_flow_dist_m)). Backfill of existing rows: `scripts/backfill_outlet_flow_dist.py` |

**Nowe kolumny (migracja 004, [ADR-070](decisions/0070-flow-path-heads-measured-in-preprocessing.md)) — dane do metod Tc wg ich źródeł i spadek cieku od źródła:**

| Kolumna | Typ | Nullable | Opis |
|---------|-----|----------|------|
| `flow_path_head_elev_m` | DOUBLE PRECISION | YES | Wysokość najdalszej komórki podzlewni (początku najdłuższej drogi spływu) na wypełnionym NMT [m n.p.m.]; ze spadkiem `flow_path_slope_m_per_m` morfometrii |
| `overland_length_m` | DOUBLE PRECISION | YES | Długość [m] drogi D8 od tej komórki do pierwszej komórki cieku progu podzlewni (akumulacja ≥ próg); NULL, gdy początek leży w cieku albo droga kończy się w zagłębieniu |
| `overland_drop_m` | DOUBLE PRECISION | YES | Różnica wysokości na tym odcinku [m] |
| `stream_head_elev_m` | DOUBLE PRECISION | YES | Wysokość górnego końca odcinka cieku podzlewni [m n.p.m.]; na węźle górnym cieku głównego to wysokość źródła w `channel_slope_m_per_m` |

Partial GIST na `geom` dla progów 1 000 000 i 10 000 000 m² w obu tabelach (`idx_stream_geom_t1000000`, `idx_catchment_geom_t1000000` itd.). Backfill istniejących wierszy: `scripts/backfill_flow_path_heads.py`.

**Format `elev_histogram`:** stały interwał 1m, klucze: `base_m` (dolna granica najniższego binu), `interval_m` (zawsze 1), `counts` (tablica liczności per bin). Mergowalny — histogramy na wspólnej osi bezwzględnej, agregacja = suma z offset.

---

### 3.6 Tabela: `depressions`

**Opis:** Zaglbienia terenowe (blue spots) — poligony z metrykami (migracja 004, indeksy migracja 008).

**Schemat SQL:**
```sql
CREATE TABLE depressions (
    id SERIAL PRIMARY KEY,
    geom GEOMETRY(POLYGON, 2180) NOT NULL,
    volume_m3 DOUBLE PRECISION NOT NULL,
    area_m2 DOUBLE PRECISION NOT NULL,
    max_depth_m DOUBLE PRECISION NOT NULL,
    mean_depth_m DOUBLE PRECISION
);

-- Indeksy
CREATE INDEX idx_depressions_geom ON depressions USING GIST(geom);
CREATE INDEX idx_depressions_volume ON depressions(volume_m3);      -- migracja 008
CREATE INDEX idx_depressions_area ON depressions(area_m2);          -- migracja 008
CREATE INDEX idx_depressions_max_depth ON depressions(max_depth_m); -- migracja 008
```

### 3.7 Tabela: `soil_hsg`

**Description:** the hydrologic soil groups (HSG): the HSG raster of Kartograf
(SoilGrids; by default the group of the least permeable layer of 0–100 cm,
`soil.hsg_depth_rule`, [ADR-079](decisions/0079-soil-groups-from-the-least-permeable-layer.md)) polygonized by bootstrap step 5, with the soil under the
wetlands of BDOT10k (`OT_OIMK_A`) as group D ([ADR-078](decisions/0078-wetlands-are-soil-group-d-and-lawns-are-open-space.md)). The polygons do not overlap.

**Schemat SQL:**
```sql
CREATE TABLE soil_hsg (
    id SERIAL PRIMARY KEY,
    geom GEOMETRY(MULTIPOLYGON, 2180) NOT NULL,
    hsg_group VARCHAR(1) NOT NULL,           -- 'A', 'B', 'C', 'D'
    area_m2 DOUBLE PRECISION NOT NULL,
    assumed BOOLEAN,                         -- migration 008

    CONSTRAINT valid_hsg_group CHECK (hsg_group IN ('A', 'B', 'C', 'D'))
);

-- Indeksy
CREATE INDEX idx_soil_hsg_geom ON soil_hsg USING GIST(geom);
CREATE INDEX idx_soil_hsg_group ON soil_hsg(hsg_group);

-- Komentarze
COMMENT ON TABLE soil_hsg IS 'Grupy glebowe HSG z SoilGrids/Kartograf';
COMMENT ON COLUMN soil_hsg.hsg_group IS 'Grupa hydrologiczna gleby: A (piaski), B (gliny piaszczyste), C (gliny, pyły i lessy; do Kartografa 0.14.x glina i pył w B), D (iły)';
COMMENT ON COLUMN soil_hsg.area_m2 IS 'Powierzchnia poligonu [m²]';
COMMENT ON COLUMN soil_hsg.assumed IS 'True: no soil data there, the group is the nearest one or the operator''s; NULL: imported before revision 008.';
```

**Kolumny - szczegóły:**

| Kolumna | Typ | Nullable | Default | Opis | Dozwolone wartości |
|---------|-----|----------|---------|------|-------------------|
| `id` | SERIAL | NO | auto | Unikalny identyfikator | 1..inf |
| `geom` | GEOMETRY | NO | - | Poligon grupy glebowej | EPSG:2180 |
| `hsg_group` | VARCHAR(1) | NO | - | Grupa HSG | 'A', 'B', 'C', 'D' |
| `area_m2` | DOUBLE PRECISION | NO | - | Powierzchnia [m2] | > 0 |
| `assumed` | BOOLEAN | YES | NULL | true where SoilGrids has no data: the group is the nearest one with data, or the one of `soil.default_hsg` ([ADR-097](decisions/0097-one-rule-of-soil-group-and-curve-number.md)); NULL for the rows imported before migration 008 | true, false, NULL |

---

### 3.8 Tabela: `bdot_streams`

**Opis:** Cieki z BDOT10k — geometrie rzek (SWRS), kanalow (SWKN) i rowow (SWRM) zaimportowane z danych referencyjnych. Uzywane do spatial matching z `stream_network` w celu oznaczenia ciekow rzeczywistych (migracja 021, [ADR-044](DECISIONS.md#adr-044-bdot10k-stream-matching-w-preprocessingu)).

**Schemat SQL:**
```sql
CREATE TABLE bdot_streams (
    id SERIAL PRIMARY KEY,
    geom GEOMETRY(LineString, 2180) NOT NULL,
    layer_type VARCHAR(10) NOT NULL,    -- SWRS=rzeka, SWKN=kanal, SWRM=row
    name VARCHAR(200),
    length_m FLOAT
);

-- Indeksy
CREATE INDEX idx_bdot_streams_geom ON bdot_streams USING GIST(geom);
CREATE INDEX idx_bdot_streams_type ON bdot_streams(layer_type);

-- Komentarze
COMMENT ON TABLE bdot_streams IS 'Cieki z BDOT10k (rzeki, kanaly, rowy) do spatial matching';
COMMENT ON COLUMN bdot_streams.layer_type IS 'Typ warstwy BDOT10k: SWRS=rzeka, SWKN=kanal, SWRM=row';
COMMENT ON COLUMN bdot_streams.name IS 'Nazwa cieku z BDOT10k';
COMMENT ON COLUMN bdot_streams.length_m IS 'Dlugosc geometrii [m]';
```

**Kolumny - szczegoly:**

| Kolumna | Typ | Nullable | Default | Opis | Dozwolone wartosci |
|---------|-----|----------|---------|------|-------------------|
| `id` | SERIAL | NO | auto | Unikalny identyfikator | 1..inf |
| `geom` | GEOMETRY(LineString, 2180) | NO | - | Linia cieku | EPSG:2180 |
| `layer_type` | VARCHAR(10) | NO | - | Typ warstwy BDOT10k | 'SWRS', 'SWKN', 'SWRM' |
| `name` | VARCHAR(200) | YES | NULL | Nazwa cieku | tekst |
| `length_m` | FLOAT | YES | NULL | Dlugosc [m] | > 0 |

**Liczba rekordow:** ~3-10k per obszar analizy (np. 4737 dla regionu Warszawy).

---

### 3.9 Tabela: `sewer_nodes`

**Opis:** Węzły sieci kanalizacji deszczowej — wloty (inlet), wyloty (outlet), połączenia (junction) i zbiorniki retencyjne (storage). Przechowują dane topologiczne, elevacyjne i wyniki obliczeń FA (flow accumulation). Migracja 025 ([ADR-051](DECISIONS.md#adr-051-integracja-kanalizacji-deszczowej-2026-03-27)), migracja 027 ([ADR-052](DECISIONS.md#adr-052-jawna-topologia-sieci-kanalizacyjnej-przebudowa): zmiana roli `isolated` na `storage` — kompatybilność SWMM/HEC-RAS).

**Schemat SQL:**
```sql
CREATE TABLE sewer_nodes (
    id SERIAL PRIMARY KEY,
    geom GEOMETRY(Point, 2180) NOT NULL,
    node_type VARCHAR(20) NOT NULL,
    component_id INTEGER,
    depth_m DOUBLE PRECISION,
    invert_elev_m DOUBLE PRECISION,
    dem_elev_m DOUBLE PRECISION,
    burn_elev_m DOUBLE PRECISION,
    fa_value INTEGER,
    total_upstream_fa INTEGER,
    root_outlet_id INTEGER REFERENCES sewer_nodes(id),
    nearest_stream_segment_idx INTEGER,
    source_type VARCHAR(20) NOT NULL DEFAULT 'topology_generated',
    rim_elev_m DOUBLE PRECISION,
    max_depth_m DOUBLE PRECISION,
    ponded_area_m2 DOUBLE PRECISION,
    outfall_type VARCHAR(20),
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT chk_outlet_not_self CHECK (root_outlet_id != id),
    CONSTRAINT chk_node_type CHECK (node_type IN ('inlet', 'outlet', 'junction', 'storage'))
);

-- Indeksy
CREATE INDEX idx_sewer_nodes_geom ON sewer_nodes USING GIST (geom);
CREATE INDEX idx_sewer_nodes_node_type ON sewer_nodes (node_type);
CREATE INDEX idx_sewer_nodes_root_outlet_node_type ON sewer_nodes (root_outlet_id, node_type);

-- Komentarze
COMMENT ON TABLE sewer_nodes IS 'Węzły sieci kanalizacji deszczowej (wloty, wyloty, połączenia)';
COMMENT ON COLUMN sewer_nodes.node_type IS 'Typ węzła: inlet (wlot), outlet (wylot), junction (połączenie), storage (zbiornik retencyjny)';
COMMENT ON COLUMN sewer_nodes.component_id IS 'ID składowej spójnej w grafie kanalizacyjnym';
COMMENT ON COLUMN sewer_nodes.invert_elev_m IS 'Rzędna dna studzienki [m n.p.m.]';
COMMENT ON COLUMN sewer_nodes.dem_elev_m IS 'Elevacja z NMT w lokalizacji węzła [m n.p.m.]';
COMMENT ON COLUMN sewer_nodes.burn_elev_m IS 'Elevacja po wypaleniu (inlet burning) [m n.p.m.]';
COMMENT ON COLUMN sewer_nodes.fa_value IS 'Flow accumulation w komórce węzła';
COMMENT ON COLUMN sewer_nodes.total_upstream_fa IS 'Sumaryczny FA ze wszystkich wlotów w składowej';
COMMENT ON COLUMN sewer_nodes.root_outlet_id IS 'ID węzła wylotowego składowej (FK → sewer_nodes)';
COMMENT ON COLUMN sewer_nodes.nearest_stream_segment_idx IS 'Indeks najbliższego segmentu cieku w stream_network';
COMMENT ON COLUMN sewer_nodes.source_type IS 'Źródło danych węzła';
COMMENT ON COLUMN sewer_nodes.rim_elev_m IS 'Rzędna pokrywy studzienki [m n.p.m.]';
COMMENT ON COLUMN sewer_nodes.ponded_area_m2 IS 'Powierzchnia zalewowa [m²]';
COMMENT ON COLUMN sewer_nodes.outfall_type IS 'Typ wylotu (np. river, ditch)';
```

**Kolumny - szczegóły:**

| Kolumna | Typ | Nullable | Default | Opis |
|---------|-----|----------|---------|------|
| `id` | SERIAL | NO | auto | Unikalny identyfikator |
| `geom` | GEOMETRY(Point, 2180) | NO | - | Punkt lokalizacji węzła |
| `node_type` | VARCHAR(20) | NO | - | Typ węzła: 'inlet', 'outlet', 'junction', 'storage' (migracja 027: `isolated` -> `storage`, kompatybilność SWMM/HEC-RAS) |
| `component_id` | INTEGER | YES | NULL | ID składowej spójnej w grafie |
| `depth_m` | DOUBLE PRECISION | YES | NULL | Głębokość studzienki [m] |
| `invert_elev_m` | DOUBLE PRECISION | YES | NULL | Rzędna dna studzienki [m n.p.m.] |
| `dem_elev_m` | DOUBLE PRECISION | YES | NULL | Elevacja z NMT [m n.p.m.] |
| `burn_elev_m` | DOUBLE PRECISION | YES | NULL | Elevacja po inlet burning [m n.p.m.] |
| `fa_value` | INTEGER | YES | NULL | Flow accumulation w komórce |
| `total_upstream_fa` | INTEGER | YES | NULL | Sumaryczny FA ze wszystkich wlotów składowej |
| `root_outlet_id` | INTEGER | YES | NULL | FK → sewer_nodes(id), węzeł wylotowy składowej |
| `nearest_stream_segment_idx` | INTEGER | YES | NULL | Indeks najbliższego segmentu cieku |
| `source_type` | VARCHAR(20) | NO | 'topology_generated' | Źródło danych węzła |
| `rim_elev_m` | DOUBLE PRECISION | YES | NULL | Rzędna pokrywy studzienki [m n.p.m.] |
| `max_depth_m` | DOUBLE PRECISION | YES | NULL | Maksymalna głębokość studzienki [m] |
| `ponded_area_m2` | DOUBLE PRECISION | YES | NULL | Powierzchnia zalewowa [m²] |
| `outfall_type` | VARCHAR(20) | YES | NULL | Typ wylotu (np. river, ditch) |
| `updated_at` | TIMESTAMP | YES | NOW() | Data aktualizacji |

---

### 3.10 Tabela: `sewer_network`

**Opis:** Odcinki sieci kanalizacji deszczowej — rury łączące węzły `sewer_nodes`. Przechowują parametry hydrauliczne (średnica, materiał, Manning). Migracja 025, [ADR-051](DECISIONS.md#adr-051-integracja-kanalizacji-deszczowej-2026-03-27).

**Schemat SQL:**
```sql
CREATE TABLE sewer_network (
    id SERIAL PRIMARY KEY,
    geom GEOMETRY(LineString, 2180) NOT NULL,
    node_from_id INTEGER NOT NULL REFERENCES sewer_nodes(id),
    node_to_id INTEGER NOT NULL REFERENCES sewer_nodes(id),
    diameter_mm INTEGER,
    width_mm INTEGER,
    height_mm INTEGER,
    cross_section_shape VARCHAR(20),
    invert_elev_start_m DOUBLE PRECISION,
    invert_elev_end_m DOUBLE PRECISION,
    material VARCHAR(50),
    manning_n DOUBLE PRECISION,
    length_m DOUBLE PRECISION NOT NULL,
    slope_percent DOUBLE PRECISION,
    source VARCHAR(255) NOT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT chk_diameter_positive CHECK (diameter_mm IS NULL OR diameter_mm > 0),
    CONSTRAINT chk_length_positive CHECK (length_m > 0),
    CONSTRAINT chk_manning_range CHECK (manning_n IS NULL OR (manning_n > 0 AND manning_n < 1))
);

-- Indeksy
CREATE INDEX idx_sewer_network_geom ON sewer_network USING GIST (geom);
CREATE INDEX idx_sewer_network_node_from_id ON sewer_network (node_from_id);
CREATE INDEX idx_sewer_network_node_to_id ON sewer_network (node_to_id);

-- Komentarze
COMMENT ON TABLE sewer_network IS 'Odcinki sieci kanalizacji deszczowej (rury)';
COMMENT ON COLUMN sewer_network.node_from_id IS 'FK → sewer_nodes(id), węzeł początkowy odcinka';
COMMENT ON COLUMN sewer_network.node_to_id IS 'FK → sewer_nodes(id), węzeł końcowy odcinka';
COMMENT ON COLUMN sewer_network.diameter_mm IS 'Średnica rury [mm] (dla przekroju kołowego)';
COMMENT ON COLUMN sewer_network.width_mm IS 'Szerokość rury [mm] (dla przekroju prostokątnego/owalnego)';
COMMENT ON COLUMN sewer_network.height_mm IS 'Wysokość rury [mm] (dla przekroju prostokątnego/owalnego)';
COMMENT ON COLUMN sewer_network.cross_section_shape IS 'Kształt przekroju: circular, rectangular, oval, etc.';
COMMENT ON COLUMN sewer_network.invert_elev_start_m IS 'Rzędna dna na początku odcinka [m n.p.m.]';
COMMENT ON COLUMN sewer_network.invert_elev_end_m IS 'Rzędna dna na końcu odcinka [m n.p.m.]';
COMMENT ON COLUMN sewer_network.material IS 'Materiał rury (PVC, beton, żeliwo, etc.)';
COMMENT ON COLUMN sewer_network.manning_n IS 'Współczynnik szorstkości Manninga (0 < n < 1)';
COMMENT ON COLUMN sewer_network.length_m IS 'Długość odcinka [m]';
COMMENT ON COLUMN sewer_network.slope_percent IS 'Spadek odcinka [%]';
COMMENT ON COLUMN sewer_network.source IS 'Źródło danych (np. plik, WFS, DB)';
```

**Kolumny - szczegóły:**

| Kolumna | Typ | Nullable | Default | Opis |
|---------|-----|----------|---------|------|
| `id` | SERIAL | NO | auto | Unikalny identyfikator |
| `geom` | GEOMETRY(LineString, 2180) | NO | - | Linia odcinka rury |
| `node_from_id` | INTEGER | NO | - | FK → sewer_nodes(id), węzeł początkowy |
| `node_to_id` | INTEGER | NO | - | FK → sewer_nodes(id), węzeł końcowy |
| `diameter_mm` | INTEGER | YES | NULL | Średnica rury [mm] |
| `width_mm` | INTEGER | YES | NULL | Szerokość rury [mm] |
| `height_mm` | INTEGER | YES | NULL | Wysokość rury [mm] |
| `cross_section_shape` | VARCHAR(20) | YES | NULL | Kształt przekroju |
| `invert_elev_start_m` | DOUBLE PRECISION | YES | NULL | Rzędna dna na początku [m n.p.m.] |
| `invert_elev_end_m` | DOUBLE PRECISION | YES | NULL | Rzędna dna na końcu [m n.p.m.] |
| `material` | VARCHAR(50) | YES | NULL | Materiał rury |
| `manning_n` | DOUBLE PRECISION | YES | NULL | Współczynnik Manninga (0 < n < 1) |
| `length_m` | DOUBLE PRECISION | NO | - | Długość odcinka [m] |
| `slope_percent` | DOUBLE PRECISION | YES | NULL | Spadek odcinka [%] |
| `source` | VARCHAR(255) | NO | - | Źródło danych |
| `updated_at` | TIMESTAMP | YES | NOW() | Data aktualizacji |

---

### 3.11 Tabela: `feedback`

**Description:** the reports of „Zgłoś uwagę” (remarks, errors, suggestions) from the main page. Migration 002, `context` migration 007 ([ADR-084](decisions/0084-public-service-terms-limit-and-statistics.md)). A report holds its text and the context the interface adds (Nogat DEV-15.12): no contact, no User-Agent, no address of the client. The columns `contact`, `page_url`, `user_agent` and `diagnostics` hold only what the reports of the form before ADR-084 sent (on production ids 11–40); no new report fills them, and a later migration drops them once the operator has handled those reports.

**SQL schema:**
```sql
CREATE TABLE feedback (
    id SERIAL PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    message TEXT NOT NULL CHECK (length(message) BETWEEN 1 AND 5000),
    contact TEXT CHECK (length(contact) <= 200),   -- the old form only (migration 007 comment)
    page_url TEXT,                                 -- the old form only
    user_agent TEXT,                               -- the old form only
    diagnostics JSONB,                             -- the old form only
    is_read BOOLEAN NOT NULL DEFAULT false,
    context JSONB                                  -- migration 007
);

-- Indexes
CREATE INDEX idx_feedback_created_at ON feedback USING btree (created_at DESC);
```

**Columns:**

| Column | Type | Nullable | Default | Description |
|---------|-----|----------|---------|------|
| `id` | SERIAL | NO | auto | Identifier |
| `created_at` | TIMESTAMPTZ | NO | now() | Time of the report |
| `message` | TEXT | NO | - | Text of the report (1–5000 characters) |
| `contact` | TEXT | YES | NULL | The old form's optional contact (at most 200 characters); NULL in every new report |
| `page_url` | TEXT | YES | NULL | The old form's page address; NULL in every new report |
| `user_agent` | TEXT | YES | NULL | The User-Agent the server stored with the old form; NULL in every new report |
| `diagnostics` | JSONB | YES | NULL | The old form's opt-in diagnostics (the last 50 events, the workspace, the environment; [ADR-053](DECISIONS.md#adr-053-feedback-testerow-z-opt-in-diagnostyka-po-stronie-klienta), superseded); NULL in every new report |
| `is_read` | BOOLEAN | NO | false | Read in the admin panel |
| `context` | JSONB | YES | NULL | `{view, station, parameters, app_version}`: the map mode, `null` (Hydrograf has no stations), the view's parameters (map, clicked point, watershed, hydrograph settings, profile line) and the app version the server adds; at most 100,000 bytes as JSON (`FEEDBACK_CONTEXT_MAX_BYTES`); NULL in the reports of the old form |

The admin list (`GET /api/v1/admin/feedback`) gives each report `context` and `legacy`: the four old columns of a report of the old form, `null` for a new report.

---

### 3.12 Tables: `processing_runs` and `processing_units` (migration 005, ADR-071)

One row of `processing_runs` per `process_dem --units` run: `status` (`staging`, `active`, `superseded`, `failed`),
`input_fingerprint` (SHA-256 of the parameters, the text of the input VRTs and the path, size and mtime of the other input
files), `source_raster`, `pgw_path`, `config` (JSONB: thresholds, halo, window limit, grid, owners, catchment layer and key,
`run_dir`), `created_at`, `activated_at`, `superseded_at`, `failed_at`, `error` and `published_counts` (JSONB). The partial
unique index `idx_processing_runs_one_active` allows at most one `active` run: the one whose results `stream_network` and
`stream_catchments` hold. Check constraints tie each status to its timestamps and counts. A `staging` or `failed` run with the
same fingerprint and configuration (without `run_dir`) is resumed (a failed one goes back to `staging`); a single-raster
publication marks the active run `superseded`.

One row of `processing_units` per owner of a run, keyed by `(run_id, owner_code)` (`ON DELETE CASCADE`): `catchment_keys`
(TEXT[], the keys of the catchments the owner was grouped from, e.g. `ID_HYD_10`; NULL when the owner is a PGW polygon),
`status` (`pending`; `routed` once the file of its fill and D8 is saved, with `halo_m` and `routed_at`; `complete` with
`completed_at` once its tiles are written), the bounds of the owner's cells on the shared grid (`row_start`, `row_stop`,
`col_start`, `col_stop`, half-open cell indexes) and `outputs`, the manifest of its files (`stage` and the rasters: path, size,
SHA-256) that a resumed run and the publication check again. The published tables themselves are unchanged.

## 4. Relacje i Constraints

### 4.1 Klucze Obce (Foreign Keys)

> ~~**flow_network.downstream_id → flow_network.id**~~ — USUNIETA ([ADR-028](DECISIONS.md#adr-028-eliminacja-tabeli-flow_network-2026-02-17)). Tabela `flow_network` zostala wyeliminowana w migracji 015.

**sewer_nodes.root_outlet_id → sewer_nodes.id**
- Self-referencing FK — wskazuje węzeł wylotowy składowej spójnej (migracja 025)

**sewer_network.node_from_id → sewer_nodes.id**
- Węzeł początkowy odcinka rury (migracja 025)

**sewer_network.node_to_id → sewer_nodes.id**
- Węzeł końcowy odcinka rury (migracja 025)

**processing_units.run_id → processing_runs.id** (`ON DELETE CASCADE`)
- The run of the unit (migration 005)

### 4.2 Unique Constraints

**precipitation_data: unique_precipitation_scenario (geom, duration, probability)**
- Zapobiega duplikatom dla tej samej lokalizacji i scenariusza

**stream_network: unique (COALESCE(name, ''), threshold_m2, ST_GeoHash(ST_Transform(geom, 4326), 12))**
- Zapobiega duplikatom tego samego odcinka cieku w ramach danego progu
- Migracja 010 ([ADR-019](DECISIONS.md#adr-019-naprawa-deduplikacji-ciekow-multi-threshold)): dodano `threshold_m2` do indeksu unikalnego

### 4.3 Check Constraints

**Wszystkie CHECK constraints w bazie:**
```sql
-- precipitation_data (migracja 001, aktualizacja: migracja 019/020)
CONSTRAINT valid_duration CHECK (duration IN (
    '5min','10min','15min','30min','45min','1h','1.5h','2h',
    '3h','6h','12h','18h','24h','36h','48h','72h'
))
CONSTRAINT valid_probability CHECK (probability IN (
    0.01,0.02,0.03,0.05,0.1,0.2,0.3,0.5,1,2,3,5,10,20,30,40,50,60,70,80,90,95,98,98.5,99,99.5,99.9
))
CONSTRAINT positive_precipitation CHECK (precipitation_mm >= 0)

-- land_cover (migracja 002)
CONSTRAINT valid_imperviousness CHECK (imperviousness IS NULL OR (imperviousness >= 0 AND imperviousness <= 1))
CONSTRAINT valid_category CHECK (category IN ('las', 'łąka', 'grunt_orny', 'zabudowa_mieszkaniowa',
    'zabudowa_przemysłowa', 'droga', 'woda', 'inny'))

-- stream_network (migracja 002)
CONSTRAINT positive_length CHECK (length_m IS NULL OR length_m > 0)
CONSTRAINT valid_strahler CHECK (strahler_order IS NULL OR strahler_order > 0)

-- soil_hsg (migracja 016)
CONSTRAINT valid_hsg_group CHECK (hsg_group IN ('A', 'B', 'C', 'D'))

-- sewer_nodes (migracja 025)
CONSTRAINT chk_outlet_not_self CHECK (root_outlet_id != id)
CONSTRAINT chk_node_type CHECK (node_type IN ('inlet', 'outlet', 'junction', 'storage'))

-- sewer_network (migracja 025)
CONSTRAINT chk_diameter_positive CHECK (diameter_mm IS NULL OR diameter_mm > 0)
CONSTRAINT chk_length_positive CHECK (length_m > 0)
CONSTRAINT chk_manning_range CHECK (manning_n IS NULL OR (manning_n > 0 AND manning_n < 1))

-- feedback (migration 002)
CHECK (length(message) BETWEEN 1 AND 5000)
CHECK (length(contact) <= 200)

-- processing_runs, processing_units (migration 005): chk_processing_runs_status, _fingerprint,
-- _config, _published, _superseded, _failed; chk_processing_units_owner, _catchments, _status,
-- _bounds, _manifest, _halo, _pending, _routed, _complete (each status tied to its columns)
```

---

## 5. Indeksy i Optymalizacje

### 5.1 Indeksy Przestrzenne (GIST)

**Dla wszystkich kolumn geometrycznych:**
```sql
CREATE INDEX idx_precipitation_geom ON precipitation_data USING GIST(geom);
CREATE INDEX idx_land_cover_geom ON land_cover USING GIST(geom);
CREATE INDEX idx_stream_network_geom ON stream_network USING GIST(geom);
CREATE INDEX idx_catchments_geom ON stream_catchments USING GIST(geom);
CREATE INDEX idx_depressions_geom ON depressions USING GIST(geom);
CREATE INDEX idx_soil_hsg_geom ON soil_hsg USING GIST(geom);
CREATE INDEX idx_bdot_streams_geom ON bdot_streams USING GIST(geom);
CREATE INDEX idx_sewer_nodes_geom ON sewer_nodes USING GIST(geom);
CREATE INDEX idx_sewer_network_geom ON sewer_network USING GIST(geom);

-- stream_catchments: geometrie ścieżek spływu (migracje 023, 024)
CREATE INDEX idx_catchments_flow_path_geom ON stream_catchments USING GIST(longest_flow_path_geom)
    WHERE longest_flow_path_geom IS NOT NULL;
CREATE INDEX idx_catchments_divide_flow_path_geom ON stream_catchments USING GIST(divide_flow_path_geom)
    WHERE divide_flow_path_geom IS NOT NULL;
```

**Partial GIST indexes (migracja 009, 011, 017; 004 of the squashed schema):**
```sql
-- DEM-derived streams (migracja 009)
CREATE INDEX idx_stream_geom_dem_derived ON stream_network USING GIST(geom)
    WHERE source = 'DEM_DERIVED';

-- Per-threshold indexes (migracja 011, prog 100 usuniety w migracji 017)
CREATE INDEX idx_stream_geom_t1000 ON stream_network USING GIST(geom) WHERE threshold_m2 = 1000;
CREATE INDEX idx_stream_geom_t10000 ON stream_network USING GIST(geom) WHERE threshold_m2 = 10000;
CREATE INDEX idx_stream_geom_t100000 ON stream_network USING GIST(geom) WHERE threshold_m2 = 100000;
CREATE INDEX idx_catchment_geom_t1000 ON stream_catchments USING GIST(geom) WHERE threshold_m2 = 1000;
CREATE INDEX idx_catchment_geom_t10000 ON stream_catchments USING GIST(geom) WHERE threshold_m2 = 10000;
CREATE INDEX idx_catchment_geom_t100000 ON stream_catchments USING GIST(geom) WHERE threshold_m2 = 100000;

-- Thresholds 1 000 000 and 10 000 000 m² (migration 004)
CREATE INDEX idx_stream_geom_t1000000 ON stream_network USING GIST(geom) WHERE threshold_m2 = 1000000;
CREATE INDEX idx_stream_geom_t10000000 ON stream_network USING GIST(geom) WHERE threshold_m2 = 10000000;
CREATE INDEX idx_catchment_geom_t1000000 ON stream_catchments USING GIST(geom) WHERE threshold_m2 = 1000000;
CREATE INDEX idx_catchment_geom_t10000000 ON stream_catchments USING GIST(geom) WHERE threshold_m2 = 10000000;
```

**Dlaczego GIST:**
- Umozliwia szybkie spatial queries (ST_Intersects, ST_Distance, ST_Contains)
- Kluczowe dla wydajnosci systemu (< 10s dla delineacji)
- Partial indexes per threshold przyspieszaja MVT tile serving

---

### 5.2 Indeksy B-tree

**Dla czesto filtrowanych kolumn:**
```sql
-- precipitation (migracja 001)
CREATE INDEX idx_precipitation_scenario ON precipitation_data(duration, probability); -- composite
CREATE INDEX idx_precipitation_duration ON precipitation_data(duration);
CREATE INDEX idx_precipitation_probability ON precipitation_data(probability);

-- land_cover (migracja 002)
CREATE INDEX idx_category ON land_cover(category);

-- stream_network (migracje 002, 005, 006, 014)
CREATE INDEX idx_stream_name ON stream_network(name);
CREATE INDEX idx_strahler_order ON stream_network(strahler_order);
CREATE INDEX idx_stream_threshold ON stream_network(threshold_m2, strahler_order);      -- migracja 005
CREATE INDEX idx_stream_upstream_area ON stream_network(upstream_area_km2);              -- migracja 006
CREATE INDEX idx_stream_threshold_segidx ON stream_network(threshold_m2, segment_idx);  -- migracja 014

-- stream_catchments (migracje 007, 012, 018)
CREATE INDEX idx_catchments_threshold ON stream_catchments(threshold_m2, strahler_order);
CREATE INDEX idx_catchments_area ON stream_catchments(area_km2);
CREATE INDEX idx_catchments_downstream ON stream_catchments(threshold_m2, downstream_segment_idx); -- migracja 012
CREATE INDEX idx_catchments_threshold_segment ON stream_catchments(threshold_m2, segment_idx);     -- migracja 018

-- depressions (migracja 008)
CREATE INDEX idx_depressions_volume ON depressions(volume_m3);
CREATE INDEX idx_depressions_area ON depressions(area_m2);
CREATE INDEX idx_depressions_max_depth ON depressions(max_depth_m);

-- soil_hsg (migracja 016)
CREATE INDEX idx_soil_hsg_group ON soil_hsg(hsg_group);

-- bdot_streams (migracja 021)
CREATE INDEX idx_bdot_streams_type ON bdot_streams(layer_type);

-- sewer_nodes (migracja 025)
CREATE INDEX idx_sewer_nodes_node_type ON sewer_nodes(node_type);
CREATE INDEX idx_sewer_nodes_root_outlet_node_type ON sewer_nodes(root_outlet_id, node_type); -- composite

-- sewer_network (migracja 025)
CREATE INDEX idx_sewer_network_node_from_id ON sewer_network(node_from_id);
CREATE INDEX idx_sewer_network_node_to_id ON sewer_network(node_to_id);

-- feedback (migration 002)
CREATE INDEX idx_feedback_created_at ON feedback(created_at DESC);

-- processing_runs (migration 005): at most one active run
CREATE UNIQUE INDEX idx_processing_runs_one_active ON processing_runs(status) WHERE status = 'active';
```

---

### 5.3 Strategie Optymalizacji

**Composite Index dla scenariuszy:**
- `(duration, probability)` razem jako jeden indeks
- Szybsze queries `WHERE duration = X AND probability = Y`

**Vacuum i Analyze:**
```sql
-- By hand when needed: no job of the repository runs it (PostgreSQL's autovacuum does by default)
VACUUM ANALYZE precipitation_data;
VACUUM ANALYZE land_cover;
VACUUM ANALYZE stream_network;
VACUUM ANALYZE stream_catchments;
VACUUM ANALYZE depressions;
VACUUM ANALYZE soil_hsg;
VACUUM ANALYZE bdot_streams;
VACUUM ANALYZE sewer_nodes;
VACUUM ANALYZE sewer_network;
VACUUM ANALYZE feedback;
VACUUM ANALYZE processing_runs;
VACUUM ANALYZE processing_units;
```

---

## 6. Formaty Danych API

The request and response models are the Pydantic models of `backend/models/schemas.py`; the outlines below name their parts.

### 6.1 Request: Delineate Watershed

**Endpoint:** `GET /api/v1/watershed/delineate`; the members below are its query parameters

Precomputed mode (with `threshold_m2`: the sub-catchment at the point by `ST_Contains`, BFS on the catchment graph, the merged boundary; above 300 sub-catchments the boundary is merged from a coarser threshold):
```json
{
  "latitude": 52.123456,
  "longitude": 21.123456,
  "threshold_m2": 10000
}
```

Precise mode (without `threshold_m2`: raster delineation with pyflwdir in a window around the point):
```json
{
  "latitude": 52.123456,
  "longitude": 21.123456
}
```

**Pydantic model (`DelineateRequest`):**
```python
class DelineateRequest(BaseModel):
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    threshold_m2: int | None = Field(None, gt=0)  # with it the precomputed mode
```

---

### 6.2 Response: Delineate Watershed

```json
{
  "mode": "precomputed",
  "watershed": {
    "boundary_geojson": { "type": "Feature", "geometry": {...}, "properties": {...} },
    "outlet": { "latitude": 52.123456, "longitude": 21.123456, "elevation_m": 145.5 },
    "area_km2": 45.3,
    "hydrograph_available": true,
    "morphometry": { "area_km2": 45.3, "perimeter_km": 38.5, "length_km": 14.2, "cn": 72.4, "flow_path_equal_area_slope_m_per_m": 0.00848, ... },
    "hypsometric_curve": [...],
    "land_cover_stats": { "categories": [...], "weighted_cn": 72.4, ... },
    "hsg_stats": {...},
    "main_stream_geojson": {...},
    "longest_flow_path_geojson": {...},
    "divide_flow_path_geojson": {...},
    "pmaxtp_grid": [...],
    "formula_versions": {"equal_area_slope": 1, "tr55_cn": 1}
  },
  "stream": { "segment_idx": 42, "strahler_order": 3, "length_m": 523.4, "upstream_area_km2": 12.8 },
  "upstream_segment_indices": [42, 43, 44],
  "display_threshold_m2": 10000,
  "info_message": null,
  "handoff": {...},
  "attribution": [...],
  "terms_notice": [...]
}
```

**Pydantic models:** `DelineateResponse` (`mode` `"precomputed"` or `"precise"`; `stream`, a `StreamInfo`, in the precomputed mode only; `upstream_segment_indices` and `display_threshold_m2` for the highlighting of the streams of the MVT tiles; `handoff`, the watershed as a hand-off to Hydrolog's GUI, `nogat-handoff/1`, [ADR-068](decisions/0068-handoff-to-hydrolog-built-by-the-api.md); `attribution` and `terms_notice`, [ADR-083](decisions/0083-provider-attribution-in-every-product.md)), `WatershedResponse` (`outlet` an `OutletInfo`, `hydrograph_available` for an area of at most 250 km², `morphometry` a `MorphometricParameters`: area, perimeter, lengths, elevations, slopes, CN and the shape, relief and flow path indices, among them `flow_path_equal_area_slope_m_per_m`, the equal-area slope of the profile of the longest flow path on the filled DEM, Lutz's Jg, null without the saved filled DEM ([ADR-088](decisions/0088-lutz-jg-at-request-time-and-the-euler-ii-curve-scaled-by-the-areal-reduction-factor.md)); `formula_versions`, the `formula_version` of Hydrolog's `tr55_cn` and `equal_area_slope` where they gave a value, Nogat CMP-2.8), `StreamInfo`.

---

### 6.3 Request: Generate Hydrograph

**Endpoint:** the job `hydrograph generate`: `POST /api/v1/jobs` with `{"command": "hydrograph generate", "options": …}`, the options as below

```json
{
  "latitude": 52.123456,
  "longitude": 21.123456,
  "duration": "1h",
  "probability": 10
}
```

**Pydantic model (`HydrographRequest`, without the descriptions):**
```python
class HydrographRequest(BaseModel):
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    duration: str | None = Field(None, pattern=r"^(5min|10min|15min|30min|45min|1h|1\.5h|2h|3h|6h|12h|18h|24h|36h|48h|72h)$")
    probability: float | None = None  # [%], one of VALID_PROBABILITIES (core/precipitation.py)
    timestep_min: float = Field(5.0, ge=1, le=60)
    tc_method: str = "nrcs"  # kirpich, nrcs, giandotti, faa, kerby, kerby_kirpich
    hyetograph_type: str = "beta"  # beta, block, euler_ii
    hyetograph_alpha: float = 2.0
    hyetograph_beta: float = 5.0
    uh_model: Literal["scs", "snyder", "nash"] = "scs"
    snyder_ct: float | None = None
    snyder_cp: float | None = None
    nash_estimation: Literal["from_lutz", "from_urban_regression"] = "from_lutz"
    tc_runoff_coeff: float | None = None  # FAA's C, required by "faa"
    tc_retardance: float | None = None  # Kerby's N, required by "kerby" and "kerby_kirpich"
    morphometry: MorphometricParameters | None = None
    amc: Literal["I", "II", "III"] = "II"
    custom_precipitation: CustomPrecipitation | None = None
    morphometry_origin: MorphometryOrigin | None = None
    pmaxtp_grid: list[PmaxtpGridCell] | None = None
    areal_reduction_factor: float | None = None  # (0, 1]

    # model validator: duration and probability, or custom_precipitation
```

Pola dodatkowe (aktualny schemat w `backend/models/schemas.py`): `amc` (`"I"`/`"II"`/`"III"`, domyślnie `"II"`), `custom_precipitation` (`{"timestep_min": float > 0 i ≤ 1440, "depths_mm": [float ≥ 0, 1–2000 wartości, suma > 0]}` — zastępuje PMAXTP i hietogram; wtedy `duration` i `probability` mogą być puste) oraz `morphometry` (szybka ścieżka; `cn` jako float). Błędy walidacji: 400 `validation_error` jako `application/problem+json` ([ADR-059](decisions/0059-rest-errors-as-problem-json.md); opis po angielsku, po polsku z `Accept-Language: pl`).

`custom_precipitation.derived_from` (`"pmaxtp"`, `"imgw"`, `"chmu"` or null, [ADR-083](decisions/0083-provider-attribution-in-every-product.md) and its amendment of 2026-11-25): the series started as a copy of a PMAXTP hyetogram, or holds IMGW-PIB's archives or ČHMÚ's open data (Obserwator's series export), so the response carries those data's lines. `custom_precipitation.attribution` and `terms_notice` (lists, at most 20 lines of at most 1000 characters, `[]` by default) are the lines of the series' file, unchanged: each must be one of the lines of the data `derived_from` names, else 400 `validation_error` with reason `unknown_attribution_line` and `details.line`.

A PMAXTP design storm is made of whole time steps (Hydrolog ADR-0046): a `duration` that is not a whole number of `timestep_min` is refused before anything is computed (400 `validation_error`, `storm_not_whole_steps`, reason `not_multiple`), and so is an Euler II step shorter than 5 min, where the PMAXTP depth–duration curve starts (`euler_ii_step_below_curve`, reason `not_covered`; Hydrolog ADR-0042). The 5 min default divides every PMAXTP duration.

---

### 6.4 Response: Generate Hydrograph

**Pełna struktura:**
```json
{
  "watershed": { ... },
  "precipitation": {
    "source": "pmaxtp",
    "total_mm": 38.5,
    "pmaxtp_depth_mm": 38.5,
    "areal_reduction_factor": null,
    "duration_min": 60,
    "probability_percent": 10,
    "timestep_min": 5,
    "times_min": [5, 10, 15, ..., 60],
    "intensities_mm": [1.0, 2.5, 6.0, ..., 0.0],
    "effective_mm": [0.0, 0.0, 0.4, ..., 0.0],
    "interpolation": "thiessen",
    "pmaxtp_points": [...]
  },
  "hydrograph": {
    "times_min": [0, 5, 10, ..., 240],
    "discharge_m3s": [0, 2.3, 15.8, ..., 0.5],
    "peak_discharge_m3s": 42.3,
    "time_to_peak_min": 75,
    "total_volume_m3": 156780
  },
  "water_balance": {
    "total_precip_mm": 38.5,
    "total_effective_mm": ...,
    "runoff_coefficient": ...,
    "cn_used": 72.4,
    "retention_mm": ...,
    "initial_abstraction_mm": ...
  },
  "metadata": {
    "tc_min": 68.5,
    "tc_method": "nrcs",
    "hyetograph_type": "beta",
    "amc": "II",
    "uh_model": "scs",
    "nash_estimation": null,
    ...
  },
  "handoff": {...},
  "attribution": [...],
  "terms_notice": [...],
  "notices": [
    {"level": "warning", "code": "outside_applicability", "message": "Hydrogram jednostkowy SCS: powierzchnia zlewni = 100 km² – powyżej zakresu stosowania 0–51,8 km². Wynik może być niewiarygodny."}
  ],
  "hydrolog_version": "0.9.0",
  "formula_versions": {"beta_hyetograph": 1, "equal_area_slope": 1, "nrcs": 1, "scs": 1, "scs_cn_retention": 1, "scs_cn_runoff": 1, "thiessen_precipitation": 1, "tr55_cn": 1, "uh_convolution": 1}
}
```

`watershed` is the `WatershedResponse` of 6.2, `null` on the fast path (`morphometry` given). Models: `HydrographResponse`, `PrecipitationInfo`, `HydrographInfo`, `WaterBalance`, `HydrographMetadata` (the `nash_*` fields with the Nash model), `HydrographNotice`.

Wartości CN są liczbami zmiennoprzecinkowymi z jednym miejscem po przecinku (`morphometry.cn`, `land_cover_stats.weighted_cn`). W aktualnym schemacie: `water_balance.cn_used` (float, CN po przeliczeniu wg AMC), `metadata.amc`, `precipitation.source` (`"pmaxtp"`/`"custom"`); dla własnej serii `precipitation.probability_percent` i `metadata.hyetograph_type` są `null`. Schemat bazy danych bez zmian.

The response also has `attribution` and `terms_notice` ([ADR-083](decisions/0083-provider-attribution-in-every-product.md)): the lines the PMAXTP terms require (Nogat DEV-20.2, DEV-20.7) for a PMAXTP rainfall and for an own series with `derived_from: "pmaxtp"`, IMGW-PIB's S, P and RD for `"imgw"`, ČHMÚ's C and CP for `"chmu"`, empty lists for the user's own data; the hand-off `handoff` carries the same two fields when they are not empty.

`notices` (E5b-06; `[]` without warnings) are the warnings Hydrolog gave while it computed this hydrograph, identical ones once: `level` and `code` of Hydrolog's registry `hydrolog.NOTICES` (`outside_applicability`, called `outside_typical_range` up to Hydrolog 0.8.x, for the applicability range of a formula; `outside_unverified_range` for a typical range that awaits a published source, such as those of Nash's N and K) and `message` in Polish, worded by `core/hydrolog_notices.py` from the warning's details (the method or model, the input, its value and the range); a code without a Polish text keeps Hydrolog's English message. A Snyder hydrograph leaves out the warnings of the tc it does not use.

`hydrolog_version` and `formula_versions` (Nogat CMP-2.8, `core/formula_versions.py`) name the Hydrolog that computed the hydrograph and the `formula_version` of each of its formulas the result depends on, by the name of its spec: the weighting of the PMAXTP grid (`thiessen_precipitation` or the IDW's), the hyetograph, the SCS-CN retention and runoff, the AMC conversion (AMC I and III), the time of concentration and the unit hydrograph or Nash's IUH with its estimation, the convolution, and on the full path those of the delineated watershed (6.2). The hand-off's `result.computed_with` carries both. With `euler_ii` the hand-off's rainfall carries `depth_duration_mm`, the PMAXTP depth–duration curve the storm was built from (each duration weighed as the design depth and multiplied by the areal reduction factor; [ADR-088](decisions/0088-lutz-jg-at-request-time-and-the-euler-ii-curve-scaled-by-the-areal-reduction-factor.md)).

---

## 7. Typy Danych Wewnętrznych (Python)

### 7.1 Data Classes

No data class of a watershed, its parameters, hyetograph or hydrograph exists: the computation passes dicts (`CatchmentGraph.aggregate_stats`, `build_morph_dict_from_graph` of `core/watershed_service.py`) and the frozen dataclasses of its modules (e.g. `FlowPath` and `WatershedFlowPaths` of `core/divide_flow_path.py`, `Network` of `core/network_delineation.py`, `DesignHydrograph` of `core/handoff.py`), which the API turns into the models of §6. The hyetograph and the hydrograph are computed by Hydrolog (`hydrolog.precipitation`, `hydrolog.runoff`: `HydrographGenerator`, `NashIUH`) from its `hydrolog.morphometry.WatershedParameters`, which `MorphometricParameters` mirrors.

---

## 8. Migracje Bazy Danych

### 8.1 Alembic Migrations

**Struktura:**
```
migrations/
├── alembic.ini
├── env.py
└── versions/
    ├── 001_initial_schema.py                       # the schema squashed from the 28 earlier migrations (001–027 + merge d7af925de530)
    ├── 002_feedback.py                             # feedback (the testers' reports)
    ├── 003_outlet_flow_dist.py                     # outlet_flow_dist_m (ADR-054)
    ├── 004_flow_path_heads.py                      # flow path heads and overland segments (ADR-070)
    ├── 005_processing_runs.py                      # processing_runs, processing_units (ADR-071)
    ├── 006_drop_land_cover_cn_value.py             # drops land_cover.cn_value, valid_cn and idx_cn_value (ADR-075)
    ├── 007_feedback_context.py                     # feedback.context, comments on the old form's columns (ADR-084)
    └── 008_soil_hsg_assumed.py                     # soil_hsg.assumed: the gaps of the soil data (ADR-097)
```

The migration numbers of the schema written before the squash (e.g. 003, 005 and 006 of `stream_network`, 014, 017, 021, 025) are the old migrations, now part of `001_initial_schema.py`; the numbers given with [ADR-054](DECISIONS.md#adr-054-baza-odniesienia-dla-hydraulic_length_km--outlet_flow_dist_m) (003), [ADR-070](decisions/0070-flow-path-heads-measured-in-preprocessing.md) (004), [ADR-071](decisions/0071-pgw-units-and-boundary-event-routing.md) (005), [ADR-075](decisions/0075-cn-of-soil-cover-complexes.md) (006) and [ADR-084](decisions/0084-public-service-terms-limit-and-statistics.md) (007) are the files above.

**Przykład migracji (021 — bdot_streams + is_real_stream; before the squash, now part of `001_initial_schema.py`):**
```python
# migrations/versions/021_add_bdot_streams.py (removed by the squash)
from alembic import op
import sqlalchemy as sa
import geoalchemy2

def upgrade():
    op.create_table(
        'bdot_streams',
        sa.Column('id', sa.Integer, primary_key=True),
        sa.Column('geom', geoalchemy2.Geometry('LINESTRING', srid=2180), nullable=False),
        sa.Column('layer_type', sa.String(50), nullable=False),
        sa.Column('name', sa.String(200)),
        sa.Column('length_m', sa.Float),
    )
    op.create_index('idx_bdot_streams_geom', 'bdot_streams', ['geom'], postgresql_using='gist')
    op.create_index('idx_bdot_streams_type', 'bdot_streams', ['layer_type'])

    # Dodaj kolumnę is_real_stream do stream_network (ADR-044)
    op.add_column('stream_network', sa.Column('is_real_stream', sa.Boolean, nullable=True))

def downgrade():
    op.drop_column('stream_network', 'is_real_stream')
    op.drop_table('bdot_streams')
```

---

## 9. Rozmiary Danych i Storage

### 9.1 Szacunki Rozmiaru

**Dla gminy ~100 km² z NMT 1m (po eliminacji flow_network — [ADR-028](DECISIONS.md#adr-028-eliminacja-tabeli-flow_network-2026-02-17)):**

| Tabela | Liczba rekordów | Rozmiar rekordu | Total | Z indeksami |
|--------|----------------|----------------|-------|-------------|
| `precipitation_data` | 42,000 | ~80 bytes | 3.4 MB | ~7 MB |
| `land_cover` | 10,000 | ~500 bytes | 5 MB | ~10 MB |
| `stream_network` | ~20,000 | ~200 bytes | 4 MB | ~10 MB |
| `stream_catchments` | ~20,000 | ~1 KB | 20 MB | ~50 MB |
| `depressions` | ~600,000 | ~200 bytes | 120 MB | ~250 MB |
| `soil_hsg` | ~5,000 | ~500 bytes | 2.5 MB | ~5 MB |
| `sewer_nodes` | ~500 | ~300 bytes | 0.15 MB | ~0.5 MB |
| `sewer_network` | ~500 | ~300 bytes | 0.15 MB | ~0.5 MB |
| **TOTAL** | | | **~155 MB** | **~336 MB** |

> **Uwaga:** Eliminacja `flow_network` ([ADR-028](DECISIONS.md#adr-028-eliminacja-tabeli-flow_network-2026-02-17)) zmniejszyla rozmiar bazy o ~80% (z ~2.5 GB do ~330 MB dla 8 arkuszy NMT 1m).

---

### 9.2 Backup Strategy

Tylko w bazie są `feedback`, `sewer_nodes` i `sewer_network` (dane przesłane przez ludzi); pozostałe tabele odtwarza preprocessing. Co kopiować i jak odtwarzać: [USAGE „Backups”](USAGE.md#backups).

---

## 10. Data Validation

### 10.1 Data Quality Checks

**SQL queries do weryfikacji:**
```sql
-- Sprawdź duplikaty w precipitation
SELECT geom, duration, probability, COUNT(*)
FROM precipitation_data
GROUP BY geom, duration, probability
HAVING COUNT(*) > 1;

-- Sprawdź spójność stream_network ↔ stream_catchments
SELECT sn.threshold_m2, COUNT(DISTINCT sn.segment_idx) AS streams, COUNT(DISTINCT sc.segment_idx) AS catchments
FROM stream_network sn
LEFT JOIN stream_catchments sc ON sn.threshold_m2 = sc.threshold_m2 AND sn.segment_idx = sc.segment_idx
WHERE sn.source = 'DEM_DERIVED'
GROUP BY sn.threshold_m2;
```

---

## 11. Import i Export

### 11.1 Import NMT do bazy

> **Uwaga:** Od [ADR-028](DECISIONS.md#adr-028-eliminacja-tabeli-flow_network-2026-02-17) pipeline DEM nie importuje danych per-piksel do bazy. Zamiast tego generuje warstwy pochodne (stream_network, stream_catchments) bezposrednio z rastrow w pamieci (pyflwdir + numpy). Patrz `scripts/process_dem.py`.

---

### 11.2 Export GeoJSON

```python
import geopandas as gpd

# Read from PostGIS
gdf = gpd.read_postgis(
    "SELECT * FROM land_cover WHERE category = 'las'",
    engine,
    geom_col='geom'
)

# Export to GeoJSON
gdf.to_file('lasy.geojson', driver='GeoJSON')
```

---

## 12. Podsumowanie

### 12.1 Kluczowe Punkty

- **12 tables:** precipitation_data, land_cover, stream_network, stream_catchments, depressions, soil_hsg, bdot_streams, sewer_nodes, sewer_network (migration 001), feedback (002, `context` 007), processing_runs and processing_units (005); flow_network was dropped ([ADR-028](DECISIONS.md#adr-028-eliminacja-tabeli-flow_network-2026-02-17))
- **8 Alembic migrations** (001–008; 001 is the squashed initial schema)
- **Uklad wspolrzednych:** EPSG:2180 (PL-1992)
- **Indeksy przestrzenne (GIST)** dla wszystkich geometrii + partial indexes per threshold
- **Walidacja** przez CHECK constraints
- **Active stream_network thresholds:** 10000, 100000, 1000000, 10000000 m² since 2026-11-05 (`PIPELINE_THRESHOLDS_M2`; threshold 100 removed -- [ADR-030](DECISIONS.md#adr-030-usuniecie-progu-fa-100-m²-z-systemu))

### 12.2 Najważniejsze Constraints

✅ **Walidacja wartości:** imperviousness [0..1], precipitation_mm >= 0 (the CN check `valid_cn` went with `land_cover.cn_value`, migration 006)
✅ **Unique scenarios:** (geom, duration, probability) w precipitation_data
✅ **Unique streams:** (COALESCE(name, ''), threshold_m2, geohash) w stream_network
✅ **Spójność grafu:** downstream_segment_idx w stream_catchments → segment_idx

---

**Wersja dokumentu:** 1.11
**Data ostatniej aktualizacji:** 2026-12-24
**Status:** Approved

---

*Ten dokument definiuje pełny model danych systemu. Wszelkie zmiany w schemacie bazy wymagają migracji Alembic i aktualizacji tego dokumentu.*
