"""
What this server serves, ``GET /api/v1/server`` (``nogat-server/1``, AGI-6.7, ADR-091).

One entry for Hydrograf: its version, its API's major and base, its capabilities in its
own words (the groups of its catalog, the catalog itself and the jobs), its OGC API and
the lines of the providers of its data. A server that shows its own page adds the
address of its GUI (the deployment's ``[nogat] gui`` table names it, else the root of
this host) and its regulamin with its version where the deployment names an operator; on
one that serves a front (``api.front``) both are the front's. Every address on this host
is relative to the document, so that it reads right behind any prefix.
"""

from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel, Field

from api.catalog import COMMANDS
from api.envelope import TOOL
from api.front import front_keys
from core.attribution import CATCHMENT, instance_lines
from core.config import deployment_gui, get_settings
from core.terms import URL, current_terms
from core.version import get_version

router = APIRouter()

SERVER_SCHEMA = "nogat-server/1"
# The root of this host, seen from the document at /api/v1/server
ROOT = "../../"


def capabilities() -> list[str]:
    """Return what the server serves, in its own words.

    The groups of the catalog's commands, in the catalog's order, but the catalog's
    own (``commands``), then ``catalog`` and ``jobs``.
    """
    groups = dict.fromkeys(command.name.split()[0] for command in COMMANDS)
    groups.pop("commands", None)
    return [*groups, "catalog", "jobs"]


class ServerTerms(BaseModel):
    """The regulamin the service serves and its version."""

    url: str = Field(..., description="Its address, relative to this document")
    version: str = Field(..., description="Its version, e.g. 1.1")


class ServerService(BaseModel):
    """Hydrograf's entry in ``nogat-server/1``."""

    tool: str = Field(TOOL, description="`hydrograf`")
    version: str = Field(..., description="The version of Hydrograf")
    api: dict[str, str] = Field(
        ..., description='`{"1": "../v1"}`, relative to this document'
    )
    ogcapi: str = Field(..., description="The landing page of its OGC API")
    capabilities: list[str] = Field(..., description="What the server serves")
    gui: str | None = Field(
        None, description="The address of its GUI; absent on a server behind a front"
    )
    terms: ServerTerms | None = Field(
        None,
        description="Its regulamin, where the deployment names an operator; absent on "
        "a server behind a front",
    )
    attribution: list[str] = Field(
        ..., description="The attribution lines of its data's providers (DEV-20.6)"
    )
    terms_notice: list[str] = Field(
        ..., description="The terms lines of the same providers (DEV-20.7)"
    )


class ServerDocument(BaseModel):
    """What this server serves, ``nogat-server/1`` (AGI-6.7)."""

    schema_: str = Field(SERVER_SCHEMA, alias="schema", description="`nogat-server/1`")
    services: list[ServerService] = Field(..., description="Hydrograf alone")


def server_document() -> dict[str, Any]:
    """Return the document ``nogat-server/1`` of this server."""
    lines = instance_lines(CATCHMENT, get_settings().frontend_data_dir)
    service: dict[str, Any] = {
        "tool": TOOL,
        "version": get_version(),
        "api": {"1": "../v1"},
        "ogcapi": f"{ROOT}ogcapi/",
        "capabilities": capabilities(),
    }
    if front_keys() is None:
        service["gui"] = deployment_gui(get_settings()).get(TOOL) or ROOT
        terms = current_terms()
        if terms is not None:
            url = f"{ROOT}{URL.removeprefix('/')}"
            service["terms"] = {"url": url, "version": terms.version}
    service["attribution"] = list(lines.attribution)
    service["terms_notice"] = list(lines.terms_notice)
    return {"schema": SERVER_SCHEMA, "services": [service]}


@router.get(
    "/server",
    response_model=ServerDocument,
    response_model_exclude_none=True,
    summary="Describe what this server serves.",
    description=(
        "`nogat-server/1`: Hydrograf's version, its API's base, its capabilities, its "
        "GUI, its regulamin and its providers' lines. The first request of a client "
        "or a proxy that does not know this server."
    ),
)
def server() -> dict[str, Any]:
    """Answer ``nogat-server/1`` (see the module)."""
    return server_document()
