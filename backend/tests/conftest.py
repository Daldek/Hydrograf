"""
Shared test fixtures for pytest.

Provides mock database sessions, sample data, and common fixtures
used across unit and integration tests.
"""

import inspect
import json
import os
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from functools import cache
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest

# Read when api.main is first imported: the host of the TestClient's requests, and the
# network of nginx, from which the tests' requests of a proxy come
os.environ["HYDROGRAF_ALLOWED_HOSTS"] = "testserver"
os.environ["HYDROGRAF_TRUSTED_PROXIES"] = "127.0.0.1,172.18.0.0/16"


@pytest.fixture(autouse=True, scope="session")
def _no_keys_of_the_account(tmp_path_factory: pytest.TempPathFactory) -> None:
    """Hide the key files of the account that runs the tests (``core.credentials``)."""
    os.environ["XDG_CONFIG_HOME"] = str(tmp_path_factory.mktemp("config"))


@pytest.fixture(autouse=True)
def _private_kartograf_store(monkeypatch: pytest.MonkeyPatch) -> None:
    """Give every test the private Kartograf store of its cache directory (ADR-061).

    A ``HYDROGRAF_KARTOGRAF_ROOT`` of the shell names a real store shared with other
    producers (ADR-066); no test may download into it or clean it.
    """
    monkeypatch.delenv("HYDROGRAF_KARTOGRAF_ROOT", raising=False)


@pytest.fixture(autouse=True)
def _fresh_traffic(tmp_path_factory: pytest.TempPathFactory) -> None:
    """Give every test the limits and daily totals of a new process (ADR-084).

    The suite's requests all come from one client address, so one shared limit would
    refuse them after the first 300; the statistics go to the session's temporary
    directory, never to ``/data``. The middleware is made again too, with its layer,
    which counts the active jobs (``api.front``).
    """
    from api.main import app
    from api.traffic import Traffic
    from core.config import Settings

    data_dir = tmp_path_factory.getbasetemp() / "data"
    app.state.traffic = Traffic(Settings(hydrograf_data_dir=str(data_dir)))
    app.middleware_stack = None


@pytest.fixture(autouse=True)
def _no_kept_extents() -> None:
    """Give every test a process that has computed no extent (core.table_version)."""
    from core import table_version

    table_version._extents.clear()


@cache
def _result_validator(document: str) -> Any:
    """Return the validator of a document's published schema, None without one."""
    from jsonschema import Draft202012Validator

    name = f"{document.replace('/', '-')}.schema.json"
    path = Path(__file__).resolve().parents[2] / "schemas" / name
    if not path.is_file():
        return None
    return Draft202012Validator(json.loads(path.read_text(encoding="utf-8")))


@pytest.fixture(autouse=True)
def _answers_keep_their_schemas(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Hold the result of every command a test runs against its schema (AGI-4.1)."""
    from api import jobs
    from api.endpoints import commands
    from api.envelope import envelope
    from tests.stand_in import StandIn

    problems: list[str] = []

    def checked(command: str, schema: str, outcome: Any, **options: Any) -> Any:
        answer = envelope(command, schema, outcome, **options)
        validator = _result_validator(schema)
        if validator is None or outcome is None or isinstance(outcome, StandIn):
            return answer
        problems.extend(
            f"{command}: {error.json_path}: {error.message[:200]}"
            for error in validator.iter_errors(answer["result"])
        )
        return answer

    for module in (commands, jobs):
        monkeypatch.setattr(module, "envelope", checked)
    yield
    assert problems == []


@contextmanager
def _job_session() -> Iterator[Any]:
    """Open the database session of a job: the test's ``get_db`` override, if any.

    A job runs in a thread of its own, outside FastAPI's dependencies, so it sees the
    database a synchronous route would see only through this factory.
    """
    from api.main import app
    from core.database import get_db, get_db_session

    override = app.dependency_overrides.get(get_db)
    if override is None:
        with get_db_session() as db:
            yield db
        return
    made = override()
    if not inspect.isgenerator(made):
        yield made
        return
    try:
        yield next(made)
    finally:
        made.close()


def _memory_jobs() -> None:
    """Give the app the job store of a new process that keeps no jobs file."""
    from api.jobs import JobStore
    from api.main import app

    app.state.jobs = JobStore(None, session=_job_session)


@pytest.fixture(autouse=True, scope="session")
def _no_jobs_file() -> None:
    """Keep the jobs of the whole session out of the shell's state directory (ADR-091).

    The store of ``api.main`` lists its active jobs in
    ``<state_dir>/hydrograf/jobs.json``; a fixture of a module or a class runs before
    the store of each test (``_fresh_jobs``) and gets this one.
    """
    _memory_jobs()


@pytest.fixture(autouse=True)
def _fresh_jobs() -> None:
    """Give every test the job store of a new process: in memory, on its database."""
    _memory_jobs()


@pytest.fixture(autouse=True, scope="session")
def _logs_in_session_temp(tmp_path_factory: pytest.TempPathFactory) -> None:
    """Write the app's logs (Nogat DEV-12.6) into the session's temporary directory.

    ``api.main.log`` resolves its directory from the shell's state_dir when imported;
    no test may write into ``~/.local/state/nogat`` or prune the files there.
    """
    from api.main import log

    log.close()
    log.directory = tmp_path_factory.getbasetemp() / "state" / "hydrograf" / "logs"


@pytest.fixture
def log_records(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[Callable[[], list[dict[str, Any]]]]:
    """Give the app's logs a directory of the test alone; return the records' reader.

    The reader returns every record written during the test, file by file in the
    order of their names (``access``, ``app``, ``lifecycle``), each in written order.
    """
    from api.main import log

    directory = tmp_path / "logs"
    log.close()
    monkeypatch.setattr(log, "directory", directory)

    def read() -> list[dict[str, Any]]:
        return [
            json.loads(line)
            for path in sorted(directory.glob("*.jsonl"))
            for line in path.read_text(encoding="utf-8").splitlines()
        ]

    yield read
    log.close()


@pytest.fixture
def mock_db():
    """Create mock database session."""
    return MagicMock()
