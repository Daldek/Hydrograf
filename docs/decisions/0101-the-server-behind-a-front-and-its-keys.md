# ADR-101: The server behind a front, and every credential from a file

**Date:** 2026-12-24
**Status:** accepted

## Context

Nogat's standard 1.12 puts a front, such as Latarnik, before the computations: a server answers
it over a link with a key (AGI-6.13), counts it as one client and reads no visitor's address.
Hydrograf had no such key. It believed `X-Forwarded-For` from any private address, so a computer
on the operator's own network could name itself as it liked, and it let the pages of four local
origins read its API. The admin key and the database's password could stand in a variable, where
every process of the account, `docker inspect` and a careless log can show them (DEV-13.1).

## Options considered

Who checks the key, the proxy and the hosts:

- **Tuga, the ecosystem's library of servers (chosen).** Kartograf and Obserwator use the same
  layer, and its suite checks a server against the rules.
- **Hydrograf's own code.** Rejected: five servers would each have their own mistakes.

Where the limits of requests are counted:

- **In `api/traffic.py`, with Tuga's counter (chosen).** A page over the limit answers a page, the
  tiles and the reports have limits of their own, and an address is known as Tuga's layer names it.
- **In the layer.** Rejected while Hydrograf serves its own pages: the layer answers a problem
  document to a person's browser.

The server without a file of keys:

- **The layer stands there too (chosen).** Hydrograf is before 1.0, and the guard against pages of
  other sites is worth more than the silence of an address the operator can name in one setting.
- **As before.** Rejected: two behaviours to test, and the weaker one by default.

## Decision

1. **The clients' keys** are read once, at the start, from `keys/hydrograf-front.key` of the
   configuration directory or from the file `HYDROGRAF_FRONT_KEY_FILE` names. With them every
   request but `/health` needs `Authorization: Bearer <key>`: the pages, the tiles and the admin API
   too, which then asks for its own key. No path is exempt, so a network edge that sends requests to
   Hydrograf is one more client with a key of its own.
2. **A client** is its key, or without the keys its address. Every limit counts clients: the
   requests, the tiles, the reports and the jobs, each with a setting, since all visitors of a front
   are one client. A server with keys counts no visitors in its daily totals; its front does.
3. **The trusted proxy** is a setting, `HYDROGRAF_TRUSTED_PROXIES`, `127.0.0.1` by default. In
   Docker Compose it is the network between nginx and the API, which therefore has a fixed subnet,
   `HYDROGRAF_SUBNET`. With the keys a client's key takes its place.
4. **Hosts.** Without the keys the server answers for `localhost`, its own address in the table `gui`
   and `HYDROGRAF_ALLOWED_HOSTS`; another name is `403`, and so is a write from another site's page.
5. **CORS** names no origin by default, and an origin it names may only read.
6. **Credentials** (the clients' keys, the admin key, the database's password) come only from files:
   first the fixed one, then the one a `_FILE` variable names. A value in the variable itself stops
   the start. `DATABASE_URL` may give the address, never the password.
7. **`GET /api/v1/server`** gives its addresses relative to itself, and behind a front no `gui` and no
   `terms`, which are the front's.

## Consequences

- A deployment opened under a name that is not in its table `gui` must add it to
  `HYDROGRAF_ALLOWED_HOSTS`.
- A deployment's own `nginx.conf` must send the API the headers of `docker/nginx.conf`.
- nginx answers the page's scripts and styles, `/data/` and `/tiles/` itself, public files that no key
  guards.
- The second instance on a host needs a subnet of its own.
- ADR-084's and ADR-091's rule of the client's address and ADR-086's place of the admin key are
  replaced by points 2, 3 and 6.
