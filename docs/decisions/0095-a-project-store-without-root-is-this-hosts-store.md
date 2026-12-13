# ADR-095: A project's Kartograf store without `root` is this host's store

**Date:** 2026-12-12
**Status:** accepted (step S3 of Nogat's plan `docs/plans/2026-12-12-one-place-for-paths.md`,
approved by the author on 2026-12-12, „ok, wg rekomendacji”: question 2 as recommended; Nogat
DEV-18.7 of the standard 1.9 in preparation; Archiwista's ADR-066, decision 6). Amends [ADR-067](0067-archiwista-sets-as-the-only-kartograf-input.md)
(decisions 1 and 2).

## Context

Nogat's DEV-18.7 keeps every store, project and backup of a deployment under one
`[nogat] data_dir`, named in one `nogat.toml` per host, each store at its fixed name (Kartograf
`<data_dir>/kartograf`, Archiwista's projects `<data_dir>/projects`), and mounts the storage at
the same absolute path on every host. A project file of Archiwista named its store by an absolute
path (`stores[].root`), so moving the storage broke every project until Archiwista rewrote it,
and Hydrograf's bootstrap read that path ([ADR-067](0067-archiwista-sets-as-the-only-kartograf-input.md) decision 1).

The author answered question 2 of the plan: `stores[].root` becomes optional within
`archiwista-project/1`. A reader that finds no `root` takes this host's root of that producer as
DEV-18.1 and DEV-19.2 resolve it (the option, `<TOOL>_ROOT`, `[<tool>] root` of `nogat.toml`,
else `<data_dir>/<tool>`); Archiwista stops writing `root` for its default store and keeps it for a
store added by hand (its ADR-066, decision 6, which asks Hydrograf to read such projects before an
Archiwista release stops writing `root`). Hydrograf refused a store without `root` as
`project_file_invalid` (rule `required` at `/stores/<i>/root`).

Kartograf 0.12.0, the pinned tag, has the accessor of DEV-19.2, `kartograf.store_root()`: the
root, the layer that gave it (`env`, `file`, `default`) with its variable or table, and whether the
marker exists, without reading the store. Archiwista reads a producer's default root through the
same accessor and does not copy the producers' precedence.

## Options considered

- **A. `HYDROGRAF_KARTOGRAF_ROOT` when it is set, else `kartograf.store_root()`** (decided).
  Hydrograf's own setting of the store it reads comes first, as DEV-18.1 puts a tool's variable
  before the file; Kartograf resolves the rest exactly as for its own commands and for Archiwista.
- **B. `kartograf.store_root()` alone, then the check against `HYDROGRAF_KARTOGRAF_ROOT`.**
  Rejected: a container that mounts the store elsewhere and names it by the variable (the staging
  stack: `/kartograf`) would refuse a project without `root` (`store_missing` or `store_mismatch`)
  although Hydrograf's own setting names its store.
- **C. Hydrograf reads `[kartograf] root` and `[nogat] data_dir` of `nogat.toml` itself.**
  Rejected: a second copy of Kartograf's precedence (`KARTOGRAF_ROOT`, `KARTOGRAF_DATA_DIR`,
  `NOGAT_DATA_DIR`, the user's file when `NOGAT_CONFIG` is unset, the platform's default) that can
  drift from Kartograf's and Archiwista's.

## Decision

Option A.

1. **The reader.** `stores[i].root` may be absent (or null): the entry means this host's store of
   its producer. A root that is present keeps its rule (a non-empty text without control
   characters, absolute or relative to the project's directory; `project_file_invalid`, rule
   `root`, otherwise). `Project.stores` maps a producer to its root or to None. A project without
   an entry for Kartograf stays refused (`project_store_unset`): Archiwista writes an entry for
   every store of a project, and only its `root` is optional.
2. **This host's store.** `utils.kartograf_store.host_store_root()`: the store of
   `HYDROGRAF_KARTOGRAF_ROOT` when it is set, else `kartograf.store_root()`: `KARTOGRAF_ROOT`,
   `root` of `[kartograf]` in `nogat.toml` (the file of `NOGAT_CONFIG`, else
   `~/.config/nogat/nogat.toml`), else `<data_dir>/kartograf` with `data_dir` of
   `KARTOGRAF_DATA_DIR`, `NOGAT_DATA_DIR`, `[kartograf]` or `[nogat]`, else
   `~/.local/share/nogat`. A deployment of DEV-18.7 sets only `[nogat] data_dir`.
3. **The checks of [ADR-067](0067-archiwista-sets-as-the-only-kartograf-input.md) do not change.** `kartograf_root` takes the root of the file (as
   written) or this host's store, and the root must be a store with its marker (`store_state` is
   `marked`), the same directory as `HYDROGRAF_KARTOGRAF_ROOT` when that is set (always so for a
   root the variable gave), and every pin is read whole before step 1.
4. **Refusals: no new code.** This host's store that is not a marked store is `store_unavailable`,
   reason `store_missing`, exit 8, as a root of the file: the message `host_store_unusable` names
   the root and `details.setting`, the setting that gave it (`HYDROGRAF_KARTOGRAF_ROOT`,
   `KARTOGRAF_ROOT`, `[kartograf] root` or `<data_dir>/kartograf`), with `details.state`; its hint
   names `data_dir` of `[nogat]` in `nogat.toml`. A root whose marker Kartograf cannot look for (a
   share that is down, a directory without the search permission) is the marker's directory with
   the setting `KARTOGRAF_ROOT, [kartograf] root or <data_dir>/kartograf`, and the check of the
   store reports the error.
5. **`KARTOGRAF_ROOT` counts only here.** [ADR-066](0066-kartograf-store-shared-with-archiwista.md) rejected sharing the store through Kartograf's
   variable, because a root a person sets for the Kartograf command line would silently redirect
   the pipeline. It still does not: the downloads and the private store `<cache_dir>/kartograf`
   ignore it. For a project that names no store it is this host's Kartograf store as Kartograf
   and Archiwista see it; every pin is checked by size and SHA-256, so another store stops the run
   (`pin_missing`), and the dry run prints the store.
6. **Containers.** As [ADR-067](0067-archiwista-sets-as-the-only-kartograf-input.md) decision 2 says, the store and the project are mounted read-only at
   their host paths; in a deployment of DEV-18.7 that is `data_dir`, and `NOGAT_CONFIG` names the
   host's `nogat.toml` (`docker-compose.yml` mounts it at `/config/nogat.toml`). The compose
   files do not mount `data_dir` yet ([PROGRESS](../PROGRESS.md), Next 25): a one-off container of the bootstrap
   adds `-v <data_dir>:<data_dir>:ro` ([`docs/USAGE.md`](../USAGE.md)).

## Consequences

- A project without `root` opens on every host whose `nogat.toml` names the storage, and a move
  of the storage is one line of that file; a project with a root works as before.
- Hydrograf reads such projects before Archiwista writes them (Archiwista's ADR-066, decision 6).
- A host whose `nogat.toml` names neither `data_dir` nor `[kartograf] root` reads
  `~/.local/share/nogat/kartograf`, usually missing: the refusal names that root and the setting.
- Not decided here: Hydrograf's own directories of DEV-18.7 part 1 (the database, the tiles, the
  rasters of the pipeline and its cache under `state_dir` and `cache_dir`) and a compose deployment
  that takes every directory from `nogat.toml` alone ([PROGRESS](../PROGRESS.md), Next 25).
- Tests: `tests/unit/test_bootstrap_set.py` (`TestHostStore`: the root of `[kartograf] root` and
  of `[nogat] data_dir` for a store without `root`, absent or null; `HYDROGRAF_KARTOGRAF_ROOT`
  before `nogat.toml`; a root of the file, absolute and relative, read as written; a missing store
  of this host refused with exit 8).
