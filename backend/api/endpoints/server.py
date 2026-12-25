"""
What this server serves, ``GET /api/v1/server`` (``nogat-server/1``, AGI-6.7, ADR-091).

One entry for Hydrograf: its version, its API's major and base, its capabilities in its
own words (the groups of its catalog, the catalog itself and the jobs), its OGC API and
the lines of the providers of its data. It serves no GUI and no regulamin: both are the
front's (ADR-104). Every address on this host is relative to the document, so that it
reads right behind any prefix.
"""

from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel, Field

from api.catalog import COMMANDS
from api.envelope import TOOL
from core.attribution import CATCHMENT, instance_lines
from core.config import get_settings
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


class ServerService(BaseModel):
    """Hydrograf's entry in ``nogat-server/1``."""

    tool: str = Field(TOOL, description="`hydrograf`")
    version: str = Field(..., description="The version of Hydrograf")
    api: dict[str, str] = Field(
        ..., description='`{"1": "../v1"}`, relative to this document'
    )
    ogcapi: str = Field(..., description="The landing page of its OGC API")
    capabilities: list[str] = Field(..., description="What the server serves")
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
    service["attribution"] = list(lines.attribution)
    service["terms_notice"] = list(lines.terms_notice)
    return {"schema": SERVER_SCHEMA, "services": [service]}


@router.get(
    "/server",
    response_model=ServerDocument,
    response_model_exclude_none=True,
    summary="Describe what this server serves.",
    description=(
        "`nogat-server/1`: Hydrograf's version, its API's base, its capabilities and "
        "its providers' lines. The first request of a client "
        "or a proxy that does not know this server."
    ),
)
def server() -> dict[str, Any]:
    """Answer ``nogat-server/1`` (see the module)."""
    return server_document()
