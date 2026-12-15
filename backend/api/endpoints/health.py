"""
Health check endpoint.

Provides system health status including database connectivity. Uptime monitors
check this path only (Nogat DEV-15.21): GET and HEAD, never cached, outside the
request limit and the daily totals (``api/traffic.py``).
"""

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from core.database import get_db
from core.version import get_version

router = APIRouter()


class HealthResponse(BaseModel):
    """Health check response model."""

    status: str
    database: str
    version: str


@router.api_route("/health", methods=["GET", "HEAD"], response_model=HealthResponse)
def health_check(response: Response, db: Session = Depends(get_db)) -> HealthResponse:
    """
    Check system health.

    Returns
    -------
    HealthResponse
        System health status including database connectivity
    """
    response.headers["Cache-Control"] = "no-store"
    # Check database connection
    try:
        db.execute(text("SELECT 1"))
        db_status = "connected"
    except Exception as e:
        db_status = f"error: {str(e)}"

    status = "healthy" if db_status == "connected" else "unhealthy"

    return HealthResponse(
        status=status,
        database=db_status,
        version=get_version(),
    )
