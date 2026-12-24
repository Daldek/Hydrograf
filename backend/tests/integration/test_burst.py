"""A burst of requests, through uvicorn, with fewer connections than threads.

A route that keeps its connection until its answer is built stops the whole server here:
every thread waits for a connection whose holder waits for a thread (api/routing.py).
"""

import asyncio
import threading
import time
from collections.abc import Iterator

import httpx
import pytest
import uvicorn
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session
from sqlalchemy.pool import QueuePool

import api.endpoints.ogcapi
from api.main import app
from api.routing import DbRoute
from core.database import get_db

# More than the 40 threads of the server together with the connections of the pool
REQUESTS = 60
POOL_TIMEOUT_S = 5


@pytest.fixture
def address(monkeypatch) -> Iterator[str]:
    """The app under uvicorn, its database SQLite with a small pool."""
    engine = create_engine(
        "sqlite://",
        poolclass=QueuePool,
        pool_size=3,
        max_overflow=0,
        pool_timeout=POOL_TIMEOUT_S,
        connect_args={"check_same_thread": False},
    )

    def session() -> Iterator[Session]:
        with Session(engine) as db:
            yield db

    def extent(collection: object, db: Session) -> None:
        db.execute(text("SELECT 1"))

    monkeypatch.setitem(app.dependency_overrides, get_db, session)
    monkeypatch.setattr(api.endpoints.ogcapi, "extent", extent)
    server = uvicorn.Server(
        uvicorn.Config(app, port=0, lifespan="off", log_level="error")
    )
    thread = threading.Thread(target=server.run)
    thread.start()
    while not server.started:
        time.sleep(0.01)
    port = server.servers[0].sockets[0].getsockname()[1]
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join()
    engine.dispose()


@pytest.mark.parametrize("path", ["/health", "/ogcapi/collections"])
def test_a_burst_does_not_stand_still(address, path):
    async def burst() -> list[int]:
        limits = httpx.Limits(max_connections=REQUESTS)
        async with httpx.AsyncClient(limits=limits, timeout=60) as client:
            answers = await asyncio.gather(
                *(client.get(address + path) for _ in range(REQUESTS))
            )
        return [answer.status_code for answer in answers]

    assert set(asyncio.run(burst())) == {200}


def _routes(router) -> Iterator[object]:
    """The routes of a router and of those included in it."""
    for route in router.routes:
        included = getattr(route, "original_router", None)
        if included is None:
            yield route
        else:
            yield from _routes(included)


def test_every_route_with_a_session_gives_it_back():
    """So a new route cannot bring the standstill back."""

    def asks(dependant) -> bool:
        return dependant.call is get_db or any(map(asks, dependant.dependencies))

    routes = [
        route
        for route in _routes(app)
        if hasattr(route, "dependant") and asks(route.dependant)
    ]

    assert routes
    assert not [route.path for route in routes if not isinstance(route, DbRoute)]
