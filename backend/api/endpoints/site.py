"""
Two routes of the former front end (ADR-104), until they leave too.

The lines of the service's data and the count of the files the interface saved.
"""

from fastapi import APIRouter, Response

from api.endpoints.layers import lines_of_layers
from models.schemas import TermsInfo

router = APIRouter()


@router.get("/terms", response_model=TermsInfo)
def terms_info() -> TermsInfo:
    """
    Return the service's lines; the regulamin and the operator are the front's.

    `url` and `operator_email` are always null. The lines are those of
    `GET /layers/attribution`.
    """
    return TermsInfo(url=None, operator_email=None, **lines_of_layers().model_dump())


@router.post("/downloads", status_code=204)
def count_download() -> Response:
    """
    Count one file the interface saved (the daily total `downloads`, DEV-15.11).

    The interface builds its files (hyetograph CSV and JSON, hand-off) in the browser
    and reports each one here; api/traffic.py adds the answer to the day's totals.
    Nothing else is stored.
    """
    return Response(status_code=204)
