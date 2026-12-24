# Hydrograf: watershed delineation and design hydrographs for Poland

## What it is

Hydrograf is a server that delineates the watershed of a point in Poland from the
elevation model and reports its parameters: area, slopes, land cover, SCS-CN curve number and
soil groups. For catchments up to 250 km² it generates a design hydrograph from the design
rainfall depth or the rainfall series you give. It offers a REST API, map
layers for QGIS and a page for its operator, and is for hydrologists, municipalities and
consultancies running their own instance. The map for people is served by a front that reads
the API, such as Latarnik.

## Installation

Prerequisites: Git and [Docker](https://docs.docker.com/get-docker/) with the Compose plugin.

```bash
git clone --branch v0.10.0 --depth 1 https://github.com/Daldek/Hydrograf.git
cd Hydrograf
cp .env.example .env      # set POSTGRES_PASSWORD, POSTGRES_API_PASSWORD and ADMIN_API_KEY_HOST_FILE
docker compose up -d --build
curl -fsS http://localhost:8080/health
```

Open the operator's page at http://localhost:8080/admin/ and the API's description at
http://localhost:8080/api/v1/docs/.

## First use

1. On the operator's page open „Przetwarzanie NMT”, enter a bounding box or a boundary file and
   press „Uruchom”.
2. When processing finishes, ask for the watershed of a point beside a stream:
   `curl 'http://localhost:8080/api/v1/watershed/delineate?latitude=51.02&longitude=15.88&threshold_m2=100000'`.
3. In QGIS add the streams from `http://localhost:8080/ogcapi/`
   ([how](https://github.com/Daldek/Hydrograf/blob/main/docs/USAGE.md#in-qgis)).

## More

- [Operating instructions](https://github.com/Daldek/Hydrograf/blob/main/docs/USAGE.md)
- [Changelog](https://github.com/Daldek/Hydrograf/blob/main/docs/CHANGELOG.md)
- [Licence](https://github.com/Daldek/Hydrograf/blob/main/LICENSE)

MIT licence · Author: Piotr de Bever
