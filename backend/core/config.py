"""
Application configuration module.

Loads settings from environment variables with sensible defaults.
Supports YAML configuration file for pipeline customization.
"""

import json
import logging
import os
import re
import tomllib
from copy import deepcopy
from functools import cache, lru_cache
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import platformdirs
import rasterio
import yaml
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from rasterio.errors import RasterioError
from sqlalchemy.engine import URL, make_url

from core import credentials
from core.active_run import active_run_raster
from core.errors import InvalidSettingError
from utils.kartograf_store import DEFAULT_HSG_DEPTH_RULE

logger = logging.getLogger(__name__)

# The kit of the front end: frontend/nogat/ beside backend/ in a checkout, and the same
# directory of frontend/, mounted at /frontend beside /app in the API container
KIT_DIR = Path(__file__).resolve().parents[2] / "frontend" / "nogat"

# A registry name of the ecosystem in lower case, a key of the table `gui` (DEV-15.4)
_GUI_NAME = re.compile(r"[a-z][a-z0-9-]*")


def _is_gui_address(address: str) -> bool:
    """Whether an address is an http or https URL or a path from / on this host."""
    if address.startswith("/"):
        return not address.startswith("//")
    parts = urlsplit(address)
    return parts.scheme in ("http", "https") and bool(parts.netloc)


def gui_table(text: str) -> dict[str, str]:
    """Return the GUIs of the deployment from the value of HYDROGRAF_GUI (ADR-082).

    The value is the table ``gui`` of ``[nogat]`` in ``nogat.toml`` (DEV-15.4,
    DEV-18.1) as a JSON object, e.g. ``{"hydrolog": "http://127.0.0.1:8070/"}``: a
    registry name in lower case to the address of that GUI, an http or https URL or
    a path from ``/`` on this host. An empty value is an empty table, so the app menu
    of the top bar is not drawn.

    Raises
    ------
    ValueError
        When the value is not such an object.
    """
    if not text.strip():
        return {}
    try:
        table = json.loads(text)
    except json.JSONDecodeError as error:
        raise ValueError(f"HYDROGRAF_GUI is not JSON: {error}") from error
    return _checked_gui(table, "HYDROGRAF_GUI")


def _checked_gui(table: object, source: str) -> dict[str, str]:
    """Return a table ``gui`` (DEV-15.4) read from ``source``, checked.

    Raises
    ------
    ValueError
        When it is not an object of registry names and http, https or ``/`` addresses.
    """
    if not isinstance(table, dict):
        raise ValueError(f"{source} must map GUI names to their addresses")
    gui: dict[str, str] = {}
    for name, address in table.items():
        if not _GUI_NAME.fullmatch(name):
            raise ValueError(f"{source}: {name!r} is not a registry name in lower case")
        if not isinstance(address, str) or not _is_gui_address(address):
            raise ValueError(
                f"{source}: the address of {name!r} must be an http or https URL "
                "or a path from /"
            )
        gui[name] = address
    return gui


@cache
def nogat_table(path: str, section: str = "nogat") -> dict[str, Any]:
    """Return a section of the ``nogat.toml`` at ``path`` (DEV-18.1).

    Hydrograf reads two tables of ``[nogat]``: ``operator``, who runs a deployment
    open to others (the regulamin, DEV-15.7, ADR-084), and ``gui`` when HYDROGRAF_GUI
    is not set; ``state_dir`` of ``[hydrograf]`` and ``[nogat]`` (``state_dir()``);
    and their ``basemaps``, ``basemap_mirrors`` and ``basemap_extra``
    (``core.basemaps``, DEV-15.15).
    An empty path, an empty file (the Docker default mounts ``/dev/null``), a missing
    section or a file that cannot be read or parsed give an empty table; the last two,
    and a section that is not a table, are logged. The file is read once per process
    and section: a change needs a restart of the API.
    """
    if not path:
        return {}
    try:
        with open(path, "rb") as file:
            document = tomllib.load(file)
    except (OSError, tomllib.TOMLDecodeError) as error:
        logger.warning("nogat.toml at NOGAT_CONFIG=%s cannot be read: %s", path, error)
        return {}
    table = document.get(section, {})
    if not isinstance(table, dict):
        logger.warning(
            "nogat.toml at NOGAT_CONFIG=%s: [%s] is not a table", path, section
        )
        return {}
    return table


def deployment_gui(settings: "Settings") -> dict[str, str]:
    """Return the GUIs of the deployment (DEV-15.4, DEV-18.1; ADR-082, ADR-084).

    HYDROGRAF_GUI when it is set, else the table ``gui`` of ``[nogat]`` in the
    ``nogat.toml`` of NOGAT_CONFIG, else an empty table. A table of the file that the
    menu cannot use is logged and ignored.
    """
    if settings.hydrograf_gui.strip():
        return gui_table(settings.hydrograf_gui)
    table = nogat_table(settings.nogat_config).get("gui")
    if table is None:
        return {}
    try:
        return _checked_gui(table, "[nogat] gui of nogat.toml")
    except ValueError as error:
        logger.warning("%s", error)
        return {}


def state_dir(settings: "Settings") -> Path:
    """Return the deployment's ``state_dir`` (DEV-18.1, DEV-18.2).

    The first of HYDROGRAF_STATE_DIR, NOGAT_STATE_DIR, ``state_dir`` of
    ``[hydrograf]`` and of ``[nogat]`` in the ``nogat.toml`` of NOGAT_CONFIG, and
    ``platformdirs.user_state_path("nogat")`` (``~/.local/state/nogat`` on Linux).
    The server's logs are ``<state_dir>/hydrograf/logs`` (DEV-12.6); in Docker
    NOGAT_STATE_DIR is ``/state``, where the host's ``<state_dir>/hydrograf`` is
    mounted. A value of the file that is not a text is logged and skipped.
    """
    for variable in (settings.hydrograf_state_dir, settings.nogat_state_dir):
        if variable.strip():
            return Path(variable).expanduser()
    for section in ("hydrograf", "nogat"):
        value = nogat_table(settings.nogat_config, section).get("state_dir")
        if isinstance(value, str) and value.strip():
            return Path(value).expanduser()
        if value is not None and not isinstance(value, str):
            logger.warning("[%s] state_dir of nogat.toml is not a path", section)
    return platformdirs.user_state_path("nogat")


def _raster_grid(path: str) -> tuple[tuple[int, int], Any] | None:
    """Return the shape and the transform of a raster, or None if it cannot be read."""
    try:
        with rasterio.open(path) as source:
            return source.shape, source.transform
    except (RasterioError, OSError):
        return None


def _password_of_file(variable: str, path: str) -> str:
    """Return the text of the file ``path`` that ``variable`` names, else empty."""
    if not path:
        return ""
    try:
        text = Path(path).read_text(encoding="utf-8")
    except UnicodeDecodeError:
        raise ValueError(f"{variable} {path} is not UTF-8 text") from None
    return text.rstrip("\n")


class Settings(BaseSettings):
    """
    Application settings loaded from environment variables.

    Attributes
    ----------
    database_url : str
        PostgreSQL connection string
    log_level : str
        Logging level (DEBUG, INFO, WARNING, ERROR)
    cors_origins : str
        Comma-separated list of the origins whose pages may read the API; empty, none
    """

    # Database - can be set via DATABASE_URL or individual components. The password
    # (Nogat DEV-13.1) is the text of the file keys/hydrograf-postgres-password.key,
    # else of the one POSTGRES_PASSWORD_FILE names (the secret of
    # docker-compose.prod.yml), read by database_password(); never logged. Its value in
    # POSTGRES_PASSWORD, here only to be seen, is refused
    postgres_db: str = "hydro_db"
    postgres_user: str = "hydro_user"
    postgres_password: str | None = None
    postgres_password_file: str | None = None
    postgres_host: str = "localhost"
    postgres_port: int = 5432

    # The role the API connects as in Docker Compose (ADR-098), which
    # scripts.migrate_database creates as the administrator; the API itself reads its
    # role and password from POSTGRES_USER and POSTGRES_PASSWORD(_FILE) above
    postgres_api_user: str = "hydro_api"
    postgres_api_password_file: str = ""

    # API
    log_level: str = "INFO"
    cors_origins: str = ""

    # The keys of the server's clients (Nogat AGI-6.13, api/front.py): the file
    # keys/hydrograf-front.key, else the one HYDROGRAF_FRONT_KEY_FILE names, read once
    # at the start; without it the server asks no client for a key. A key in
    # HYDROGRAF_FRONT_KEY is refused
    hydrograf_front_key: str | None = None
    hydrograf_front_key_file: str | None = None

    # Without the clients' keys: the proxies whose X-Forwarded-For, -Proto and -Prefix
    # are believed, addresses or networks (in Docker Compose the network of its nginx),
    # and the hosts the server answers for beside localhost, the loopback addresses and
    # its own address of the table `gui`; both separated by commas (AGI-6.9)
    hydrograf_trusted_proxies: str = "127.0.0.1"
    hydrograf_allowed_hosts: str = ""

    # Database safety
    db_statement_timeout_ms: int = 120000  # 120s

    # DEM raster directory (contains pipeline outputs)
    dem_dir: str = "/data/nmt"

    # DEM raster path (for terrain profile sampling) — overridable via DEM_PATH env
    dem_path: str = ""

    # Stream distance raster path (for flow path point sampling)
    stream_distance_path: str = ""

    # Whether the operator may show the storm sewer network he loaded to others
    # (docs/USAGE.md "Data and licensing"); without it no public answer holds it
    hydrograf_sewer_public: bool = False

    # Frontend data served by nginx under /data/ (mounted in the API container);
    # holds instance.json and the BDOT10k water bodies the API reads
    frontend_data_dir: str = "/frontend/data"

    # The pre-generated tiles nginx serves under /tiles/ (scripts/generate_tiles.py),
    # mounted in the API container too
    frontend_tiles_dir: str = "/frontend/tiles"

    # The GUIs of the deployment that the app menu of the top bar lists (ADR-082): the
    # table `gui` of `[nogat]` in nogat.toml (DEV-15.4, DEV-18.1) as a JSON object,
    # read by gui_table(); empty, the table of NOGAT_CONFIG's file (deployment_gui())
    hydrograf_gui: str = ""

    # The nogat.toml of the deployment (DEV-18.1): its `[nogat]` tables `operator`, for
    # the regulamin (DEV-15.7, ADR-084), and `gui`, and the base maps of `[hydrograf]`
    # and `[nogat]` (core.basemaps); empty, none is read
    nogat_config: str = ""

    # The limits of one client, its key or without the clients' keys its address
    # (AGI-6.9, ADR-084, ADR-101): requests of pages and API routes in a window, map
    # tiles ten times as many; reports of „Zgłoś uwagę” in 5 minutes; active jobs. A
    # front is one client: its deployment sets them for all its visitors
    hydrograf_request_limit: int = Field(300, ge=1)
    hydrograf_request_window: int = Field(60, ge=1)  # seconds
    hydrograf_feedback_limit: int = Field(5, ge=1)
    hydrograf_job_limit: int = Field(2, ge=1)

    # Whether the proxy in front sets or clears X-Forwarded-Prefix, the path it serves
    # Hydrograf under, for the absolute links of /ogcapi/ (Nogat AGI-6.9)
    hydrograf_proxy_prefix: bool = False

    # The deployment's data_dir (DEV-18.2): the daily statistics are
    # <data_dir>/hydrograf/stats.jsonl (DEV-15.11)
    hydrograf_data_dir: str = "/data"

    # The deployment's state_dir (DEV-18.1, DEV-18.2), resolved by state_dir(): the
    # server's logs are <state_dir>/hydrograf/logs (DEV-12.6)
    hydrograf_state_dir: str = ""
    nogat_state_dir: str = ""

    # The base maps the map offers (Nogat DEV-15.15, ADR-089), resolved by
    # core.basemaps: ids of the kit's catalogue joined by `,`; the first of
    # HYDROGRAF_BASEMAPS, NOGAT_BASEMAPS, `basemaps` of `[hydrograf]` or `[nogat]` in
    # nogat.toml and every entry; set but empty, none; unset, not given
    hydrograf_basemaps: str | None = None
    nogat_basemaps: str | None = None

    @field_validator("hydrograf_gui")
    @classmethod
    def _check_gui(cls, value: str) -> str:
        """Refuse a table the menu cannot use when the settings load."""
        gui_table(value)
        return value

    def resolve_dem_path(self) -> str | None:
        """Find the best available DEM raster, checking candidates in order.

        Priority: DEM_PATH env override → the active unit run's VRT mosaic
        (``core.active_run``) → the first of the input VRT mosaic, the raw DEM TIF,
        the DEM TIF and the filled DEM that lies on the grid (transform and shape) of
        the flow directions → the first of them that exists. A bootstrap leaves its
        input mosaic ``dem_mosaic.vrt``, which is no longer on that grid once the
        rasters are cut to the area. Returns None if no DEM found.
        """
        if self.dem_path and os.path.exists(self.dem_path):
            return self.dem_path
        active = self._active_run_raster("01_dem")
        if active is not None:
            return active
        candidates = [
            path
            for path in (
                os.path.join(self.dem_dir, "dem_mosaic.vrt"),
                os.path.join(self.dem_dir, "dem_mosaic_01_dem.tif"),
                os.path.join(self.dem_dir, "dem_mosaic.tif"),
                os.path.join(self.dem_dir, "dem_mosaic_02_filled.tif"),
            )
            if os.path.exists(path)
        ]
        if len(candidates) > 1:
            flowdir = self.resolve_flowdir_path()
            grid = _raster_grid(flowdir) if flowdir is not None else None
            if grid is not None:
                for path in candidates:
                    if _raster_grid(path) == grid:
                        return path
        return candidates[0] if candidates else None

    def resolve_stream_distance_path(self) -> str | None:
        """Find stream distance raster.

        Priority: STREAM_DISTANCE_PATH env override → the active unit run's VRT
        mosaic → the GeoTIFF of a run of the whole raster.
        """
        if self.stream_distance_path and os.path.exists(self.stream_distance_path):
            return self.stream_distance_path
        return self.resolve_pipeline_raster("04b_stream_distance")

    def resolve_flowdir_path(self) -> str | None:
        """Find flow direction raster (pyflwdir uint8 D8)."""
        return self.resolve_pipeline_raster("03_flowdir")

    def resolve_subcatchment_labels_path(self, threshold_m2: int) -> str | None:
        """Find the sub-catchment label raster of a threshold (int32, segment_idx)."""
        return self.resolve_pipeline_raster(f"10_subcatchments_{threshold_m2}")

    def resolve_slope_path(self) -> str | None:
        """Find slope raster."""
        return self.resolve_pipeline_raster("05_slope")

    def _active_run_raster(self, raster: str) -> str | None:
        """``dem_mosaic_<raster>.vrt`` of the active unit run of DEM_DIR, or None."""
        mosaic = active_run_raster(self.dem_dir, raster)
        return str(mosaic) if mosaic is not None else None

    def resolve_pipeline_raster(self, raster: str) -> str | None:
        """Return a raster of the pipeline in DEM_DIR, or None if it has none.

        The VRT mosaic of the active unit run (``core.active_run``) when DEM_DIR
        holds a valid pointer and the run has that raster; else the GeoTIFF
        ``dem_mosaic_<raster>.tif`` of a run of the whole raster.
        """
        active = self._active_run_raster(raster)
        if active is not None:
            return active
        candidate = os.path.join(self.dem_dir, f"dem_mosaic_{raster}.tif")
        return candidate if os.path.exists(candidate) else None

    # The admin key (Nogat DEV-13.1, ADR-086, ADR-101): the file
    # keys/hydrograf-admin.key, else the one HYDROGRAF_ADMIN_API_KEY_FILE names, read on
    # every request; with neither, every admin route refuses (401,
    # admin_key_not_configured). Never logged. A key in HYDROGRAF_ADMIN_API_KEY is
    # refused
    hydrograf_admin_api_key: str | None = None
    hydrograf_admin_api_key_file: str | None = None

    def credential_environ(self) -> dict[str, str]:
        """Return the environment ``core.credentials`` reads, `.env` included."""
        given = {
            name: getattr(self, name.lower())
            for variable in credentials.VARIABLES.values()
            for name in (variable, f"{variable}_FILE")
        }
        return {
            **os.environ,
            **{name: value for name, value in given.items() if value is not None},
        }

    def database_password(self) -> str:
        """Return the database's password, empty without its file (Nogat DEV-13.1).

        It is the text of the file without its trailing newlines, as the entrypoint of
        the db's image reads the same file.

        Raises
        ------
        InvalidSettingError
            When POSTGRES_PASSWORD holds the password itself.
        OSError
            When the file cannot be read; the error names the file, never its text.
        ValueError
            When the file is not UTF-8 text.
        """
        found = credentials.source_of("postgres-password", self.credential_environ())
        if found.path is None:
            return ""
        return _password_of_file(str(found.source), str(found.path))

    def api_role_password(self) -> str:
        """Return the password that ``scripts.migrate_database`` gives the API's role.

        The text of the file POSTGRES_API_PASSWORD_FILE names, read as in
        :meth:`database_password`; empty without one.
        """
        return _password_of_file(
            "POSTGRES_API_PASSWORD_FILE", self.postgres_api_password_file
        )

    @property
    def database_url(self) -> str:
        """Build PostgreSQL connection URL.

        The address of DATABASE_URL, for a test or a one-off command, else that of the
        ``POSTGRES_*`` settings, with the password of ``database_password()``, escaped,
        so that every character of it reaches the database.

        Raises
        ------
        InvalidSettingError
            When DATABASE_URL holds a password (Nogat DEV-13.1).
        """
        env_url = os.getenv("DATABASE_URL")
        if env_url:
            url = make_url(env_url)
            if url.password is not None or "password" in url.query:
                raise InvalidSettingError(
                    "database_url_password",
                    reason="credential_in_environment",
                    variable="DATABASE_URL",
                )
        else:
            url = URL.create(
                "postgresql",
                username=self.postgres_user,
                host=self.postgres_host,
                port=self.postgres_port,
                database=self.postgres_db,
            )
        return url.set(password=self.database_password() or None).render_as_string(
            hide_password=False
        )

    def warn_if_default_credentials(self) -> None:
        """Log a warning when the database URL is built without a password.

        Called at start (``get_settings()``), it builds the URL, so that a deployment
        whose secret cannot be read, or stands in a variable, stops there. A one-off
        DATABASE_URL without a password is no fault: libpq has its own password file.
        """
        password = make_url(self.database_url).password
        if not password and not os.getenv("DATABASE_URL"):
            logger.warning(
                "The database password is empty. Set POSTGRES_PASSWORD_FILE to the "
                "file that holds it."
            )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )


@lru_cache
def get_settings() -> Settings:
    """
    Get cached settings instance.

    Returns
    -------
    Settings
        Application settings
    """
    settings = Settings()
    settings.warn_if_default_credentials()
    return settings


# ---------------------------------------------------------------------------
# YAML pipeline configuration
# ---------------------------------------------------------------------------

# The keys that the pipeline reads (scripts/bootstrap.py, scripts/process_dem.py,
# scripts/download_sewer.py and the sewer routes of the admin API)
_DEFAULT_CONFIG = {
    "dem": {
        # BDOT10k streams burned into the DEM: "all" or "main" (core.hydrology)
        "stream_burning": "all",
        # Interpolate the nodata the DEM data encloses before the fill, so that it
        # drains nothing (core.hydrology.interpolate_enclosed_nodata)
        "fill_enclosed_nodata": False,
    },
    "soil": {
        # The SoilGrids layers of the soil groups of bootstrap step 5 (ADR-079):
        # "least-permeable" (the least permeable layer of 0-100 cm) or "topsoil" (the
        # 0-5 cm layer); utils.kartograf_store.HSG_DEPTH_RULES
        "hsg_depth_rule": DEFAULT_HSG_DEPTH_RULE,
        # The soil group of an area without any soil data; None: no group, no CN
        # (ADR-097)
        "default_hsg": None,
    },
    "paths": {
        "cache_dir": "cache",
    },
    "sewer": {
        "enabled": False,
        "inlet_burn_depth_m": 0.5,
        "source": {
            "type": "file",
            "path": None,
            "lines_layer": None,
            "points_layer": None,
            "assumed_crs": None,
            "format": "auto",
        },
        "field_mapping": {
            "node_id": "id",
            "node_role": "role",
            "downstream_id": "downstream_id",
            "edge_from": "from_node",
            "edge_to": "to_node",
            "invert_elev": None,
            "depth": None,
            "diameter": None,
            "rim_elevation": None,
            "max_depth": None,
            "ponded_area": None,
            "outfall_type": None,
            "manning": None,
            "material": None,
            "cross_section": None,
            "width": None,
            "height": None,
        },
        "role_mapping": {
            "inlet": "inlet",
            "outlet": "outlet",
            "junction": "junction",
            "storage": "storage",
        },
    },
}


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    """Recursively merge *override* into *base*, returning a new dict."""
    result = deepcopy(base)
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = deepcopy(value)
    return result


def _unknown_keys(known: dict[str, Any], given: dict[str, Any]) -> list[str]:
    """Return the keys of *given* that *known* lacks, each as ``section.key``."""
    unknown = []
    for key, value in given.items():
        if key not in known:
            unknown.append(str(key))
        elif isinstance(known[key], dict) and isinstance(value, dict):
            unknown += [f"{key}.{name}" for name in _unknown_keys(known[key], value)]
    return unknown


def load_config(path: str) -> dict[str, Any]:
    """Load pipeline config from a YAML file, merging with defaults.

    If the file does not exist, returns default configuration.
    Partial YAML files are merged — missing keys fall back to defaults. A key that
    nothing reads (a slip, or a setting of an earlier version) is logged.
    """
    config = deepcopy(_DEFAULT_CONFIG)
    if os.path.exists(path):
        with open(path) as f:
            user_config = yaml.safe_load(f) or {}
        unknown = _unknown_keys(config, user_config)
        if unknown:
            logger.warning(
                "%s has keys that nothing reads: %s", path, ", ".join(unknown)
            )
        config = _deep_merge(config, user_config)
    return config
