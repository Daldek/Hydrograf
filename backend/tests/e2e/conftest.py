"""Fixtures of the tests of a running instance (ADR-104).

Every test of this directory is marked ``e2e``: the default run and the gate leave it
out, the ``e2e`` job of CI runs it (``uv run pytest tests/e2e -m e2e``). It needs
PostGIS (``DATABASE_URL``, a role that may create databases, as for the ``db`` tests)
and, for the operator's page, Playwright's Chromium (``uv run playwright install
chromium``); without either the
tests are skipped, but when ``CI`` is set they fail.

* ``site`` (session): the API under uvicorn on the synthetic catchment of
  ``tests/e2e/site.py``, in a private database and a temporary data root.
* ``chromium`` (package): one headless Chromium. Playwright's sync API runs an event
  loop in the main thread, so it stops with this directory's last test.
* ``tab``: a recording tab at 1440 px in the system's light theme. At its end it fails
  the test on any CSP violation, page error, console error or request outside the
  recorded answers.
"""

import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Error, expect, sync_playwright

from tests.conftest_db import _db_available
from tests.e2e.browser import EXPECT_TIMEOUT_MS, Tab, open_tab
from tests.e2e.site import build_data, serve_site
from tests.scratch_db import scratch_database

HERE = Path(__file__).resolve().parent


def pytest_collection_modifyitems(
    config: pytest.Config, items: list[pytest.Item]
) -> None:
    for item in items:
        if HERE in Path(str(item.fspath)).resolve().parents:
            item.add_marker(pytest.mark.e2e)


def unavailable(reason: str) -> None:
    """Skip the test for a missing prerequisite; under CI fail it instead."""
    if os.environ.get("CI"):
        pytest.fail(f"{reason}; CI must run the browser tests", pytrace=False)
    pytest.skip(reason)


@pytest.fixture(scope="session")
def site(tmp_path_factory: pytest.TempPathFactory) -> Iterator[str]:
    """The address of the API."""
    if not _db_available():
        unavailable("PostGIS is not available (DATABASE_URL)")
    root = tmp_path_factory.mktemp("e2e")
    with scratch_database() as url:
        build_data(url, root)
        with serve_site(url, root) as base:
            yield base


@pytest.fixture(scope="package")
def chromium() -> Iterator[Browser]:
    """One headless Chromium of Playwright for the package."""
    with sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch()
        except Error as error:
            unavailable(
                "Chromium does not start; install it with "
                f"`uv run playwright install chromium` ({error})"
            )
            raise
        expect.set_options(timeout=EXPECT_TIMEOUT_MS)
        yield browser
        expect.set_options(timeout=None)
        browser.close()


@pytest.fixture
def tab(chromium: Browser, site: str) -> Iterator[Tab]:
    """A recording tab of the site."""
    with open_tab(chromium, site) as opened:
        yield opened
        assert opened.problems() == []
