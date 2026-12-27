# Hydrograf: instructions for agents developing the project

Hydrograf is a service for watershed delineation, catchment parameters and design
hydrographs in Poland: FastAPI over PostGIS and a page for its operator, built on Hydrolog (calculations) and Kartograf (spatial data); the design rainfall
depth is the user's (ADR-099). Profile `app` (DEV-1.1; `ecosystem.yaml` is authoritative).
Introduction: [README.md](README.md). The Nogat standard (1.9 at Nogat v0.9.0; the copies
Hydrograf holds and their versions: `schemas/nogat/README.md`) is in
[standards/](https://github.com/Daldek/Nogat/tree/main/standards)
(DEVELOPMENT_STANDARDS, DOCUMENTATION_STANDARDS, AGENT_INTERFACE, ERROR_REGISTRY, COMPUTATIONS).

## Critical rules

- Work on a topic branch `<type>/<topic>` from `develop`; Conventional Commits in English
  with a scope (`feat(api): ...`, DEV-4.1); author `Daldek <git@debever.pl>` set per
  repository (DEV-4.2); no AI attribution in messages (DEV-4.3). Without the author's
  approval in the session never merge, tag, publish or rewrite shared history (DEV-3.3);
  pushing the topic branch is allowed.
- Run `scripts/gate.sh` before every commit and do not commit while it fails (DEV-7.6).
- A change of a public interface or across modules starts with a plan (DEV-17.4), kept with
  the working documents outside the repository (ECO-116), that the author approves
  (`Approved:` line); decisions with alternatives are ADRs in `docs/DECISIONS.md` (DEV-17.2).
- Priorities, in this order: security of data (validate inputs, parameterised SQL, no
  secrets in the repository: DEV-13.1, DEV-13.4); clarity and simplicity (no premature
  abstraction); efficiency only where a measurement shows a problem. If the simpler
  solution is slower, take it; if the safer one is less readable, take the safer one.
- The runtime path is SQL over PostGIS plus the in-memory `CatchmentGraph` (ADR-001,
  ADR-021, ADR-022); rasters are processed only by the preprocessing pipeline in
  `backend/scripts/`. PostGIS is required.
- Hydrolog and Kartograf are used only through their public API. They are
  pinned in `[tool.uv.sources]` of `backend/pyproject.toml`, between releases by the commit
  of Nogat's current release set, in a release by their tags, with the ranges of REL-5.6 in
  `dependencies` (REL-5.3, REL-6.4, ADR-060, ADR-061). Obserwator is no dependency
  (ADR-099): the form only names it as a place to look a design depth up, and the browser
  imports its series export (CSV) as an own rainfall series; Hydrograf never calls it.
  Kartograf writes into the store `cache/kartograf/` (ADR-061): every script passes
  `root=` and `cache=` explicitly. A missing function is a
  GitHub issue labelled `request` in the producer's repository (DEV-17.5), not a workaround.
- The SCS-CN method is valid for catchments up to 250 km²; the API memory limit is 8 GB.
- Python only from `backend/.venv`, through `uv run` in `backend/` (DEV-6.2).
  `backend/uv.lock` is committed; install with `uv sync --locked` (DEV-6.3).
- Data and caches stay outside Git: `data/`, `instance/` and `cache/` are ignored; never put downloaded
  data or temporary files in the repository.
- Code, identifiers, comments, docstrings, logs, commit messages, ADRs, plans and documents
  are English (DEV-2.1); the user interface is Polish (DEV-2.2). New and edited text is
  English; what is still Polish is listed under Deviations.
- Errors: raise a `HydrografError` subclass (`core/errors.py`) with a message ID of the
  catalogue `core/messages.py` (English and Polish text) and a `reason`; never an
  `HTTPException`, never a code outside the registry (ERR-1). `core/_errors.py` is generated:
  `uv run python -m scripts.generate_errors` after the registry in `schemas/nogat/` changes.
- A script of `backend/scripts/` declares its options on `scripts/_cli.Parser`, its help with `tr(pl, en)`, and
  runs through `scripts/_cli.run` (Nogat AGI §3).
  `tests/unit/test_scripts_cli.py` checks every script.
- Names carry units: `area_km2`, `elevation_m`, `discharge_m3_per_s`, `time_concentration_min`,
  `slope_percent`, `precipitation_mm`, `length_km` (DEV-8.2).
- No page for people (ADR-104): map, guide, regulamin and reports are the front's (Latarnik), which
  reads the public API; a need of the page is a command or a collection here. The operator's page
  `/admin/` is `backend/api/admin_page/`: plain files without a build step, every address in them
  relative, colours, fonts, radii and shadows only from its `tokens.css`. That file and
  `backend/api/nogat/` (the kit's API page at `/api/v1/docs/`, Nogat AGI-6.12) are copies of Nogat's,
  never edited here (DEV-15.6). MapLibre GL JS 6.14.0 is vendored in `vendor/` as published (`-text` in
  `.gitattributes`), with its licence. The page's CSP is in `api/endpoints/admin_page.py`.
- Who may ask is decided in one place, `api/front.py` with Tuga's layer (ADR-101): the
  clients' keys, the trusted proxy, the hosts. A credential comes only from a file, through
  `core/credentials.py`, never from a variable that holds it (DEV-13.1).
- Public service (ADR-084): the client's address never reaches the front end or any log,
  not even in a traceback (DEV-12.5); it lives only in the memory of
  `api/traffic.py` and of that layer. `core/nogat_logging.py` is a copy of Nogat's module, never edited here.
  The request limit, the daily totals and the jobs are per process, so the API runs one
  uvicorn process (no `--workers`); a change that needs more processes needs a shared
  store first.
- The REST API is `/api/v1` from the command catalog `api/catalog.py` (ADR-091): a new
  operation is a command there (its model, texts in English and Polish, examples, codes),
  answered as the envelope of `api/envelope.py`; a command that can outlast a request is
  `long` and runs only as a job. Only the OGC API stays outside it, at `/ogcapi/`.
- A change that users see ships with its `docs/CHANGELOG.md` entry in the same commit
  (DOC-7.2); the progress note is updated before the last commit of a session (DEV-17.3).

## Environment and commands

```bash
cd backend && uv sync --locked          # environment in backend/.venv
scripts/gate.sh                         # ruff format, ruff check, mypy, pytest + coverage, commits
uv run pytest tests/unit -q             # in backend/: a part of the tests, no coverage
uv run pytest tests/e2e -m e2e          # in backend/: a running instance and the operator's page (PostGIS; once: uv run playwright install chromium)
docker compose up -d db                 # PostGIS; the compose files do not publish its port to the host
uv run alembic upgrade head             # in backend/: migrations
uv run uvicorn api.main:app --reload    # in backend/: API on :8000
uv run python -m scripts.bootstrap --bbox "20.8,52.1,21.2,52.4"   # one-off preprocessing
uv run python -m scripts.generate_formulas    # in backend/: docs/FORMULAS.md from scripts/formula_specs.py
uv run python -m scripts.generate_interface   # in backend/: interface/ (Nogat AGI-4.5) after a change of the API, the catalog, the settings or the registry; --check fails when stale
uv run python -m scripts.generate_schemas     # in backend/: schemas/hydrograf-*.schema.json (AGI-4.1) after a change of a result model
```

Python 3.12 or newer. The default run and the gate leave out the markers `live`, `db`,
`benchmark` and `e2e`; `slow` is registered and not used yet (DEV-10.1). Coverage floor:
`fail_under = 80` in `backend/pyproject.toml` (DEV-7.5).

Running the service: `docker compose up -d` serves the stack on port 8080 with
`docker-compose.override.yml` (`--reload`, `./backend:/app` mounted, `read_only` off);
never add `user:` to the override: it clashes with `cap_drop: ALL` and breaks file
operations. Production and the other deployment steps: `docs/USAGE.md`, "Deploy".

## Code map

```
backend/                 # the Python project: pyproject.toml, uv.lock, .venv (not a package)
├── api/                 # FastAPI: main.py, catalog.py, envelope.py, jobs.py, errors.py,
│                        #   front.py, traffic.py, endpoints/, dependencies/, admin_page/
├── core/                # business logic, config, credentials, database, errors, messages
├── models/schemas.py    # Pydantic request and response models
├── scripts/             # preprocessing CLI (bootstrap.py is the orchestrator), README.md
├── utils/               # geometry, raster, sheet and NMT-coverage helpers, the Kartograf
│                        #   store, the Archiwista project
├── migrations/          # Alembic
└── tests/               # unit, integration, contract, performance, e2e, fixtures
instance/                # the map's files and tiles that the pipeline makes (ignored by Git)
docker/ docker-compose*.yml   # nginx configuration, PostGIS, API and web containers
scripts/                 # gate.sh, check-commits.sh, staging-compose.sh
docs/                    # documentation
```

The full module map is in `docs/ARCHITECTURE.md` (backend §2.1).

## Documentation map

| For | Read |
|---|---|
| Configuration, admin key, second instance, service logs | [docs/USAGE.md](docs/USAGE.md) |
| Scope (in and out), product requirements | [docs/SCOPE.md](docs/SCOPE.md), [docs/PRD.md](docs/PRD.md) |
| Architecture, database schema | [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/DATA_MODEL.md](docs/DATA_MODEL.md) |
| Decisions | [docs/DECISIONS.md](docs/DECISIONS.md) (index; ADR-001 to 057), [docs/decisions/](docs/decisions/) (ADR-058 and later) |
| The producers | [docs/integrations/](docs/integrations/) (KARTOGRAF, HYDROLOG; OBSERWATOR, the record of the integration removed by ADR-099) |
| Calculations | [docs/COMPUTATION_PIPELINE.md](docs/COMPUTATION_PIPELINE.md) |
| What Hydrograf decides on numbers: gaps, covers, soils, areas, which source wins (CMP-1.8) | [docs/FORMULAS.md](docs/FORMULAS.md) |
| Open items | [docs/BACKLOG.md](docs/BACKLOG.md), [docs/TECHNICAL_DEBT.md](docs/TECHNICAL_DEBT.md) |
| Preprocessing scripts | [backend/scripts/README.md](backend/scripts/README.md) |
| Changes for users | [docs/CHANGELOG.md](docs/CHANGELOG.md) |

## Session workflow

Start (DEV-17.1): read this file and the progress note, run `git status` and
`git log --oneline -10`, confirm the branch, list the open GitHub issues labelled `request`.
The progress note and the plans are kept outside the repository (ECO-116); the host's local
agent configuration says where. Work on a topic branch from `develop` (DEV-3.1). End: update
the progress note (DEV-17.3) and the CHANGELOG (DOC-7.2). Change only this repository (DEV-17.5).

Large tasks are split into small logical pieces, each worked in a cycle: research the code,
implement, then run the tests and lint; the next piece starts when the tests pass. A
sub-agent gets the full context of its piece (goal, files, constraints, the `.venv` and
Docker notes above); independent pieces run in parallel.

## Cross-project context

Registry entry: [ecosystem.yaml](https://github.com/Daldek/Nogat/blob/main/ecosystem.yaml)
(Hydrograf). Kartograf (NMT download, land cover, HSG) and Hydrolog (hydrographs,
concentration time) are runtime dependencies used as libraries (Critical rules); Obserwator
is only named in the form as a place to look a design depth up, and its series export is
an own rainfall series the browser imports (ADR-099); Hydraulik is a planned compute node.

## Deviations

- DEV-2.1: still Polish until they are translated: the Python docstrings, comments and log
  messages, the API's user-facing texts, the bodies of ADR-001 to ADR-057, DATA_MODEL and
  COMPUTATION_PIPELINE (parts), INFO_TEXTS_SOURCES, BENCHMARK_QUERIES, the integrations
  HYDROLOG and OBSERWATOR (but their pin sections) and the CHANGELOG of 0.4.0 and older.
- DEV-5.2: `tests/performance` (timing tests that need the database) and `tests/e2e` (a
  running instance, one Chromium per package) stand beside the standard tree.
- DEV-6.2: the environment is `backend/.venv`, not `.venv` in the repository root: the
  Python project is `backend/`.
- DEV-6.3: GDAL's Python binding must equal the system library of the image, so the
  Dockerfile installs it after `uv sync --locked`; it is not in `uv.lock`.
- DEV-7.2: `E501` is off in `migrations/versions/*` (28 single-line DDL strings of
  `001_initial_schema.py`).
- DEV-7.3: `migrations/` is excluded from mypy. Packages without type information
  (`fiona`, `geopandas`, `jsonschema`, `pandas`, `psutil`, `psycopg2`, `pyflwdir`, `rasterio`,
  `scipy`, `shapely`, `yaml`) are per-module `ignore_missing_imports` overrides; Hydrolog
  and Kartograf ship `py.typed` at the pinned heads, so their calls are checked.
  `tests.*` allows untyped definitions and calls and does not check the bodies of untyped
  functions (about 2,100 of them); `scripts.*` allows untyped definitions and calls (46
  findings) and its annotated code is checked. To lift an override, annotate the module
  and delete its line in `pyproject.toml`.
- DEV-7.5: the floor of 80% measures `api`, `core`, `models` and `utils` (the offline suite
  covers 85%; the SQL over PostGIS that is left runs in the `db` job). `scripts/` (the
  preprocessing pipeline, run by hand on real data) and `migrations/` are not measured.
- DEV-7.7: CI runs on Linux only: Hydrograf is deployed with Docker on Linux, and an `app`
  MAY skip the platform matrix.
- DEV-10.1: markers besides `live`, `db` and `slow`: `benchmark` (`tests/performance`) and
  `e2e` (`tests/e2e`); the gate leaves them out, the `db` and `e2e` jobs of CI run theirs.
- DEV-12.3: about half of the 780 log calls use f-strings; new log calls use `%`-style arguments.
- DEV-14.2: nginx's files and the shell scripts use 4-space indentation, and so does the operator's
  page, whose sections are IIFE scripts on `window.Hydrograf.admin`, not ES modules, but `shell.js`.
- DEV-15.2: its Polish text is inline in the JavaScript and HTML, not in resources.
- DEV-16.2: `docs/CLA.md` is missing until its text is supplied.
- DEV-18, DEV-19: profile `tool` only; settings from the environment (`.env.example`) and
  from the `nogat.toml` NOGAT_CONFIG names (`[nogat] gui`; `state_dir` of `[hydrograf]` or `[nogat]`); data through
  Kartograf, and the store of a project without root as Kartograf resolves it (ADR-095).
- AGI-6.3: the gateway errors of nginx are not problem documents.
