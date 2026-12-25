# Hydrograf: watershed delineation and design hydrographs for Poland

## What it is

Hydrograf is a web application that delineates the watershed of a point in Poland from the
elevation model and reports its parameters: area, slopes, land cover, SCS-CN curve number and
soil groups. For catchments up to 250 km² it generates a design hydrograph from the design
rainfall depth or the rainfall series you give. It offers a map interface, a REST API and an
admin panel, and is for hydrologists, municipalities and consultancies running their own
instance.

## Installation

Prerequisites: Git and [Docker](https://docs.docker.com/get-docker/) with the Compose plugin.

```bash
git clone --branch v0.12.0 --depth 1 https://github.com/Daldek/Hydrograf.git
cd Hydrograf
cp .env.example .env      # set POSTGRES_PASSWORD, POSTGRES_API_PASSWORD and ADMIN_API_KEY_HOST_FILE
docker compose up -d --build
curl -fsS http://localhost:8080/health
```

Open the map at http://localhost:8080 and the admin panel at http://localhost:8080/admin/.

## First use

1. In the admin panel open „Przetwarzanie NMT”, enter a bounding box or a boundary file and
   press „Uruchom”.
2. When processing finishes, turn on „Linie spływu” in the „Warstwy” panel of the map.
3. Select „Wybierz zlewnię” above the map and click beside a blue line.
4. Read the watershed parameters and generate the hydrograph of a design rainfall you enter.

## More

- [Operating instructions](https://github.com/Daldek/Hydrograf/blob/main/docs/USAGE.md)
- [In-app guide](https://github.com/Daldek/Hydrograf/blob/main/frontend/guide/index.html), served at `/guide/`
- [Changelog](https://github.com/Daldek/Hydrograf/blob/main/docs/CHANGELOG.md)
- [Licence](https://github.com/Daldek/Hydrograf/blob/main/LICENSE)

MIT licence · Author: Piotr de Bever
