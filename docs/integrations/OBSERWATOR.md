# Integracja z Obserwatorem

**Wersja:** 1.18
**Data:** 2026-12-24 (Hydrograf 0.10.0 pins the tag `v3.12.0`, Obserwator 3.12.0, of Nogat's release set v0.11.0, range `>=3.12.0,<4`: §1, §11.1 and §11.2). 2026-12-13 (Hydrograf 0.8.4 pinned the tag `v3.10.0`, Obserwator 3.10.0, Nogat's release set v0.9.0 (candidate-24) of the release round of 2026-12-13, range `>=3.1.0,<4` unchanged: against `v3.9.8` 3.10.0 adds the scheduled downloads of its `store sync` (`--last-years`, `--pace-minutes`, `--dns-wait-minutes`; its ADR-056) and every ČHMÚ station of a listing without `--stations`, while `fetch_pmaxtp`, `build_pmaxtp_url` and the `Obserwator*Error` exceptions are unchanged; Hydrograf's code does not change: §1, §11.1 and §11.2). 2026-12-11 (Hydrograf 0.8.3 pinned the tag `v3.9.8`, Obserwator 3.9.8, Nogat's release set candidate-23 of the release round v0.8.0 of 2026-12-11, range `>=3.1.0,<4` unchanged: against `v3.9.7` only a browser test of its GUI changes, so `fetch_pmaxtp`, `build_pmaxtp_url` and the `Obserwator*Error` exceptions are unchanged; Hydrograf's code does not change: §1, §11.1 and §11.2). 2026-12-11 (Hydrograf 0.8.2 pinned the tag `v3.9.7`, Obserwator 3.9.7, Nogat's release set candidate-22 of the release round v0.8.0 of 2026-12-11, range `>=3.1.0,<4` unchanged (during the patch the tag `v3.9.6`): against `v3.5.1` `fetch_pmaxtp`, `build_pmaxtp_url` and the `Obserwator*Error` exceptions keep their signatures; 3.5.2 to 3.9.7 add data sources (among them Copernicus Marine and SMHI), the error code `rate_limited` and fixes, and 3.9.7 installs Kartograf `v0.12.0` for the extra `catchments`, none of which Hydrograf uses; Hydrograf's code does not change: §1, §11.1 and §11.2). 2026-12-03 (Hydrograf 0.8.1 pinned the tag `v3.5.1`, Obserwator 3.5.1, Nogat's release set candidate-20 of the release round of 2026-12-03, range `>=3.1.0,<4` unchanged: against `v3.5.0` `fetch_pmaxtp`, `build_pmaxtp_url` and the `Obserwator*Error` exceptions are unchanged, as 3.5.1 changes only its GUI (English addresses, Nogat's kit 1.4.2, the start page's Open Graph tags) and its hint that installs Kartograf `v0.10.1`). 2026-12-01 (Hydrograf 0.8.0 pinned the tag `v3.5.0`, Obserwator 3.5.0, Nogat's release set candidate-19 of the release round of 2026-12-01, range `>=3.1.0,<4` unchanged: against `v3.3.2` `fetch_pmaxtp`, `build_pmaxtp_url` and the `Obserwator*Error` exceptions it catches are those of 3.3.2 (3.4.0 to 3.5.0 add CAMELS-PL and the catchments of IMGW-PIB's gauges, the intervals of the quantiles, PIG-PIB's logger table, Nogat's kit 1.4.1 and the kit's charts and base maps in its GUI, and install Kartograf by the tag `v0.10.0` that Hydrograf pins too, for the extra `catchments`, which Hydrograf does not install): §1, §11.1 and §11.2). 2026-11-29 (Hydrograf 0.7.3 pinned the tag `v3.3.2`, Obserwator 3.3.2, Nogat's release set candidate-18 of the release round of 2026-11-29, range `>=3.1.0,<4` unchanged: against `v3.3.1` `fetch_pmaxtp`, `build_pmaxtp_url` and the `Obserwator*Error` exceptions it catches are those of 3.3.1 (3.3.2 reads Parquet series without Arrow's thread pools, so `series read` no longer aborts at exit, and carries Nogat's copies of standard 1.4 and kit 1.4.0 and fixes of its GUI's chart readout): §1, §11.1 and §11.2). 2026-11-28 (Hydrograf 0.7.1 pinned the tag `v3.3.1`, Obserwator 3.3.1, Nogat's release set candidate-17 of the release round of 2026-11-28, range `>=3.1.0,<4` unchanged: against `v3.3.0` `fetch_pmaxtp`, `build_pmaxtp_url` and the exceptions Hydrograf catches are unchanged; 3.3.1 changes the source classes of its stations (`nmhs` becomes `state`) and its GUI: §1, §11.1 and §11.2). 2026-11-25 (Hydrograf 0.7.0 pins the tag `v3.3.0`, Obserwator 3.3.0, Nogat's release set candidate-16, range `>=3.1.0,<4` unchanged: against `v3.2.1` `fetch_pmaxtp`, `build_pmaxtp_url` and the exceptions Hydrograf catches are unchanged; 3.3.0 adds the error code `no_data` to `ERROR_CODES`: §1, §11.1 and §11.2; the commit of the round is history). 2026-11-25 (Hydrograf 0.6.1 pinned the tag `v3.2.1`, Obserwator 3.2.1, range `>=3.1.0,<4`, of the release round of 2026-11-24: §1, §11.1 and §11.2; the commit of the round is history). 2026-11-24 (`develop`, 0.6.1.dev0, pinned the commit `1ffe40d` of Obserwator's `hotfix/3.2.1`, Obserwator 3.2.1, Nogat's release set candidate-13, range `>=3.1.0,<4` unchanged: against `v3.1.0` `fetch_pmaxtp`, `urls.py` and `exceptions.py` are unchanged; the request path `fetch._get` now offers each answer to the capture spool, which keeps no PMAXTP answer: §1, §11.1 and §11.2). 2026-11-22 (Hydrograf 0.6.0 pins the tag `v3.1.0`, Obserwator 3.1.0, range `>=3.1.0,<4`, of the release set of the release round of 2026-11-21: §1, §11.1 and §11.2; Obserwator's documents follow the Nogat standard 1.1; the commits of the round are history). 2026-11-22 (the pin `4bf0ce3`, 3.1.0.dev0, the head of Obserwator's `develop` in Nogat's release set candidate-11, with Nogat's copies of standard 1.1 after `de06926`; was `1a11df5`: Obserwator names ČHMÚ `chmu` and IMGW-PIB `IMGW` in its identifiers, Nogat ECO-082; `fetch_pmaxtp`, `urls.py`, `exceptions.py`, `PMaXTPResult` and `PMaXTPData` are unchanged, and of `fetch.py` only the docstring of `download_archives` changes). 2026-11-21 (the pin `1a11df5`, 3.1.0.dev0, the head of Obserwator's `develop` for the release round of 2026-11-21; was the tag `v3.0.1` of Hydrograf 0.5.2, Nogat's release set candidate-10: between `v3.0.1` and `1a11df5` only the docstrings of `fetch_pmaxtp` and `build_pmaxtp_url` change, PMAXTP being IMGW-PIB's quantiles and not the PMP of WMO-No. 1045; `exceptions.py`, `PMaXTPResult` and `PMaXTPData` are unchanged). 2026-11-15 (the pin `f4f6a8d` of the release set candidate-5 of Nogat, was `0394af7`: Obserwator adds the synop daily data and builds its analyses; `fetch_pmaxtp` and the three exceptions Hydrograf catches are unchanged). 2026-11-14 (the pin `0394af7` of the release set candidate-4 of Nogat, was `f9f4ee7`: Obserwator splits its store into a raw root and a data root, its ADR-017, takes the station details of hydro.imgw.pl, its ADR-021, and adds its GUI and stored analyses; `fetch_pmaxtp`, which reads no store, and the three exceptions Hydrograf catches are unchanged). 2026-11-14 (audit against the code of 2026-11-14: the pin `f9f4ee7` is that of the release set candidate-3 of Nogat; the `source` column holds `IMGW_PMAXTP` and only the KS quantiles are stored; `PMaXTPResult`; `ObserwatorValidationError` of `get_precipitation`; `GET /api/scenarios` in `api/endpoints/hydrograph.py`; the scope of the tests). 2026-11-10: Hydrograf pins Obserwator `f9f4ee7`, 3.0.0.dev0, the release set candidate-2 of Nogat (was `1ee5457`), and imports the package `obserwator`
**Status:** Aktywna

---

## 1. Przegląd

Hydrograf wykorzystuje [Obserwatora](https://github.com/Daldek/Obserwator) (do v3.0.0 IMGWTools) do automatycznego pobierania danych opadowych z IMGW (Instytut Meteorologii i Gospodarki Wodnej). Dane opadowe stanowią kluczowy input do generowania hydrogramów metodą SCS-CN.

**Pin i pakiet:** Hydrograf 0.10.0 pins the tag `v3.12.0` of Obserwator (version 3.12.0, Nogat's release set v0.11.0); Hydrograf 0.9.0 pinned the tag `v3.11.1`; Hydrograf 0.8.4 pinned the tag `v3.10.0` of Obserwator (version 3.10.0, Nogat's release set v0.9.0, candidate-24 of the release round of 2026-12-13); Hydrograf 0.8.3 pinned the tag `v3.9.8` (3.9.8, Nogat's release set candidate-23 of the release round v0.8.0 of 2026-12-11); Hydrograf 0.8.2 pinned the tag `v3.9.7` (3.9.7, Nogat's release set candidate-22 of the release round v0.8.0 of 2026-12-11; during the patch the tag `v3.9.6`); Hydrograf 0.8.1 pinned the tag `v3.5.1` (3.5.1, Nogat's release set candidate-20 of the release round of 2026-12-03); Hydrograf 0.8.0 pinned the tag `v3.5.0` (3.5.0, Nogat's release set candidate-19 of the release round of 2026-12-01); Hydrograf 0.7.3 pinned the tag `v3.3.2` (3.3.2, Nogat's release set candidate-18 of the release round of 2026-11-29); Hydrograf 0.7.1 pinned the tag `v3.3.1` (3.3.1, Nogat's release set candidate-17 of the release round of 2026-11-28); Hydrograf 0.7.0 pinned the tag `v3.3.0` (3.3.0, Nogat's release set candidate-16 of the release round of 2026-11-25; during the round the commit `2637350` of `chore/release-3.3.0`); Hydrograf 0.6.1 pinned the tag `v3.2.1` (3.2.1, the release round of 2026-11-24; during the round the commit `1ffe40d` of `hotfix/3.2.1`, Nogat's release set candidate-13); Hydrograf 0.6.0 pinned the tag `v3.1.0` (3.1.0, the release set of the release round of 2026-11-21; during the round the commits of its `develop`, last `4bf0ce3`, 3.1.0.dev0, of Nogat's release set candidate-11; Hydrograf 0.5.0 to 0.5.2 pinned its tags, 0.5.2 `v3.0.1`) and imports the package `obserwator` (`fetch_pmaxtp`, the exceptions `ObserwatorConnectionError`, `ObserwatorDataError`, `ObserwatorValidationError`). Dokumenty wyniku i błędu Obserwatora (standard Nogata 1.1) nie dotyczą Hydrografa, który woła tylko funkcję biblioteki. `fetch_pmaxtp` asks IMGW-PIB directly and reads no store, so Obserwator's raw and data roots (its ADR-017, `OBSERWATOR_RAW_ROOT`, `OBSERWATOR_ROOT`) are not set for Hydrograf.

### 1.1 Co to jest Obserwator?

Obserwator to biblioteka Python do:
- **Pobierania danych opadowych** z serwisu IMGW (maksymalne opady prawdopodobne — PMAXTP)
- **Three series** of the PMAXTP precipitation: the quantiles (KS), their upper confidence bounds (SG) and the estimation errors (RB)
- **Obsługi 432 scenariuszy** per punkt (16 duracji x 27 prawdopodobieństw)

### 1.2 Dlaczego integracja?

| Problem | Rozwiązanie |
|---------|-------------|
| Ręczne pobieranie danych z IMGW | Automatyczne pobieranie przez `fetch_pmaxtp()` |
| Brak spójności formatów CSV | One object, `PMaXTPResult` (its `data`, a `PMaXTPData`) |
| Punktowe dane wymagają interpolacji | Grid preprocessing; at runtime the watershed mean by Thiessen polygons ([ADR-069](../decisions/0069-pmaxtp-watershed-mean-by-thiessen-polygons.md)) |
| Manualny import do bazy danych | Pipeline INSERT ON CONFLICT z grid WGS84 |

**Decyzja:** [ADR-008](../DECISIONS.md#adr-008-bezposrednia-zaleznosc-imgwtools) — użycie IMGWTools (obecnie Obserwator) zamiast manualnych importów CSV.

---

## 2. Architektura Integracji

```
┌─────────────────────────────────────────────────────────────────────┐
│                         PRZEPŁYW DANYCH                             │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  Użytkownik / Panel Admin                                           │
│      │                                                              │
│      │ (bbox WGS84 / --skip-precipitation)                          │
│      ▼                                                              │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │                    bootstrap.py                              │   │
│  │  Krok 6: Preprocessing opadów (opcjonalny)                  │   │
│  └─────────────────┬───────────────────────────────────────────┘   │
│                    │                                                │
│                    ▼                                                │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │            preprocess_precipitation.py                       │   │
│  │                                                             │   │
│  │  1. BBox WGS84 → siatka punktów (grid_spacing_km)          │   │
│  │  2. Per punkt: fetch_pmaxtp(lat, lon)                       │   │
│  │     └─→ Obserwator → serwis IMGW                            │   │
│  │  3. Rate limiting (0.5s między żądaniami)                   │   │
│  │  4. INSERT ON CONFLICT DO UPDATE → PostGIS                  │   │
│  │  5. Reprojekcja → EPSG:2180                                 │   │
│  └─────────────────┬───────────────────────────────────────────┘   │
│                    │                                                │
│                    ▼                                                │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │               PostgreSQL + PostGIS                           │   │
│  │                                                             │   │
│  │  Tabela: precipitation_data                                 │   │
│  │  (id, geom EPSG:2180, duration, probability,               │   │
│  │   precipitation_mm, source, updated_at)                     │   │
│  └─────────────────┬───────────────────────────────────────────┘   │
│                    │                                                │
│                    │  Runtime (API request)                         │
│                    ▼                                                │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │              core/precipitation.py                           │   │
│  │                                                             │   │
│  │  thiessen_cells(boundary) → areal_depth(cells, D, p)         │   │
│  │  → Thiessen polygons of the grid points in the watershed    │   │
│  │  → mean weighted by area (Hydrolog thiessen_polygons)       │   │
│  │  → precipitation_mm                                         │   │
│  └─────────────────┬───────────────────────────────────────────┘   │
│                    │                                                │
│                    ▼                                                │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │  Endpoint: POST /api/v1/jobs (hydrograph generate)          │   │
│  │  → Hietogram → Hydrolog → Hydrogram                        │   │
│  └─────────────────────────────────────────────────────────────┘   │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 3. Konfiguracja

The grid of the PMAXTP points is set by the options of `scripts/preprocess_precipitation.py`:
`--spacing` (km, default 2.0) and `--delay` between the requests to IMGW (s, default 0.5);
step 6 of the bootstrap uses the defaults. A smaller spacing gives a finer interpolation and
a longer preprocessing (more points, more HTTP requests). Obserwator reads its own settings
from `OBSERWATOR_<KEY>`, the shared `NOGAT_<KEY>` and `nogat.toml`.

---

## 4. Tabela bazy danych: `precipitation_data`

| Kolumna | Typ | Opis |
|---------|-----|------|
| `id` | SERIAL | PK |
| `geom` | GEOMETRY(Point, 2180) | Lokalizacja punktu pomiarowego (EPSG:2180) |
| `duration` | VARCHAR | Czas trwania opadu (np. `5min`, `1h`, `24h`) |
| `probability` | FLOAT | Prawdopodobieństwo [%] |
| `precipitation_mm` | FLOAT | Wysokość opadu [mm] |
| `source` | VARCHAR | The source of the data: `IMGW_PMAXTP` (the preprocessing stores only the KS quantiles, `get_precipitation`) |
| `updated_at` | TIMESTAMP | Data ostatniej aktualizacji |

**Indeksy:** a GiST spatial index on `geom` (the grid points near a watershed and the nearest points of the IDW, KNN `<->`), btree indexes on `duration`, `probability` and the pair.

---

## 5. Moduły Hydrografa korzystające z Obserwatora

| Moduł | Import / Użycie | Zastosowanie |
|-------|-----------------|--------------|
| `scripts/preprocess_precipitation.py` | `from obserwator import fetch_pmaxtp` | Grid preprocessing — pobieranie danych opadowych per punkt |
| `scripts/analyze_watershed.py` | `from obserwator import fetch_pmaxtp` | Skrypt CLI — fetch opadu dla pojedynczego punktu |
| `core/precipitation.py` | (pośrednio, operuje na tabeli `precipitation_data`) | Validation, the watershed mean by Thiessen polygons, IDW at a point without a boundary |
| `api/endpoints/hydrograph.py` | (pośrednio, przez `areal_depth()` / `point_depth()`) | Endpoint generowania hydrogramu |
| `api/endpoints/hydrograph.py` (`GET /api/v1/hydrograph/scenarios`) | (pośrednio, definiuje dostępne duracje/prawdopodobieństwa) | Lista scenariuszy |

---

## 6. Pipeline preprocessing

### 6.1 Miejsce w bootstrap.py

Preprocessing opadów to **krok 6** w orchestratorze `bootstrap.py`. Może być pominięty flagą `--skip-precipitation`.

```bash
# Pełny bootstrap (z opadami)
.venv/bin/python -m scripts.bootstrap \
    --bbox "20.8,52.1,21.2,52.4"

# Bootstrap bez opadów
.venv/bin/python -m scripts.bootstrap \
    --bbox "20.8,52.1,21.2,52.4" \
    --skip-precipitation
```

### 6.2 Algorytm preprocessingu

1. **Parsowanie bbox** — WGS84 (min_lon, min_lat, max_lon, max_lat)
2. **Generowanie siatki** — grid punktów co `--spacing` km w obrębie bbox
3. **Iteracja po punktach** — dla każdego punktu siatki:
   - `fetch_pmaxtp(latitude=..., longitude=...)` → `PMaXTPResult`
   - Rate limiting: `sleep(--delay)` między żądaniami
4. **INSERT do bazy** — `INSERT ON CONFLICT DO UPDATE` (aktualizacja istniejących punktów)
5. **Reprojekcja** — geometrie przechowywane w EPSG:2180

### 6.3 Struktura odpowiedzi Obserwatora

```python
from obserwator import fetch_pmaxtp

result = fetch_pmaxtp(latitude=52.23, longitude=21.01)

# Trzy rozkłady statystyczne:
result.data.ks   # Rozkład kwantylowy (domyślny)
result.data.sg   # Górna granica przedziału ufności
result.data.rb   # Błąd estymacji

# Każdy rozkład zawiera macierz:
# 16 duracji × 27 prawdopodobieństw = 432 scenariusze
```

**Dostępne duracje:** 5min, 10min, 15min, 30min, 45min, 1h, 1.5h, 2h, 3h, 6h, 12h, 18h, 24h, 36h, 48h, 72h

**Dostępne prawdopodobieństwa:** 0.01, 0.02, 0.03, 0.05, 0.1, 0.2, 0.3, 0.5, 1, 2, 3, 5, 10, 20, 30, 40, 50, 60, 70, 80, 90, 95, 98, 98.5, 99, 99.5 i 99.9% (27 wartości). `PMaXTPData.get_precipitation(duration_minutes, probability_percent)` takes the percentage as a `float` and only one of these values; any other raises `ObserwatorValidationError` (`validation_error`).

---

## 7. API endpoints

### 7.1 The job `hydrograph generate` (`POST /api/v1/jobs`)

Wewnętrznie korzysta z danych opadowych:
1. The Thiessen cells of the watershed (`pmaxtp_grid` of the delineation, or computed from the boundary on the full path) → `areal_depth(cells, duration, probability)`; without a boundary `point_depth()` (IDW at the point)
2. The mean of the scenario's depths at the grid points of `precipitation_data`, weighted by area
3. Wynikowy opad [mm] → hietogram → hydrolog → hydrogram

**Parametry opadowe w request:**
- `duration` — czas trwania opadu (np. `1h`, `24h`)
- `probability` — prawdopodobieństwo [%] (np. `1`, `10`, `50`)

**The terms of PMAXTP** (https://klimat.imgw.pl/opady-maksymalne; Nogat DEV-20.2, DEV-20.7,
[ADR-083](../decisions/0083-provider-attribution-in-every-product.md)): every product with the data, all of them processed here, carries the source with
the address of the PMAXTP page, the note that the data were processed and the monograph of
the project, then the link to the PMAXTP terms (Nogat ECO-065: linked, never summarised). The response has them in `attribution` and `terms_notice`, from
`backend/core/attribution.py`.

### 7.2 `GET /api/v1/hydrograph/scenarios`

Zwraca dostępne kombinacje parametrów:
- Lista duracji
- Lista prawdopodobieństw
- Metody tc, typy hietogramów itp.

---

## 8. The design depth (ADR-069)

### 8.1 Module: `core/precipitation.py`

The design depth of a watershed is the mean of the PMAXTP grid points weighted by the
areas of their Thiessen polygons inside it (KZGW 2017, ch. II, eq. 2.1):

```
                Σ (precipitation_i × area_i)
precipitation = ────────────────────────────
                        Σ area_i
```

- `thiessen_cells(boundary, db)`: the grid points within 5 km of the watershed's bounding
  box, their Voronoi polygons clipped to the watershed (`area_km2` > 0).
- `areal_depth(cells, duration, probability, db)`: Hydrolog's `thiessen_polygons` over
  the scenario's depths at the cells.
- `point_depth(point, duration, probability, db)`: without a boundary, Hydrolog's
  `inverse_distance_weighting` of the 4 nearest points (KNN `<->`, EPSG:2180), power 2.

### 8.2 Validation

`core/precipitation.py` checks:
- that the duration and the probability are in the allowed sets;
- that every cell given back is a point of the grid (within 1 m), else
  `UnknownGridPointError` (400 `pmaxtp_grid_point_unknown` for the request's
  `pmaxtp_grid`).

---

## 9. Testy

### 9.1 Testy jednostkowe

```bash
# Testy precipitation (walidacja, IDW, scenariusze)
cd backend && .venv/bin/python -m pytest tests/unit/test_precipitation.py -v

# Testy preprocess_precipitation (bbox parsing, grid generation)
cd backend && .venv/bin/python -m pytest tests/unit/test_preprocess_precipitation.py -v
```

### 9.2 Zakres testów

| Plik testowy | Zakres |
|-------------|--------|
| `test_precipitation.py` | The validation of the durations and probabilities, the Thiessen cells, the watershed mean (`areal_depth`), the IDW at a point (`point_depth`), the duration mapping |
| `test_preprocess_precipitation.py` | The bbox parsing and the grid of points |

---

## 10. Ograniczenia i przyszły rozwój

### 10.1 Obecne ograniczenia

| Ograniczenie | Opis |
|-------------|------|
| Zasięg geograficzny | Tylko Polska (14.0-24.2°E, 49.0-54.9°N) |
| Typ danych | Dane punktowe — the watershed mean by Thiessen polygons ([ADR-069](../decisions/0069-pmaxtp-watershed-mean-by-thiessen-polygons.md)); IDW at a point without a boundary |
| Rozkład domyślny | Only KS (the quantiles) is stored in `precipitation_data`; SG and RB are neither stored nor used |
| Aktualizacja | Wymagany manualny re-run preprocessingu przy aktualizacji danych IMGW |
| Areal reduction | The watershed mean of point depths is reduced only by the user's own `areal_reduction_factor` (none by default; KZGW 2017, p. 105: up to 10 % for 10–100 km²); decided in [ADR-069](../decisions/0069-pmaxtp-watershed-mean-by-thiessen-polygons.md) |

### 10.2 Przyszłe rozszerzenia

- [x] **Agregacja powierzchniowa** — the watershed mean by Thiessen polygons and the user's optional areal reduction factor ([ADR-069](../decisions/0069-pmaxtp-watershed-mean-by-thiessen-polygons.md), 2026-11-05)
- [ ] **Użycie rozkładów SG/RB** — udostępnienie górnej granicy i błędu estymacji w API
- [ ] **Automatyczna aktualizacja** — cykliczne odświeżanie danych opadowych
- [ ] **Cache HTTP** — cachowanie odpowiedzi Obserwatora dla tych samych współrzędnych
- [ ] **Równoległy download** — async/parallel fetch dla przyspieszenia preprocessingu

---

## 11. Wymagania

### 11.1 Instalacja

```
# In backend/pyproject.toml ([tool.uv.sources]; the range in dependencies is "obserwator>=3.12.0,<4"):
obserwator = { git = "https://github.com/Daldek/Obserwator.git", tag = "v3.12.0" }
```

### 11.2 Repozytorium

- **GitHub:** https://github.com/Daldek/Obserwator
- **Tag:** `v3.12.0` (on GitHub, tag object `95091b8`, commit `7fc6c89`, Nogat's release set v0.11.0; Hydrograf 0.9.0 pinned the tag `v3.11.1`; Hydrograf 0.8.4 pinned the tag `v3.10.0`, tag object `b4ea615`, commit `25791e3`, Nogat's release set v0.9.0, candidate-24; Hydrograf 0.8.3 pinned the tag `v3.9.8`, commit `797e796`, candidate-23; during the round of 0.8.4 `develop` pinned Obserwator's commits `a18a1ae`, then `efda7db`; Hydrograf 0.8.2 pinned the tag `v3.9.7`, commit `6900876`, candidate-22; Hydrograf 0.8.1 pinned the tag `v3.5.1`, commit `043a570`, candidate-20; Hydrograf 0.8.0 pinned the tag `v3.5.0`, commit `9495553`, candidate-19; Hydrograf 0.7.3 pinned the tag `v3.3.2`, commit `e4fb74d`, candidate-18; Hydrograf 0.7.1 pinned the tag `v3.3.1`, commit `78a0653`, candidate-17)
- **Wersja:** 3.12.0 (tag `v3.12.0`, commit `7fc6c89085236b4ccd6ac4d3716e2f9c1726280f`). 3.10.0 (tag `v3.10.0`, commit `25791e34eeb3a3a499d88337e9ed3a16cce7a385`); against `v3.9.8`, the tag of Hydrograf 0.8.3, `fetch.py`, `urls.py` and `exceptions.py` are unchanged, so `fetch_pmaxtp`, `build_pmaxtp_url` and the exceptions Hydrograf catches are those of 3.9.8; 3.10.0 adds the scheduled downloads of `store sync` (one call per entry of a scheduler such as Archiwista's, `--last-years`, `--pace-minutes`, `--dns-wait-minutes`) and takes every ČHMÚ station of a dataset's listing when `--stations` is absent, none of which Hydrograf uses; Hydrograf's code does not change. 3.9.8 (tag `v3.9.8`, commit `797e79688b95bc84a4a88636058207eecc880082`); against `v3.9.7`, the tag of Hydrograf 0.8.2, only a browser test of its GUI changes, so `fetch_pmaxtp`, `build_pmaxtp_url` and the exceptions Hydrograf catches are unchanged; Hydrograf's code does not change. 3.9.7 (tag `v3.9.7`, commit `6900876227305adaeaace4b1b8a6213bf6db1493`); against `v3.5.1`, the tag of Hydrograf 0.8.1, `fetch_pmaxtp`, `build_pmaxtp_url` and the exceptions Hydrograf catches keep their signatures; 3.5.2 to 3.9.7 add data sources (among them Copernicus Marine and SMHI), the error code `rate_limited` and fixes, and 3.9.7 installs Kartograf `v0.12.0` for the extra `catchments`, none of which Hydrograf uses; Hydrograf's code does not change. 3.5.1 (tag `v3.5.1`, commit `043a5706b9c00d466d2d97d17d59a3c8aebc404f`); against `v3.5.0` only its GUI and its hint that installs Kartograf `v0.10.1` change. 3.5.0 (tag `v3.5.0`, commit `9495553485e8f1c4d8530bb1525344f1a811a9d6`); against `v3.3.2`, the tag of Hydrograf 0.7.3, `fetch_pmaxtp`, `build_pmaxtp_url` and the exceptions Hydrograf catches are unchanged; 3.4.0 to 3.5.0 add CAMELS-PL and the catchments of IMGW-PIB's gauges, the intervals of the quantiles, PIG-PIB's logger table, Nogat's kit 1.4.1 and the kit's charts and base maps in its GUI, and install Kartograf by the tag `v0.10.0` for the extra `catchments`, none of which Hydrograf uses. 3.3.2 (tag `v3.3.2`, commit `e4fb74d9bccb7733c02836bd3ece219d28015029`); against `v3.3.1`, the tag of Hydrograf 0.7.1, `fetch_pmaxtp`, `build_pmaxtp_url` and the exceptions Hydrograf catches are unchanged; 3.3.2 reads Parquet series without Arrow's thread pools, so `series read` no longer aborts at exit, and carries Nogat's copies of standard 1.4 and kit 1.4.0 and fixes of its GUI's chart readout, which Hydrograf does not use. 3.3.1 (tag `v3.3.1`, commit `78a065309f222a8107d02c1a68c7792e7cd884bd`); against `v3.3.0`, the tag of Hydrograf 0.7.0, `fetch_pmaxtp`, `build_pmaxtp_url` and the exceptions Hydrograf catches are unchanged; 3.3.1 renames the source class `nmhs` to `state`, makes PIG-PIB a state service and bounds its night build, which Hydrograf does not use. 3.3.0 (tag `v3.3.0`; during the round the commit `2637350d009896d4554b3b252a725c7613897f5d`); against `v3.2.1`, the tag of Hydrograf 0.6.1, `fetch_pmaxtp`, `build_pmaxtp_url` and the exceptions Hydrograf catches (`ObserwatorConnectionError`, `ObserwatorDataError`, `ObserwatorValidationError`) are unchanged, and 3.3.0 adds the error code `no_data` to `ERROR_CODES`. 3.2.1 (tag `v3.2.1`; during its round the commit `1ffe40d03eb57f8b155542782d3c11a9b27163cb`); against `v3.1.0`, the tag of Hydrograf 0.6.0, `fetch_pmaxtp`, `build_pmaxtp_url` and `exceptions.py` are unchanged. 3.1.0 (tag `v3.1.0`): during its round Hydrograf pinned the commits of its `develop`, last `4bf0ce33f19aa4a57cf8e7bfd0971fcc0cefe3e3` (3.1.0.dev0, Nogat's release set candidate-11); against `v3.0.1`, the tag of Hydrograf 0.5.2, `fetch_pmaxtp` (`fetch.py`) and `build_pmaxtp_url` (`urls.py`) changed only in their docstrings there, and `exceptions.py` and the PMAXTP models were unchanged
- **`fetch_pmaxtp`:** `fetch_pmaxtp(latitude, longitude, *, method="POT", timeout=30.0, validate_coords=True)`; `method` was positional in 2.1.0 and Hydrograf passes only `latitude=` and `longitude=`. Failures are `ObserwatorValidationError`, `ObserwatorConnectionError` and `ObserwatorDataError` (`IMGW*Error` before the rename); both call sites of Hydrograf catch these three and let every other exception surface (`tests/unit/test_imgw_call_sites.py`).
- **uv:** the tag is on GitHub, so `uv lock`, `uv sync --locked` and the image build resolve it anywhere, within the range `obserwator>=3.12.0,<4` (REL-5.3, REL-5.6).

---

**Wersja dokumentu:** 1.18
**Ostatnia aktualizacja:** 2026-12-24
