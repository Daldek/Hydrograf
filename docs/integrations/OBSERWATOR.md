# Obserwator: the removed integration

**Version:** 2.0
**Date:** 2026-12-12 (Hydrograf 0.9.0: the integration is removed, ADR-096; this document is
its record and replaces the description of the integration, version 1.16 of 2026-12-11, which
Git keeps).
**Status:** Removed

---

## 1. What changed

Until 0.9.0 Hydrograf depended on [Obserwator](https://github.com/Daldek/Obserwator)
(IMGWTools until its v3.0.0; the distribution `obserwator`, last pinned at the tag `v3.9.8`,
range `>=3.1.0,<4`): step 6 of the bootstrap fetched IMGW-PIB's PMAXTP maximum precipitation
of a grid of points through `fetch_pmaxtp` into the table `precipitation_data`, and the
hydrograph took the watershed's design depth from it for a duration and a probability (ADR-008,
ADR-069, ADR-088).

Hydrograf is a commercial product now, and IMGW-PIB's PMAXTP data leave it (ADR-096, which
supersedes the PMAXTP parts of ADR-069 and ADR-088):

- the design rainfall depth P [mm] for a duration is the user's: the form, the request
  (`precipitation_mm`, `duration_min`) and the hand-off carry it, with a beta or block
  hietogram and an optional own areal reduction factor;
- `obserwator` is no longer a dependency of `backend/pyproject.toml`;
  `scripts/preprocess_precipitation.py`, step 6 of the bootstrap and `--skip-precipitation`
  are gone; migration `008_drop_precipitation_data.py` drops `precipitation_data`;
- the command `precipitation depth`, the field `pmaxtp_grid` of the delineations, Euler II and
  the PMAXTP lines PS, PP, M and RK are gone.

## 2. What remains

Hydrograf never calls Obserwator and stores nothing it gives. Two things still name it:

- **The pointer in the form.** Under „Opad projektowy P [mm]” the hint says that Obserwator's
  view „PMAXTP” shows IMGW-PIB's PMAXTP depths of a point, used on IMGW-PIB's terms.
  „Obserwator” is a link when the deployment's GUI table (`GET /api/v1/gui`) has the entry
  `obserwator`: its address with `?view=pmaxtp&lat=<lat>&lon=<lon>` of the clicked point,
  opened in a new tab; without the entry it is plain text.
- **The import of Obserwator's series export.** The browser reads the CSV of a daily series
  that Obserwator exports (`obserwator-series-csv`: the column „P [mm]” with „P_flag” and the
  columns `attribution` and `terms_notice`) as an own rainfall series (`js/custom-rain.js`).
  The request sends it with `custom_precipitation.derived_from` `imgw` or `chmu` and the
  file's lines; the API checks them against the lines of `core/attribution.py` (S, P and
  the terms of danepubliczne.imgw.pl for IMGW-PIB; C and CP for ČHMÚ) and refuses any other
  line, a PMAXTP line among them (400 `unknown_attribution_line`).
