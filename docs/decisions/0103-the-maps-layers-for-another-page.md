# ADR-103: The map's layers for a page of another server

**Date:** 2026-12-24
**Status:** accepted

## Context

The map moves to a front (Nogat ECO-120), which reaches a tool by its public API alone (AGI-5). Part
of the map came from files nginx serves to Hydrograf's own page under `/data/`: the terrain, the
depressions, the water bodies and streams of BDOT10k, the soil groups and the description of the
instance. The storm sewers had tiles at `/api/tiles/sewer/`, open to everyone, although their terms
are those of the network's owner.

## Options considered

- **Commands of the catalog, and tiles as collections of `/ogcapi/` (chosen).** One mechanism: an
  agent and a front read the same routes, with the same key, limits and lines of the providers.
- **Open `/data/` to a front.** Rejected: files without a contract, a second way to the same data.
- **Tiles under `/api/v1/`.** Rejected: AGI-6.1 puts map tiles under `/ogcapi/`.
- **The depressions as a set of tiles.** Rejected for now: they are one image today, and one image is
  less to make and to keep.

## Decision

1. `instance describe` and `layers attribution` give `instance.json` and the lines of `/terms`.
2. `layers describe` lists the layers the instance has and where each is read; `layers image` gives the
   terrain or the depressions as one image, `layers export` the lakes, the BDOT10k streams or the soil
   groups as GeoJSON. Both carry their providers' lines.
3. The terrain is the collection `hydrograf-terrain` of [ADR-100](0100-the-maps-layers-as-ogc-api-tiles.md), PNG
   tiles under `map/tiles`, once its tiles are made.
4. The storm sewers are shown only where the operator says so, `HYDROGRAF_SEWER_PUBLIC=true`: then
   they are the collection `hydrograf-sewer`, whose tiles no shared cache may keep. Without it no
   public answer holds them, `/api/tiles/sewer/` included. The delineation uses them as before.

## Consequences

- A deployment that shows its sewers today sets `HYDROGRAF_SEWER_PUBLIC`, or the layer disappears.
- The files under `/data/` stay as long as Hydrograf's own page does.
- An export is a whole layer, up to several megabytes; a front keeps it for an hour.
