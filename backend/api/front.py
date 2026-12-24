"""Who may ask the server: Tuga's layer around the app (Nogat AGI-6.13, ADR-101).

A front such as Latarnik, a network edge or a tool that calls Hydrograf is a client
with a key of its own. With the file of these keys (``core.credentials``) every request
but ``/health`` carries ``Authorization: Bearer <key>``, each key is one client of the
limits (``api.traffic``), no client address is read, and the scheme and the prefix of a
request are those its client sends.

Without the file anybody may ask: a client is its address, which ``X-Forwarded-For``
gives only when a trusted proxy sends it (HYDROGRAF_TRUSTED_PROXIES), and a request for
a host the server does not know (HYDROGRAF_ALLOWED_HOSTS), or a write that a page of
another site sends, is refused.

The layer also counts the active jobs of each client. The limits of requests stay in
``api.traffic``, since a page over one answers a page. The app itself answers
``/health``, which passes beside the layer and checks the database, and
``GET /api/v1/server``, whose lines follow the data of the instance.
"""

import functools
from urllib.parse import urlsplit

from starlette.types import ASGIApp, Receive, Scope, Send
from tuga import ClientKeys, Health, Layer, Service

from core.config import deployment_gui, get_settings
from core.credentials import TOOL, client_keys, refused_settings
from core.version import get_version


@functools.cache
def front_keys() -> ClientKeys | None:
    """Return the clients' keys this process serves with, read once; None without."""
    return client_keys(get_settings().credential_environ())


def _hosts() -> list[str]:
    """Return the hosts the server answers for beside this computer's own names."""
    settings = get_settings()
    listed = [host.strip() for host in settings.hydrograf_allowed_hosts.split(",")]
    own = deployment_gui(settings).get(TOOL, "")
    return [*filter(None, listed), *([own] if urlsplit(own).netloc else [])]


def layer(app: ASGIApp) -> Layer:
    """Return Tuga's layer of this deployment around ``app``.

    Raises
    ------
    InvalidSettingError
        For a key file, a trusted proxy or a host that cannot be used.
    """
    settings = get_settings()
    keys = front_keys()
    with refused_settings():
        return Layer(
            app,
            service=Service(tool=TOOL, version=get_version()),
            clients=keys,
            is_limited=lambda method, path: False,
            job_limit=settings.hydrograf_job_limit,
            trusted_proxies=settings.hydrograf_trusted_proxies,
            proxy_prefix=settings.hydrograf_proxy_prefix,
            hosts=_hosts(),
            content_types=("application/json", "multipart/form-data"),
            # The app answers /api/v1/server itself; /health never gets here
            front_health=lambda host: Health(),
        )


class Front:
    """ASGI middleware: the layer, made at the first request, around the app."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    @functools.cached_property
    def _layer(self) -> Layer:
        return layer(self.app)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Pass ``/health`` and the lifespan to the app, the rest to the layer."""
        if scope["type"] == "lifespan" or scope["path"] == "/health":
            await self.app(scope, receive, send)
        else:
            await self._layer(scope, receive, send)
