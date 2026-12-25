"""The credentials Hydrograf reads, each from a file only (Nogat DEV-13.1, DEV-18.4).

A credential comes from its fixed file ``<config>/nogat/keys/hydrograf-<name>.key`` or,
without it, from the file its variable with ``_FILE`` names. The variable that would
hold the value itself stops the start, and so do a ``_FILE`` variable that is set and
blank and a key file others may read: Tuga's reader finds and checks them.
"""

from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from typing import Final, cast

import tuga

from core._errors import ErrorCodeName
from core.errors import InvalidSettingError

TOOL: Final = "hydrograf"

# The variable of each credential, by the name in its fixed file
VARIABLES: Final = {
    "front": "HYDROGRAF_FRONT_KEY",
    "admin": "HYDROGRAF_ADMIN_API_KEY",
    "postgres-password": "POSTGRES_PASSWORD",
}


@contextmanager
def refused_settings() -> Iterator[None]:
    """Raise a setting Tuga refuses as Hydrograf's own error.

    Raises
    ------
    InvalidSettingError
        With Tuga's code, reason and text, none of which holds a credential.
    """
    try:
        yield
    except tuga.TugaError as error:
        details = {**error.details}
        reason = str(details.pop("reason", "setting_refused"))
        raise InvalidSettingError(
            "setting_refused",
            reason=reason,
            code=cast(ErrorCodeName, error.code),
            cause=error.message,
            **details,
        ) from None


def source_of(
    name: str, environ: Mapping[str, str] | None = None
) -> tuga.CredentialSource:
    """Return where the credential ``name`` of ``VARIABLES`` is, without reading it."""
    with refused_settings():
        return tuga.credential_source(
            TOOL, name, variable=VARIABLES[name], environ=environ
        )


def client_keys(environ: Mapping[str, str]) -> tuga.ClientKeys | None:
    """Return the keys of the server's clients (AGI-6.13), None without their file."""
    with refused_settings():
        return tuga.client_keys(TOOL, environ=environ)


def admin_key(environ: Mapping[str, str]) -> str | None:
    """Return the key of the admin routes, None without its file."""
    with refused_settings():
        return tuga.credential(
            TOOL, "admin", variable=VARIABLES["admin"], environ=environ
        )
