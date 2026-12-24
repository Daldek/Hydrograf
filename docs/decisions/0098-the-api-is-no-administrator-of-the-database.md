# ADR-098: Containers without root, and an API that is no administrator of the database

**Date:** 2026-12-24
**Status:** accepted

## Context

The API connected to PostGIS as the role that owns the database, a superuser. Whoever found
an SQL injection could therefore read files of the database container and run programs in it
(`COPY … TO PROGRAM`). The API's container held that role's password, and the database shared
the network that leads to the internet. nginx ran as root on port 80 with four capabilities, the
database started as root with five. Its image, `postgis/postgis:16-3.4`, was last built in 2024
(PostgreSQL 16.4) and gets no more security fixes.

## Options considered

The API's role:

- **A role of its own, which owns the tables of the pipeline (chosen).** The admin panel
  starts the bootstrap in the API's container, and that truncates and analyses the tables,
  which PostgreSQL 16 leaves to an owner.
- **Two roles, one that reads and one for the bootstrap:** rejected for now. The bootstrap runs
  inside the API's process tree, which would hold both passwords.
- **Row privileges only, with `TRUNCATE` granted:** rejected. `TRUNCATE … RESTART IDENTITY` and
  `ANALYZE` still ask for the owner.

The migrations:

- **A container of their own that ends before the API starts (chosen).** It is the only one with
  both passwords.
- **The API's entrypoint with a second password:** rejected; the password would stay in the
  container that is exposed.
- **A step the operator runs by hand:** rejected; a forgotten step is an API on an old schema.

## Decision

1. **The service `migrate`** runs `scripts.migrate_database` at every `docker compose up`, in
   the API's image, as the administrator (`POSTGRES_USER`), and ends; the API waits for its
   success. It updates PostGIS in the database after a new image, rebuilds the indexes when
   the image sorts text by other rules, runs `alembic upgrade head`, and sets up the API's role.
2. **The role** (`POSTGRES_API_USER`, `hydro_api`) is no superuser and creates neither databases
   nor roles. It owns every table but `feedback` (read and write), `alembic_version` (read) and
   those of PostGIS, and may not create one. A table a later migration adds is its own
   after the next run of `migrate`.
3. **Passwords:** the administrator's (`db_password`) reaches `db` and `migrate`, the role's
   (`db_api_password`) `migrate` and `api`. PostgreSQL receives the role's as a SCRAM verifier,
   so no log of a statement can hold it.
4. **Networks:** `db` is only on the network `db`, which is `internal`: it has no way out, and
   only `migrate` and `api` reach it.
5. **Users:** the database runs as `999:999` and nginx as `101:101` from the start, without a
   capability. nginx listens on 8080 in its container; the port on the host does not change.
6. **Images:** each by its digest, `uv` and the service containers of CI included, and
   tippecanoe by its commit. The database is `postgis/postgis:16-3.7`; staying on
   PostgreSQL 16 keeps its data directory.

## Consequences

- An existing deployment needs one new secret, `db_api_password.txt`, and nothing by hand in the
  database. Its volume keeps working: the files already belong to UID 999.
- There is no way back to the old image with the same volume: its library lacks functions of
  PostGIS 3.7 that the database names, and it sorts text by other rules than the rebuilt
  indexes. The way back is a copy of the database made before the upgrade.
- A program outside Compose's network cannot reach the database, not even with a published
  port. A person uses `docker compose exec db psql`.
- `docker run` of the image with a `DATABASE_URL` no longer migrates; `scripts.migrate_database`
  does.
- The tests that need PostGIS run as the API's role.
