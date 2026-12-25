"""The route class of every route that reads the database.

FastAPI keeps the session of ``Depends(get_db)`` until the answer is sent, and turns
what a synchronous route returns into JSON in a second thread. A burst of requests then
stands still: the pool's connections are held by answers that wait for a thread, and
every thread waits for a connection. So the session is closed in the thread of the
route, as it ends.
"""

import functools
import inspect
from collections.abc import Callable
from typing import Any

from fastapi.routing import APIRoute
from sqlalchemy.orm import Session


def _releasing(endpoint: Callable[..., Any]) -> Callable[..., Any]:
    """Return ``endpoint`` that closes the sessions it was given before it returns."""
    if inspect.iscoroutinefunction(endpoint):  # its answer needs no second thread
        return endpoint

    @functools.wraps(endpoint)
    def run(**arguments: Any) -> Any:
        try:
            return endpoint(**arguments)
        finally:
            for value in arguments.values():
                if isinstance(value, Session):
                    value.close()

    return run


class DbRoute(APIRoute):
    """A route whose connection is back in the pool before its answer is built."""

    def __init__(self, path: str, endpoint: Callable[..., Any], **options: Any) -> None:
        super().__init__(path, _releasing(endpoint), **options)
