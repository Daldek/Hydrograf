# Hydrograf: watershed delineation and design hydrographs for Poland

Hydrograf is a web application for watershed delineation, catchment parameters and design hydrographs in Poland. Click a point on the map to get the watershed boundary and its parameters (area, slopes, land cover, SCS-CN curve number, soil groups), then generate a design hydrograph from IMGW maximum precipitation (PMAXTP). Map interface, REST API and admin panel; FastAPI over PostGIS.

## Install and start

1. Install Git and Docker with the Compose plugin. Docker runs the pinned Python 3.12
   environment and system libraries; Python and uv are only needed for development.
2. Clone the 0.8.4 release tag. For local development, give `POSTGRES_PASSWORD` a
   nonempty secret and set `ADMIN_API_KEY` in `.env` to a separate secret for the panel
   (see [production key setup](docs/USAGE.md#the-admin-key)):

   ```bash
   git clone --branch v0.8.4 --depth 1 https://github.com/Daldek/Hydrograf.git
   cd Hydrograf
   cp .env.example .env
   # Edit .env: set POSTGRES_PASSWORD and ADMIN_API_KEY.
   ```

3. Build and start PostGIS, the API and the web server; check the health endpoint and
   the server document (which reports the version):

   ```bash
   docker compose up -d --build
   curl -fsS http://localhost:8080/health
   curl -fsS http://localhost:8080/api/v1/server
   ```

Open the map at http://localhost:8080, the admin panel at
http://localhost:8080/admin/ and the user guide at http://localhost:8080/guide/.
The admin panel needs a key to work; see [operating instructions](docs/USAGE.md#the-admin-key).

## First use

The map needs preprocessed data for your area. With an admin key configured, open
„Przetwarzanie NMT” in the admin panel, enter a bounding box or boundary file and press
„Uruchom”; for the command-line alternative see [preprocessing](docs/USAGE.md#run).
Once processing finishes:

1. Turn on „Linie spływu” in the „Warstwy” panel.
2. Select „Wybierz zlewnię” above the map and click beside a blue line.
3. Read the watershed and, for areas up to 250 km², generate a PMAXTP design hydrograph.

## More

- [Operating instructions, features, API and data credits](docs/USAGE.md)
- [In-app guide](frontend/guide/index.html) (served at `/guide/`)
- [Changelog](docs/CHANGELOG.md) · [MIT licence](LICENSE)

