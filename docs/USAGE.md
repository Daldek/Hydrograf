# Operating Hydrograf

This document covers features, starting the stack, preprocessing and the API as well as
configuration, the admin key, a second instance, the proxy and service logs. For a short
installation guide see [README.md](../README.md); the REST API is also described by its
command catalog (`/api/v1/commands/list`, `/api/v1/commands/schema`) and the OpenAPI
document of a running instance (`/api/v1/openapi.json`, drawn for a person by the page
`/api/v1/docs/`).

## When to use

- Delineate the watershed of a point or a stream segment in Poland from a digital elevation
  model (DEM, Polish NMT) and read its parameters: area, perimeter, slopes, hypsometric
  curve, shape indices, hydraulic length, land cover, CN and soil groups (HSG).
- Generate a design hydrograph for a catchment of up to 250 km² with the SCS-CN method and
  the antecedent moisture condition AMC I, II or III: a design rainfall depth you give for a
  duration, with a beta or block hietogram, or your own rainfall series (typed, pasted or
  imported from CSV); SCS, Snyder or Nash unit hydrograph. Advanced mode lets you
  change the catchment parameters before the calculation.
- Read streams, land cover, terrain, depressions and soils of an area as map layers, in QGIS
  or in a page of your own, and cut a terrain profile along a line.
- Run your own instance, for a municipality or a consultancy: the data stay in your
  PostGIS database.

## When not to use

| Need | Use instead |
|---|---|
| Catchments above 250 km² (the limit of SCS-CN) or other rainfall-runoff methods | [Hydrolog](https://github.com/Daldek/Hydrolog) as a library, or an external model such as HEC-HMS |
| Hydraulic modelling: flood inundation maps, channel routing, reservoir retention | [Hydraulik](https://github.com/Daldek/Hydraulik) (SFINCS flood models, in research), or HEC-RAS and EPA SWMM |
| Areas outside Poland | QGIS with GRASS or WhiteboxTools on your own DEM |
| Downloading spatial data files or browsing the downloaded stores | [Kartograf](https://github.com/Daldek/Kartograf), [Archiwista](https://github.com/Daldek/Archiwista) |
| Precipitation series and station data | [Obserwator](https://github.com/Daldek/Obserwator) |
| A map interface for people | Latarnik, the front of the Nogat ecosystem, which serves Hydrograf's page; Hydrograf is its server ([Behind a front](#behind-a-front)) |
| User accounts, saved analyses, PDF reports, real-time or forecast data | not provided |

## Run

Requirements: Docker with Compose for the full stack (the image holds the pinned Python 3.12
environment and its system libraries); for development also Python 3.12 or newer and
[uv](https://docs.astral.sh/uv/).
In `.env`, give `POSTGRES_PASSWORD` and `POSTGRES_API_PASSWORD` nonempty secrets and, for the operator's
page, name the file of its key (see [The admin key](#the-admin-key)).

```bash
git clone --branch v0.16.3 --depth 1 https://github.com/Daldek/Hydrograf.git
cd Hydrograf
cp .env.example .env      # set POSTGRES_PASSWORD, POSTGRES_API_PASSWORD (and ADMIN_API_KEY_HOST_FILE for the operator's page)
docker compose up -d --build   # PostGIS, API and nginx
```

The API is at `http://localhost:8080/api/v1` (the port is `HYDROGRAF_PORT`; see [API](#api)) with
its page at `/api/v1/docs/`, the map layers for QGIS at `/ogcapi/` ([In QGIS](#in-qgis)), the
operator's page at `/admin/` (it asks for the admin key; see [Operator's page](#operators-page))
and the health check at `/health`. There is no map for people here: that page is served by a
front. nginx listens on the loopback interface
only (`127.0.0.1:${HYDROGRAF_PORT:-8080}`). In development `docker-compose.override.yml` is
loaded automatically (hot reload, the code mounted from `./backend`).

The API needs data before it can delineate: a one-off preprocessing of the DEM and its
derivatives for your area. The easiest way is the operator's page (in „Przetwarzanie NMT” give a
bounding box or a boundary file and press „Uruchom”); the same from the command line, which
takes a few hours for a large area:

```bash
cd backend
uv sync --locked
uv run python -m scripts.bootstrap --bbox "20.8,52.1,21.2,52.4"
```

The compose files do not publish the port of `db`: run on the host, this command does not reach
the database of the stack.

The pipeline downloads the DEM from GUGiK, land cover from the topographic database BDOT10k
and soil data from SoilGrids, and writes the map's files to `instance/data` and `instance/tiles`, with `instance/data/instance.json`, the
description of the data area (`--area-name`; `GET /api/v1/instance/describe`). The
[scripts README](https://github.com/Daldek/Hydrograf/blob/main/backend/scripts/README.md)
describes every script.

Development without Docker for the API:

```bash
docker compose up -d db
cd backend
uv run alembic upgrade head
uv run uvicorn api.main:app --reload   # API on :8000, OpenAPI at /api/v1/openapi.json, its page /api/v1/docs/
```

The same holds here: the port of `db` is not published, so the migration and the API on the host
do not reach that database.

### First request

```bash
curl -s 'http://localhost:8080/api/v1/watershed/delineate?latitude=52.23&longitude=21.01&threshold_m2=10000'
```

The answer is the envelope `hydrograf-result/1`, whose `result` holds `mode` (`precomputed`
with a threshold, `precise` without), `watershed` (`boundary_geojson`, `outlet`,
`morphometry`, `land_cover_stats`, `hsg_stats` and the flow paths), `stream` (the selected
segment) and `upstream_segment_indices` (the segments above it). A hydrograph for the same
point runs as a job:

```bash
curl -s -X POST http://localhost:8080/api/v1/jobs \
  -H 'Content-Type: application/json' \
  -d '{"command": "hydrograph generate", "options": {"latitude": 52.23, "longitude": 21.01, "precipitation_mm": 45, "duration_min": 60}}'
```

The answer is the job (`nogat-job/1`); `GET /api/v1/jobs/<id>` follows it until it ends and
`GET /api/v1/jobs/<id>/result` gives the envelope, whose `result` holds `precipitation`
(total and effective depths), `hydrograph` (`times_min`, `discharge_m3_per_s`,
`peak_discharge_m3_per_s`, `time_to_peak_min`, `total_volume_m3`), `water_balance` and `metadata`
(the time of concentration and the methods used).

### In QGIS

The streams and the land cover open as vector tile layers: Layer → Add layer → Add vector
tile layer → New generic connection, with the levels 7 to 18 and the address

```text
http://localhost:8080/ogcapi/collections/hydrograf-streams-10000/tiles/WebMercatorQuad/{z}/{y}/{x}
```

The row `{y}` stands before the column `{x}`. `/ogcapi/collections` lists the ids; the
number of a streams' id is the least drained area in m². The terrain, once its tiles are made, is
an XYZ raster layer with the address
`http://localhost:8080/ogcapi/collections/hydrograf-terrain/map/tiles/WebMercatorQuad/{z}/{y}/{x}`. Each layer needs GUGiK's line, the
`attribution` of its collection, wherever you show or publish it.

### API

Every operation is a command of Hydrograf's catalog (Nogat AGI §2 and §6, [ADR-091](decisions/0091-api-v1-command-catalog-envelopes-and-jobs.md)), named
`<group> <verb>` and served at `/api/v1/<group>/<verb>`; the table under
[Capabilities](#capabilities) lists them. What a command takes and gives:

```bash
curl -s 'http://localhost:8080/api/v1/commands/list'
curl -s 'http://localhost:8080/api/v1/commands/schema?command=terrain%20profile'
curl -s 'http://localhost:8080/api/v1/server'
```

The list (`hydrograf-command-list/1`) names each command with its route; the schema
(`hydrograf-commands/1`) gives its options with their types, units, bounds and enums, its
rules, an example call with an excerpt of its answer and the error codes it can answer;
`/api/v1/server` (`nogat-server/1`) gives the version, the API's base and
the capabilities. The OpenAPI document is at `/api/v1/openapi.json`, each command one
operation with the `operationId` `hydrograf_<group>_<verb>`; `/api/v1/docs/` draws it for
a person in Nogat's API page (AGI-6.12), the only documentation page of the server, with
no Swagger UI or ReDoc. A command that reads a point
is a `GET` with query parameters; one that takes a geometry or a series is a `POST` with a
JSON body. Every answer of a command is the envelope `hydrograf-result/1`:
`{"status": "ok", "result": {"schema": "hydrograf-<kind>/1", …}, "notices": […]}`.

The two long commands, `hydrograph generate` and `network delineate`, run only as jobs:
their own routes answer 409 `conflict` with the reason `run_as_job`. `POST /api/v1/jobs`
with `{"command": …, "options": …}` answers 202 with the job and `Location: jobs/<id>`;
`GET /api/v1/jobs/<id>` gives its state (`queued`, `running`, then `succeeded`, `failed`,
`cancelled` or `interrupted`), `GET /api/v1/jobs/<id>/result` its envelope or its problem
(409 `job_running` before it ends), and `POST /api/v1/jobs/<id>/cancel` cancels it. A job
is kept one hour after it ends (then 404, reason `job_expired`); a restart of the server
ends the running ones `interrupted`. A client runs at most 2 jobs at once.

The map's tiles are at [`/ogcapi/`](#in-qgis), outside the commands. The former routes under
`/api/` (such as `/api/delineate-watershed` and `/api/tiles/`) are gone; the
[changelog](https://github.com/Daldek/Hydrograf/blob/main/docs/CHANGELOG.md) maps each to
its command.

## Configuration

Every variable is listed in [`.env.example`](../.env.example): the database
(`POSTGRES_*`, the password only from the file named by `POSTGRES_PASSWORD_FILE`, or from
`~/.config/nogat/keys/hydrograf-postgres-password.key` before it, and likewise
`POSTGRES_API_*` for the role of the API; `DATABASE_URL`, the address without the password;
`DB_STATEMENT_TIMEOUT_MS`), the API (`LOG_LEVEL`,
`CORS_ORIGINS`, `HYDROGRAF_ALLOWED_HOSTS` and `HYDROGRAF_TRUSTED_PROXIES`, see
[Behind a proxy](#behind-a-proxy); `HYDROGRAF_FRONT_KEY_FILE`, see
[Behind a front](#behind-a-front); `DEM_DIR`, `DEM_PATH`, `STREAM_DISTANCE_PATH`, `FRONTEND_DATA_DIR` for
the map's files and `instance.json`, `FRONTEND_TILES_DIR` for the streams' tiles), the admin key
(`~/.config/nogat/keys/hydrograf-admin.key`, else the file named by
`HYDROGRAF_ADMIN_API_KEY_FILE`, read on every request; without either, every admin route
refuses with `admin_key_not_configured`; for Docker Compose `ADMIN_API_KEY_HOST_FILE` and
`HYDROGRAF_SECRETS_GID`), the shared Kartograf
store (`HYDROGRAF_KARTOGRAF_ROOT`, read-only through a closed set of an Archiwista project,
`bootstrap --project --set`; see [Kartograf store paths](#kartograf-store-paths)), the address
of this server for people (the entry `hydrograf` of `HYDROGRAF_GUI`, a JSON object such as
`{"hydrograf": "https://hydrograf.example.org/"}`, or without it of the table `gui` of `[nogat]` in the
file of `NOGAT_CONFIG`; the server answers for its host),
the path a proxy serves Hydrograf under (`HYDROGRAF_PROXY_PREFIX=true` where the proxy sets or
clears `X-Forwarded-Prefix` itself, for the links of `/ogcapi/`), the deployment's `nogat.toml`
(`NOGAT_CONFIG`), the limits (`HYDROGRAF_REQUEST_LIMIT` and `HYDROGRAF_REQUEST_WINDOW`, 300
requests in 60 s per client by default, and `HYDROGRAF_JOB_LIMIT`, 2 active jobs),
`HYDROGRAF_SEWER_PUBLIC` (see
[Data and licensing](#data-and-licensing)), the logs (`HYDROGRAF_STATE_DIR`, then `NOGAT_STATE_DIR`,
then `state_dir` of `[hydrograf]` or `[nogat]` in the file of `NOGAT_CONFIG`, by default
`~/.local/state/nogat`; for Docker Compose `NOGAT_STATE_DIR` is the host's directory) and
Docker Compose
(`HYDROGRAF_PORT`, `HYDROGRAF_SUBNET`, `SERVER_NAME`, `SECRETS_DIR`, `ADMIN_API_KEY_HOST_FILE`,
`HYDROGRAF_SECRETS_GID`, and the names and host paths of an instance:
`HYDROGRAF_CONTAINER_PREFIX`, `HYDROGRAF_*_PATH`). A deployment's secrets are files outside
the checkout (the admin key, the database password of production), and `.env` is not
committed.

### Kartograf store paths

For `bootstrap --project PATH --set NAME`, a project whose Kartograf store entry has
no `root` (absent or null) means this host's store ([ADR-095](decisions/0095-a-project-store-without-root-is-this-hosts-store.md)). Hydrograf chooses
`HYDROGRAF_KARTOGRAF_ROOT` when set; otherwise Kartograf resolves `KARTOGRAF_ROOT`,
then `root` of `[kartograf]` in the `nogat.toml` named by `NOGAT_CONFIG` (or the
user's `~/.config/nogat/nogat.toml`), then `<data_dir>/kartograf` with `data_dir`
of `[nogat]` in that file. A deployment that sets only `[nogat] data_dir` uses
`<data_dir>/kartograf`. Mount that directory under the same path where the
one-off script reads it (see [One-off scripts in the image](#one-off-scripts-in-the-image)).
`HYDROGRAF_KARTOGRAF_ROOT` marks a shared, read-only store: downloads by area are
refused while it is set. Without it, ordinary downloads go to Hydrograf's private
`<cache_dir>/kartograf`, not automatically to Kartograf's host store.

The base Compose file mounts `NOGAT_CONFIG` at `/config/nogat.toml`, but does not pass
`HYDROGRAF_KARTOGRAF_ROOT` or `KARTOGRAF_ROOT` from `.env` into the API container.
For a one-off Compose bootstrap with the default store, mount the host's `data_dir`
at its host path as shown below; a deployment using a shared-store override must
pass `HYDROGRAF_KARTOGRAF_ROOT` to the container and mount that store read-only
(the staging Compose overlay shows this pattern).

## The admin key

The admin key lives in one file of the host, never as a value in `.env`, a unit file or
compose: `~/.config/nogat/keys/hydrograf-admin.key`, the key alone. The API's
container runs as UID 999, so the file gets mode 0640 and a group the container joins
(`install -m 0640 -g GROUP /dev/null ~/.config/nogat/keys/hydrograf-admin.key`, then write
the key into it), and `.env` names the file and the group's numeric id (`stat -c %g FILE`):
`ADMIN_API_KEY_HOST_FILE=~/.config/nogat/keys/hydrograf-admin.key` and
`HYDROGRAF_SECRETS_GID=GID`. Compose mounts the file read-only at
`/run/secrets/admin_api_key`, sets `HYDROGRAF_ADMIN_API_KEY_FILE` to it and adds the group to
the container's user; the production overlay refuses to start without
`ADMIN_API_KEY_HOST_FILE`. The file is read on every request, so a new key needs no restart. A
file that others may read, or a key in `HYDROGRAF_ADMIN_API_KEY`, stops the start; the former
`ADMIN_API_KEY` and `ADMIN_API_KEY_FILE` are not read.

## `nogat.toml` and the state directory

A deployment names its `nogat.toml` (Nogat DEV-18.1) in `.env`:
`NOGAT_CONFIG=~/.config/nogat/nogat.toml`, which Compose mounts read-only into the
API at `/config/nogat.toml`. Hydrograf reads `gui`, `state_dir` and `data_dir` there; the table
`[nogat.operator]` and the keys of the base maps are the front's.
On the Docker host, name the state directory of the logs and of the jobs file
in `.env` too, `NOGAT_STATE_DIR=~/.local/state/nogat`, and create the API's
directory in it once, writable by the container's user (UID 999) as `data/` is:
`install -d -m 0777 ~/.local/state/nogat/hydrograf` (without `NOGAT_STATE_DIR` Compose
mounts `./state/hydrograf` of the checkout, which needs the same; see
[Service logs](#service-logs) and [Jobs](#jobs)).

## Behind a proxy

Without a file of its clients' keys the server knows a client by its address, which its limits
need (Nogat AGI-6.9, [ADR-101](decisions/0101-the-server-behind-a-front-and-its-keys.md)).

- **The trusted proxy.** The API believes `X-Forwarded-For`, `X-Forwarded-Proto` and, with
  `HYDROGRAF_PROXY_PREFIX=true`, `X-Forwarded-Prefix` only from the addresses of
  `HYDROGRAF_TRUSTED_PROXIES`. Docker Compose sets it to the network between nginx and the API,
  `HYDROGRAF_SUBNET`. The client is the right-most address of `X-Forwarded-For` outside it. nginx
  appends its peer; a proxy on the host, such as a Cloudflare Tunnel, which nginx sees as the
  gateway of that network, puts the client before it. `X-Real-IP`, `CF-Connecting-IP` and
  `X-Forwarded-Host` are not read. An API run without Compose trusts `127.0.0.1`; start uvicorn
  with `--no-proxy-headers`, or the address is read twice.
- **The names.** The server answers for `localhost`, the loopback addresses, its own address in
  the table `gui` and the names of `HYDROGRAF_ALLOWED_HOSTS`; under another one it answers 403,
  `invalid_host`. A write that a page of another site sends is refused, and no other origin
  reads the API unless `CORS_ORIGINS` names it.

A deployment with its own nginx file needs the three `proxy_set_header` lines at the top of the
server of `docker/nginx.conf`, none inside a location, which would switch them off, and the four
locations of that file: `/`, which passes everything to the API, `/api/admin/` (with
`client_max_body_size 50m` for the uploads), `= /api/admin` and `= /api/admin/bootstrap/stream`
(unbuffered, 3600 s). Without the header every client shares one limit.

The admin paths are `/admin`, `/admin/*`, `/api/admin` and `/api/admin/*`: a Cloudflare
Access application (or another gate) in front of the operator's page names these four.

## Behind a front

A front such as Latarnik serves the pages to people and asks Hydrograf for the computations.
Its server then answers only clients it knows, each with a key of its own (Nogat AGI-6.13).
Write one line per key, the client's name, a space and 64 hexadecimal digits:

```bash
umask 077
echo "latarnik $(openssl rand -hex 32)" >> ~/.config/nogat/keys/hydrograf-front.key
```

The client keeps the same key in a file of its own. For Docker Compose give the file the mode and
group of [the admin key](#the-admin-key), name it in `.env` as `HYDROGRAF_FRONT_KEY_HOST_FILE` and
add the overlay last:

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml -f docker-compose.front.yml up -d
```

- **Every request but `/health`** needs `Authorization: Bearer <key>`: without it 401
  `unauthorized`, `front_key_missing` or `front_key_invalid`. That holds for the tiles
  and the operator's page too, which asks for the admin key after it. A network edge that sends
  requests to that page is one more client with a line of its own.
- **The limits count each key**, and all visitors of a front are one client: raise
  `HYDROGRAF_REQUEST_LIMIT` and `HYDROGRAF_JOB_LIMIT` for all of them. At
  most 4 jobs run at once in any case.
- **No address** of a visitor is read.
- **To change a key**, add a second line with the same name, restart the API, change the key at the
  client, then remove the first line and restart again: the file is read at the start.
- A deployment without the file is open to whoever reaches it, as before.

## Jobs

The two long commands, `hydrograph generate` and `network delineate`, run as jobs
(`POST /api/v1/jobs`, see [API](#api)), which no proxy timeout cuts. The API
keeps every job in its memory, its options and result included, one hour after it ends;
at most 4 run at once, the others wait `queued`, and a client runs at most 2. The ids and
times of the active jobs, never their options, results or clients, are written at each
change to `<state_dir>/hydrograf/jobs.json` (on the Docker host
`<NOGAT_STATE_DIR>/hydrograf/jobs.json`), so that the next start of the API ends them
`interrupted`: their result answers 409 `job_interrupted` and the client starts them
again. A restart or a deploy therefore interrupts the running hydrographs and networks;
an unreadable `jobs.json` is logged and ignored. The jobs live in one process, like the
request limit: run the API with one uvicorn process.

## A second instance

A second instance runs beside the first on the same Docker host from its own checkout, with
its own compose project and env file:

```bash
docker compose -p NAME --env-file NAME.env up -d   # with -f ... as in "Deploy" for production
```

`NAME.env` holds the instance's settings (`SECRETS_DIR` with its own two password files in
production, `POSTGRES_PASSWORD` and `POSTGRES_API_PASSWORD` in development, and so on) and
its names: `HYDROGRAF_CONTAINER_PREFIX` (containers `<prefix>_db`, `<prefix>_api`,
`<prefix>_nginx`; default `hydro`), a free `HYDROGRAF_PORT`, a `HYDROGRAF_SUBNET` of its own (a
private /24 no other network of the host uses), and the host directories
`HYDROGRAF_CACHE_PATH`, `HYDROGRAF_DATA_PATH`, `HYDROGRAF_FRONTEND_DATA_PATH` and
`HYDROGRAF_FRONTEND_TILES_PATH` (defaults `./cache`, `./data`, `./instance/data`,
`./instance/tiles`), and its own `NOGAT_STATE_DIR` with a `hydrograf` directory writable by
UID 999, so that its logs stay apart from the first instance's. The database volume and the
networks take the project's name (`NAME_postgres_data`, `NAME_default`, `NAME_db`).

## One-off scripts in the image

The entrypoint of the image (`backend/entrypoint.sh`) waits for the database before its
command only when the container is given one: `POSTGRES_HOST`, which Docker Compose gives the
API and its one-off containers, or `DATABASE_URL`. `docker run --rm <image> python -m
scripts.<name>` without either, for a script that needs no database
(`scripts.write_instance_info`, `--help`), starts at once.

The migrations need the administrator of the database, which the API is not
([ADR-098](decisions/0098-the-api-is-no-administrator-of-the-database.md)). The service `migrate` runs them (`python -m scripts.migrate_database`)
before every start of the API and before `docker compose run --rm api …`; `--no-deps` leaves
it out. Without Compose, run the same script with the administrator's address in `DATABASE_URL`,
his password in the file `POSTGRES_PASSWORD_FILE` names, and the API's role in `POSTGRES_API_USER` and `POSTGRES_API_PASSWORD_FILE`, then the API as that role.

A bootstrap from a set reads the project and its Kartograf store at their host paths ([ADR-067](decisions/0067-archiwista-sets-as-the-only-kartograf-input.md)).
A project of Nogat DEV-18.7 lies in `<data_dir>/projects`, and its store names no `root`, so the
store is `<data_dir>/kartograf` of the `nogat.toml` that Compose mounts at `/config/nogat.toml`
([ADR-095](decisions/0095-a-project-store-without-root-is-this-hosts-store.md)). The compose files do not mount `data_dir` yet; the one-off container mounts it
read-only at its host path, `DATA_DIR` below (a CIFS share may need a `--user` whose group it
lets read):

```bash
docker compose run --rm --no-deps -v DATA_DIR:DATA_DIR:ro api \
    python -m scripts.bootstrap --project DATA_DIR/projects/NAME --set SET \
    --no-infra --no-serve --check
```

Without `--check` the same command runs the bootstrap; `--no-infra` and `--no-serve`
leave the database and the stack to the host.

## Service logs

The API writes the logs of Nogat DEV-12.4 to DEV-12.9 (`backend/core/nogat_logging.py`, a
copy of Nogat's reference module) into `<state_dir>/hydrograf/logs/`, one file per kind and
UTC day, `access-`, `app-` and `lifecycle-YYYY-MM-DD.jsonl`, and deletes a file once its date
is 14 days old, at start and at each 00:00 UTC. A record is one JSON object of the format
`nogat-log/1` (`schemas/nogat/record-1.schema.json`): an access record per request (the
method, the path with its query, a parameter that may carry personal data or a credential
keeping only its name, the status, the bytes, `duration_ms` and the class of the User-Agent:
`browser`, `bot`, `script` or `none`), the warnings and errors of the application, and the
start with a summary of the settings, the stop and the deletions. The map tiles
(of `/ogcapi/`) are logged only when they fail. Each record has a random `request_id` that
is never sent to the client. No log holds the client's address, a cookie, a header other
than that class of the User-Agent, or a request body (DEV-12.5, [ADR-084](decisions/0084-public-service-terms-limit-and-statistics.md)).

On the Docker host the files are in `<NOGAT_STATE_DIR>/hydrograf/logs/` (`.env`); without
Docker, in `~/.local/state/nogat/hydrograf/logs/` by default. The last 14 days in time
order, without the successful requests:

```bash
jq -cs 'sort_by(.time)[] | select(.kind != "access" or .status >= 500)' ~/.local/state/nogat/hydrograf/logs/*.jsonl
```

Other questions, for example the answers by status and kind of client:
`jq -r 'select(.kind == "access") | "\(.status) \(.agent)"' ~/.local/state/nogat/hydrograf/logs/access-*.jsonl | sort | uniq -c`.
Without jq on the host: `apt install jq` (root, once) or jq's static release
binary in `~/.local/bin` (no root). The use of a deployment is counted by its front, never
from the logs.

The containers print only what outlives the 14 days without naming a request (DEV-12.7):
`docker logs hydro_api` shows the JSON records of the starts, stops and deletions and the
errors reduced to their type. nginx keeps no log (`access_log off`, `error_log /dev/null`):
it would name the client in an error of a request at every level, and the static files it
serves need none. uvicorn runs with `--no-access-log --log-level warning`. Every container
logs with Docker's `local` driver, at most 3 files of 1 MiB.

A change of the logging options needs the containers to be recreated
(`docker compose up -d --force-recreate api nginx db`); a restart does not update the log
driver. The logs hold paths and query parameters: do not share them.

## Deploy

Production runs `docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d`: the
database passwords only from two secrets, files of `SECRETS_DIR` that hold a password alone,
mode 0640 with the group `HYDROGRAF_SECRETS_GID`, as the admin key file: `db_password.txt`
of the administrator, for the database and its migrations, and `db_api_password.txt` of the
role the API connects as. No container's environment holds one, `.env` needs none, and the
API's container never gets the administrator's. The admin key file is required, no reload,
one API process; outside access goes through a proxy on the host such as a Cloudflare
Tunnel. See [Configuration](#configuration), [The admin key](#the-admin-key),
[`nogat.toml` and the state directory](#nogattoml-and-the-state-directory),
[A second instance](#a-second-instance) and
[Service logs](#service-logs). Secrets come from files outside the checkout; `.env` is not
committed.

nginx listens on port 8080 inside its container, without root, so a deployment's own copy of
`docker/nginx.conf` says `listen 8080;`. The database is on a network without a way out and
cannot be published on the host; for a query by hand use `docker compose exec db psql`.

### Upgrading to 0.16.3

From 0.16.0, 0.16.1 or 0.16.2: check out the release, build the API's image and start the stack; nothing is prepared or loaded again. An older
instance does the steps of [Upgrading to 0.16.0](#upgrading-to-0160) with this release.

### Upgrading to 0.16.2

From 0.16.0 or 0.16.1: check out the release, build the API's image and start the stack; nothing is prepared or loaded again. An older instance
does the steps of [Upgrading to 0.16.0](#upgrading-to-0160) with this release.

### Upgrading to 0.16.1

From 0.16.0: check out the release, build the API's image and start the stack; nothing is prepared or loaded again. An older instance does the
steps of [Upgrading to 0.16.0](#upgrading-to-0160) with this release.

### Upgrading to 0.16.0

From 0.15.0: check out the release, build the API's image and start the stack; no migration runs and nothing is loaded again.
The API, the exports and the hand-off write the names of Nogat's data model: change the scripts that read them by the table in the
[CHANGELOG](CHANGELOG.md), and update the front in the same maintenance window. A deployment with `sewer.enabled` runs the preprocessing once
again: its network was made without the sewers. An older instance does the steps of [Upgrading to 0.15.0](#upgrading-to-0150) with this release.

### Upgrading to 0.15.0

From 0.13.0 or 0.13.1: check out the release, build the API's image and start the stack. The service `migrate`
runs migration 011, which adds the table of the origins of the loaded data; nothing is loaded again. Data
loaded before keep an unknown origin, and [`scripts.write_instance_info`](../backend/scripts/README.md#write_instance_infopy-the-description-of-the-instance)
writes the system of their heights into `instance.json`. Before the upgrade give the options of your own calls of the scripts their
present names: the former ones are refused now ([the scripts' README](../backend/scripts/README.md#the-command-line)).
Where sheets of the terrain model overlap, the newer flight counts from the next preprocessing on. An older instance does the
steps of [Upgrading to 0.13.0](#upgrading-to-0130) with this release.

### Upgrading to 0.13.1

From 0.13.0 nothing has to be prepared: check out the release, build the API's image and start the stack. An older instance does the steps
of [Upgrading to 0.13.0](#upgrading-to-0130) with this release. Run the preprocessing again only where a watershed reaches the edge of the terrain
data or the storm sewers divide between outlets ([CHANGELOG](CHANGELOG.md)).

### Upgrading to 0.13.0

Hydrograf serves no page for people any more ([ADR-104](decisions/0104-the-front-end-moves-to-the-front.md)): install the front, Latarnik, first.
Its code is not published: a deployment without it stays at 0.12.x, whose page goes on working.

An instance older than 0.12.0 takes both upgrades at once, in this order: steps 1 to 6 of
[Upgrading to 0.12.0](#upgrading-to-0120); step 2 here, while the database still runs; step 7 there, which
takes the stack down; steps 3 to 6 here.

1. Stop the former release's API and nginx (`docker compose stop api nginx`) and copy the database
   (`pg_dump`, see [Backups](#backups)).
2. Take over the reports and the totals, before the front's page takes new ones, and empty the table
   `feedback` ([Reports of the former front end](#reports-of-the-former-front-end)): the start in step 5 stops while a
   report is in it.
3. Check out the new release and move the map's files, which left `frontend/` with the page:
   `mv frontend/data/* instance/data/; mv frontend/tiles/* instance/tiles/`, then delete what is left of
   `frontend/`. A deployment that names both directories by `HYDROGRAF_FRONTEND_DATA_PATH` and
   `HYDROGRAF_FRONTEND_TILES_PATH` moves nothing. Your own one-off commands name `/instance/data` and
   `/instance/tiles` in the container.
4. Replace a deployment's own copy of `docker/nginx.conf` by the new one: it passes everything to the API.
   A proxy in front of it stays as it is.
5. Build the API's image and start the stack. The service `migrate` runs migration 010, which drops the
   empty table; `docker compose logs migrate` shows what it did and why it stopped.
6. Check: `GET /api/v1/layers/describe` names the terrain, `GET /api/v1/instance/describe` the area, and the
   operator's page takes the admin key. People open the front's page; `[nogat.operator]` and the base
   maps stay in `nogat.toml` for it.

To go back: stop the stack, restore the copy of step 1 as for 0.12.0, move the two directories back and
start the former release.

### Reports of the former front end

„Zgłoś uwagę” and the daily totals are the front's ([ADR-104](decisions/0104-the-front-end-moves-to-the-front.md)).
Migration 010 drops the table `feedback`, and nothing else reads `hydrograf/stats.jsonl` under
`HYDROGRAF_DATA_PATH`. Before the upgrade:

1. Stop the API (`docker compose stop api`), so that no new report comes.
2. Write the reports out, with the values of `POSTGRES_USER` and `POSTGRES_DB`, into an empty `DIRECTORY`:

   ```sh
   docker compose exec -T db psql -U hydro_user -d hydro_db -At > DIRECTORY/feedback.json <<'SQL'
   SELECT json_build_object(
     'last', (SELECT CASE WHEN is_called THEN last_value ELSE 0 END FROM feedback_id_seq),
     'reports', (SELECT coalesce(json_agg(report ORDER BY report.id), '[]') FROM (
       SELECT id, message, coalesce(context, '{}') AS context, is_read,
         to_char(created_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"') AS created_at
       FROM feedback) AS report))
   SQL
   ```

   The query leaves the contacts in the database. Put `stats.jsonl` beside the file, take both into the
   front with `latarnik import --site hydrograf --input-path DIRECTORY --check`, then without `--check`,
   and look at them in its panel. **Import before people can reach the front's page:** its first new
   report takes the number 1, and the import then refuses all the older ones (`report_number_taken`)
   until that report is deleted in the panel. Skip this step when nobody needs the reports.
3. Empty the table: `docker compose exec db psql -U hydro_user -d hydro_db -c 'DELETE FROM feedback'`
   (the values of `POSTGRES_USER` and `POSTGRES_DB`).

While a report is left, `migrate` stops with `The table feedback still holds … report(s)`, deletes
nothing, and the API does not start: do the steps, then start the stack again. The reports may hold
a contact: delete the copy of step 1 of the upgrade once the new release has proved itself, and
`stats.jsonl` when the front has it.

### Upgrading to 0.12.0

The database moves to PostgreSQL 16.16 with PostGIS 3.7, and the API gets a role of its own
([ADR-098](decisions/0098-the-api-is-no-administrator-of-the-database.md)). `POSTGRES_USER` and `db_password.txt` stay as they are.

Steps 1 to 5 prepare the settings while the former release still runs; the start in step 8 deletes data.

1. Write a new password into `SECRETS_DIR/db_api_password.txt` (in development
   `POSTGRES_API_PASSWORD` of `.env`; for the staging stack the file in
   `HYDROGRAF_STAGING_SECRETS_DIR`), with the mode and group of `db_password.txt`. Letters and
   digits, at least 32 of them, from a password generator.
2. Move the admin key into a file if it stood in `ADMIN_API_KEY`, and name the file and its group in
   `.env` ([The admin key](#the-admin-key)). Without it the panel refuses every key, and
   a file that others may read stops the start: mode 0640 at most.
3. Name every address Hydrograf is opened under: its own as `hydrograf` in the table `gui`, the others
   in `HYDROGRAF_ALLOWED_HOSTS` ([Behind a proxy](#behind-a-proxy)). Under any other name every page
   answers 403 `invalid_host`. Set `HYDROGRAF_SUBNET` when `10.87.80.0/24` is taken on the host, and
   `HYDROGRAF_SEWER_PUBLIC=true` when others may see the storm sewers you loaded.
4. Bring a deployment's own copy of `docker/nginx.conf` to the new one: `listen 8080;`, the `map` of
   `$client_scheme` above the server, the three `proxy_set_header` lines at the top of the server and
   none inside a location, and the locations `/ogcapi/`, `/api/admin/`, `= /api/admin` and
   `= /api/admin/bootstrap/stream`. A proxy in front of it stays as it is.
5. Let the gate in front of the panel protect `/api/admin/*` too, and take `--skip-precipitation` and
   `skip_precipitation` out of your own scripts: the bootstrap refuses them.
6. Stop the former release's API and nginx (`docker compose stop api nginx`) and copy the database
   (`pg_dump`, see [Backups](#backups)). The copy is the only way back: an older image starts on the
   updated database, but it lacks functions of PostGIS 3.7 the database names and sorts text by other
   rules than its indexes.
7. Take the stack down with the former release's files, `docker compose down` without `-v`: the
   network has to be made again, with its fixed subnet.
8. Check out the new release, build the API's image and start the stack. The service `migrate` updates
   PostGIS, rebuilds the indexes for the new image, runs the migrations and creates the role; the API
   starts when it has succeeded. `docker compose logs migrate` shows what it did and why it stopped.
   Its migration 009 deletes the PMAXTP depths ([ADR-099](decisions/0099-the-users-design-depth-replaces-pmaxtp.md)), which only the copy of
   step 6 brings back.
9. Check: the page opens under each address of step 3, and the panel takes the admin key.

To go back: stop the stack, remove the volume of the database, start the former release's
database alone, restore the copy with `pg_restore --no-owner`, then start the rest.

### Backups

What cannot be computed again is in the database: the sewer network an operator uploaded (the tables
`sewer_nodes` and `sewer_network`). Copy it after each upload, with `.env`, `nogat.toml` and the
secret files kept apart from the checkout. `pg_dump` gives a consistent copy of the database while
Hydrograf runs.

Everything else, the terrain, its catchments, the land cover and the
tiles, a bootstrap computes again, which takes hours for a large area. A copy of the whole
database and of `HYDROGRAF_DATA_PATH`, `HYDROGRAF_FRONTEND_DATA_PATH` and
`HYDROGRAF_FRONTEND_TILES_PATH` made at the same time saves those hours. Restore a database
into an empty one of the same PostGIS image while the API is stopped (`pg_restore
--no-owner`); `migrate` prepares it before the API starts and gives the API's role its tables
again, and `/health` answers `200` once the database answers. A copy nobody has
restored is not yet a backup: try one.

### Limits

The page for people, the regulamin and „Zgłoś uwagę” are the front's
([ADR-104](decisions/0104-the-front-end-moves-to-the-front.md)), and so are the daily totals. What is here:

- **Request limit.** The API and the operator's page: 300 requests in 60 s per client
  (`HYDROGRAF_REQUEST_LIMIT`, `HYDROGRAF_REQUEST_WINDOW`). The tiles of
  `/ogcapi/` have a tile limit of their own instead: ten times the limit in the same
  window, 3,000 requests in 60 s by default, since one map move loads dozens of tiles.
  A client runs at most 2 jobs at once
  (`HYDROGRAF_JOB_LIMIT`). `/health` is not counted. Over a limit the answer is 429 with
  `Retry-After`, the problem `rate_limited`. A client
  is its address ([Behind a proxy](#behind-a-proxy)), which stays in the API's memory for its
  window and a job's run only, or the key of a front ([Behind a front](#behind-a-front)).

The limits live in the memory of one process: run the API with one uvicorn
process (the Compose files do).

### Operator's page

The one page Hydrograf serves is at `/admin/` (`/admin` answers 308 to it): „Zasoby”,
„Przetwarzanie NMT”, „Czyszczenie” and „Granice i kanalizacja”, by which an operator runs the
instance. It is for the operator's own network: open it on the host (`http://localhost:8080/admin/`)
or behind the network's HTTPS edge, never on a public address. Its API is
under `/api/admin/` ([ADR-102](decisions/0102-the-operators-routes-under-api-admin.md)). Every route needs the header `X-Admin-Key` with the key of
[the admin key's file](#the-admin-key), read on every request. No key is generated or logged: without one
every admin route answers 401 with `admin_key_not_configured`. Any other address at or
below it needs the key as well and answers 404 `not_found` only with it, so a
caller without the key cannot tell which admin routes exist (Nogat DEV-15.20). The
paths are `/admin`, `/admin/*`, `/api/admin` and `/api/admin/*`, nothing else; Cloudflare Access
protects them besides the key. Every admin answer is `Cache-Control: no-store`; the page has CSP
`'self'` (its `img-src` and `connect-src` admit the area map's base map, GUGiK's
OpenStreetMap) and its requests stay under
the request limit.

## Capabilities

| Task | Route (prefix `/api/v1`) | Data source |
|---|---|---|
| Delineate a watershed and compute its parameters | `GET /watershed/delineate` | DEM and BDOT10k (GUGiK), SoilGrids |
| Preview of the sub-catchments of a delineation, for an animation | `GET /watershed/preview` | preprocessed data |
| Network of subcatchments, reaches and junctions at a closing section and control points above it, with its hand-off to Hydrolog | `POST /jobs` with `network delineate` | preprocessed data, saved rasters, DEM (GUGiK) |
| The same network composed on the catchment graph in a fraction of a second, before its characteristics: snapped points, ids, areas, outlines, reach lengths | `POST /network/preview` | preprocessed data, saved rasters around the points |
| Design hydrograph and water balance, with AMC I to III, from a design depth or a rainfall series | `POST /jobs` with `hydrograph generate`, `GET /hydrograph/scenarios` | the depth or series you give |
| Terrain profile along a line | `POST /terrain/profile` | DEM (GUGiK) |
| Everything known at one point of the map: coordinates, terrain, stream, water body, land cover with its CN, soil group, sub-catchment | `GET /point/identify` | preprocessed data |
| Optional layers that hold data (storm sewer, with `HYDROGRAF_SEWER_PUBLIC`) | `GET /layers/availability` | database |
| The thresholds of the streams and sub-catchments | `GET /layers/thresholds` | preprocessed data |
| The map's layers for QGIS and other clients of the standard, outside the API at `/ogcapi/`: OGC API: the streams of four thresholds, the land cover, the terrain once its tiles are made, the storm sewers with `HYDROGRAF_SEWER_PUBLIC` | none below the prefix: see [ADR-100](decisions/0100-the-maps-layers-as-ogc-api-tiles.md) | preprocessed data |
| The lines of the providers of the map's layers | `GET /layers/attribution` | the dates of `instance.json` |
| The map's layers this server has, and where each is read | `GET /layers/describe` | preprocessed data |
| The terrain or the depressions as one image | `GET /layers/image` | DEM (GUGiK) |
| The water bodies and streams of BDOT10k or the soil groups as GeoJSON | `GET /layers/export` | BDOT10k (GUGiK), SoilGrids |
| What the data of this instance cover: the area, the counties, the NMT, the dates of the sources | `GET /instance/describe` | `instance.json` |
| The files the data were made from: provider, dataset, version, SHA-256, time and run | `GET /provenance/list` | the table `data_origins` |
| Closed depressions of the terrain | `GET /depressions/list` | DEM (GUGiK) |
| The command catalog, a command's options and examples, the server's description; the jobs of the long commands | `GET /commands/list`, `GET /commands/schema`, `GET /server`, `POST /jobs` | none |
| Administration: resources, DEM processing, cleanup, boundary and sewer upload | `/api/admin/*`, outside the prefix, with the `X-Admin-Key` header (see [Operator's page](#operators-page)) | none |

Hydrograf uses
[Hydrolog](https://github.com/Daldek/Hydrolog) for the
calculations and [Kartograf](https://github.com/Daldek/Kartograf) for the spatial data.

## For AI agents

Hydrograf is a service with preprocessing scripts, not a command-line tool or an MCP
server, so it has no `AGENTS.md` and no `llms.txt`. Its API is a command catalog for
agents (Nogat AGI §2, [ADR-091](decisions/0091-api-v1-command-catalog-envelopes-and-jobs.md)): `GET /api/v1/commands/list` names every command with its
route and `GET /api/v1/commands/schema` gives its options, rules, examples and error
codes (see [API](#api)); the OpenAPI document is at `/api/v1/openapi.json`, with `/api/v1/docs/`
as its page.
Developing this repository? Read
[CLAUDE.md](https://github.com/Daldek/Hydrograf/blob/main/CLAUDE.md).

## Related tools

- [Hydrolog](https://github.com/Daldek/Hydrolog): hydrological calculations (time of
  concentration, hietograms, unit hydrographs), used as a library.
- [Kartograf](https://github.com/Daldek/Kartograf): downloads the DEM, land cover and soil
  data that the preprocessing needs.
- [Obserwator](https://github.com/Daldek/Obserwator): its export of a daily rainfall series is
  read as an own series.
- [Hydraulik](https://github.com/Daldek/Hydraulik): planned as a compute node for the
  hydraulic models of a catchment.
- [Archiwista](https://github.com/Daldek/Archiwista): browser of the Kartograf data stores.
- For other countries or custom terrain analysis, prefer QGIS with GRASS or WhiteboxTools.

## Errors and exit codes

Every error of the API is `application/problem+json` (RFC 9457) with `type` (the entry of
the code in the
[shared registry](https://github.com/Daldek/Nogat/blob/main/standards/ERROR_REGISTRY.md)),
`title`, `status`, `detail`, `instance`, `code`, `hint` when a fix is known, `details` (its
`reason` names the cause) and, for invalid values, `errors[]` with a JSON Pointer for each
value. A problem of a command, or of a job's result, names the command in `command`. The
HTTP status comes from the registry: invalid requests are 400, not 422. The
texts are English, and Polish with `Accept-Language: pl` (a front sends it); codes
and `details` do not change with the language. The codes you meet most:

| Code | Status | When |
|---|---|---|
| `validation_error` | 400 | a value of the request is wrong; see `errors[]` |
| `not_found` | 404 | no catchment at the point, or an unknown route |
| `no_data` | 404 | the request is valid but there is no elevation data or no CN |
| `unsupported` | 422 | the catchment is above 250 km² or lacks the parameters of the chosen model |
| `unauthorized` | 401 | the `X-Admin-Key` is missing or wrong, or the server has no key; behind a front the client's key is missing or unknown |
| `forbidden` | 403 | the server does not answer under this name (`invalid_host`), or a page of another site sent a write (`cross_site`) |
| `conflict` | 409 | a long command called at its own route (`run_as_job`: start it as a job), or the result of a job that has not ended (`job_running`) |

Over the request limit every route answers 429 with `Retry-After` and the problem
`rate_limited` (`details`: `reason` `request_limit` or `tile_limit`,
`retry_after_s`, `limit`, `window_s`); a third job of one client answers it with `reason`
`job_limit`. Only the gateway errors of nginx (502, 504) are not
problem documents. The preprocessing scripts exit with 0 on success, 1 on failure and 2
when the command line is invalid; a refusal of the bootstrap (a set of an Archiwista
project, the shared store) exits with the code of the registry, listed in the
[scripts README](https://github.com/Daldek/Hydrograf/blob/main/backend/scripts/README.md).

## Data and licensing

| Source | Data | Licence |
|---|---|---|
| GUGiK | DEM (NMT), BDOT10k land cover and hydrography; the OSM base map of geoportal.gov.pl on the operator's page | GUGiK's conditions of reuse (https://www.gov.pl/web/gugik/ponowne-wykorzystanie-informacji-sektora-publicznego): every response, view, export, image and hand-off with NMT or BDOT10k data carries G, „Źródło: Główny Urząd Geodezji i Kartografii – GUGiK, `<products>` (wytworzono `<period>`, pozyskano `<date>`); dane przetworzone”, dated from the Kartograf metadata of the files the instance used (`sources` of `instance/data/instance.json`) |
| ISRIC SoilGrids | soil texture, input of the HSG groups | CC BY 4.0: the products with soil groups carry SG, „Źródło: ISRIC – World Soil Information, SoilGrids, licencja CC BY 4.0 (…); dane przetworzone” |
| The user | the design rainfall depth or series of a hydrograph | none held: Hydrograf has no rainfall data, and the right to use a value or a file is that of the person who gives it. A series exported by Obserwator keeps the lines of its data, IMGW-PIB's or ČHMÚ's, in every product ([ADR-083](decisions/0083-provider-attribution-in-every-product.md)); the lines are its attribution, not a licence |
| The operator | the catchments of `--units-catchments-file` (MPHP10k) and the storm-sewer network, both optional | those of each file's owner: write down where it is from and what allows its use before the service shows it. The delineation uses the sewers; others see them only with `HYDROGRAF_SEWER_PUBLIC=true` in `.env`, which you set when the owner's terms allow it ([scripts README](https://github.com/Daldek/Hydrograf/blob/main/backend/scripts/README.md#bootstrappy)) |
| OpenStreetMap | the base map of the operator's page | ODbL: „© autorzy OpenStreetMap, GUGiK” on the map |

The lines of GUGiK and ISRIC, and those of a series, come from `backend/core/attribution.py` (Nogat DEV §20,
[ADR-083](decisions/0083-provider-attribution-in-every-product.md), [ADR-085](decisions/0085-gugik-and-soilgrids-lines-own-files-and-logs.md)) in `attribution` and `terms_notice`. CORINE Land Cover (Copernicus) is not used: the land cover is
BDOT10k's ([ADR-074](decisions/0074-land-cover-from-the-bdot10k-partition-and-its-attributes.md)). The data are
downloaded by Kartograf, whose documentation has the details. Downloaded
and derived data are written to `data/` and `cache/` (outside Git) and to the database;
pass on the lines of `attribution` and `terms_notice` that Hydrograf gives with its
results when you publish them.

## Documentation

- [Changelog](https://github.com/Daldek/Hydrograf/blob/main/docs/CHANGELOG.md)
- [Usage: configuration, admin key, second instance, service logs](https://github.com/Daldek/Hydrograf/blob/main/docs/USAGE.md)
- [Scope](https://github.com/Daldek/Hydrograf/blob/main/docs/SCOPE.md) and
  [product requirements](https://github.com/Daldek/Hydrograf/blob/main/docs/PRD.md)
- [Architecture](https://github.com/Daldek/Hydrograf/blob/main/docs/ARCHITECTURE.md) and
  [data model](https://github.com/Daldek/Hydrograf/blob/main/docs/DATA_MODEL.md)
- [Decisions (ADR index)](https://github.com/Daldek/Hydrograf/blob/main/docs/DECISIONS.md)
- Integrations:
  [Kartograf](https://github.com/Daldek/Hydrograf/blob/main/docs/integrations/KARTOGRAF.md),
  [Hydrolog](https://github.com/Daldek/Hydrograf/blob/main/docs/integrations/HYDROLOG.md),
  [Obserwator](https://github.com/Daldek/Hydrograf/blob/main/docs/integrations/OBSERWATOR.md) (removed)
- [Backlog](https://github.com/Daldek/Hydrograf/blob/main/docs/BACKLOG.md)

## Development

`cd backend && uv sync --locked`, then `scripts/gate.sh` runs the checks (ruff, mypy, tests
with coverage, commit messages).
[CLAUDE.md](https://github.com/Daldek/Hydrograf/blob/main/CLAUDE.md) has the rules for
people and agents, and
[CONTRIBUTING.md](https://github.com/Daldek/Hydrograf/blob/main/CONTRIBUTING.md) the workflow
of a pull request.

## Status, licence, author

Alpha. Releases are the tags `vX.Y.Z` of `main`; v0.16.3 comes with
Hydrolog v0.20.1 and Kartograf v0.19.0.
Licence: MIT
([LICENSE](https://github.com/Daldek/Hydrograf/blob/main/LICENSE)). Author:
[Piotr de Bever](https://www.linkedin.com/in/piotr-de-bever/).
