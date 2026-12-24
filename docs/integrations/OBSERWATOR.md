# Obserwator: the removed integration

**Version:** 2.0
**Date:** 2026-12-24 (Hydrograf 0.11.0: the integration is removed, ADR-099; this document is
its record and replaces the description of the integration, version 1.18 of 2026-12-24, which
Git keeps).
**Status:** Removed

---

## 1. What changed

Until 0.11.0 Hydrograf depended on [Obserwator](https://github.com/Daldek/Obserwator)
(IMGWTools until its v3.0.0; the distribution `obserwator`, last pinned at the tag `v3.12.0`,
range `>=3.12.0,<4`): step 6 of the bootstrap fetched IMGW-PIB's PMAXTP maximum precipitation
of a grid of points through `fetch_pmaxtp` into the table `precipitation_data`, and the
hydrograph took the watershed's design depth from it for a duration and a probability (ADR-008,
ADR-069, ADR-088).

IMGW-PIB's PMAXTP data left Hydrograf with [ADR-099](../decisions/0099-the-users-design-depth-replaces-pmaxtp.md):

- the design rainfall depth P [mm] for a duration is the user's: the form, the request
  (`precipitation_mm`, `duration_min`) and the hand-off carry it, with a beta or block
  hietogram and an optional own areal reduction factor;
- `obserwator` is no longer a dependency of `backend/pyproject.toml`;
  `scripts/preprocess_precipitation.py`, step 6 of the bootstrap and `--skip-precipitation`
  are gone; migration `009_no_pmaxtp_depths.py` deletes the rows of
  `precipitation_data`;
- the command `precipitation depth`, the field `pmaxtp_grid` of the delineations, Euler II and
  the PMAXTP lines PS, PP, M and RK are gone.

## 2. What remains

Hydrograf never calls Obserwator and stores nothing it gives. Two things still name it:

- **The pointer in the form.** Under „Opad projektowy P [mm]” the hint names IMGW-PIB's
  PMAXTP atlas as the source, on IMGW-PIB's terms, and Obserwator as a preview for
  non-commercial use.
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
