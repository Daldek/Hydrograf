"""
The sign-in of every admin route (Nogat DEV-15.22, ADR-086, ADR-101).

The header X-Admin-Key is compared in constant time with the key of the file
``keys/hydrograf-admin.key`` or, without it, of the one HYDROGRAF_ADMIN_API_KEY_FILE
names (``core.credentials``). The file is read on every request, so a rotated key
applies at once. A refusal is ``unauthorized`` (401) with the reason
``admin_key_not_configured`` (the server has no key it can use: every admin route
refuses), ``admin_key_missing`` or ``admin_key_invalid``. No key is generated and none
is ever logged. On a server with its clients' keys the client's key is checked before
(``api.front``).
"""

import logging
import secrets

from fastapi import Security
from fastapi.security import APIKeyHeader

from core.config import get_settings
from core.credentials import admin_key
from core.errors import InvalidSettingError, UnauthorizedError

logger = logging.getLogger(__name__)

# The scheme of the OpenAPI document; a refusal is this module's, not FastAPI's
ADMIN_KEY = APIKeyHeader(
    name="X-Admin-Key",
    scheme_name="X-Admin-Key",
    description="The admin key of the deployment",
    auto_error=False,
)


def _expected_key() -> str | None:
    """Return the server's admin key, None when it has none it can use."""
    try:
        return admin_key(get_settings().credential_environ())
    except InvalidSettingError as error:  # the start checked it: it changed since
        logger.error("The admin key cannot be read: %s", error.message)
        return None


def verify_admin_key(x_admin_key: str | None = Security(ADMIN_KEY)) -> None:
    """
    FastAPI dependency: compare the X-Admin-Key header with the server's admin key.

    Raises
    ------
    UnauthorizedError
        ``unauthorized`` (401) when the server has no key or the key is missing or
        wrong.
    """
    expected = _expected_key()
    if expected is None:
        raise UnauthorizedError(
            "admin_key_not_configured", reason="admin_key_not_configured"
        )
    if not x_admin_key:
        raise UnauthorizedError("admin_key_missing", reason="admin_key_missing")
    if not secrets.compare_digest(x_admin_key.encode(), expected.encode()):
        raise UnauthorizedError("admin_key_invalid", reason="admin_key_invalid")
