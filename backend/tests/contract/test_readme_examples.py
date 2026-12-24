"""Contract: the examples of README.md and docs/USAGE.md agree with the code (DOC-2.6).

The REST examples name a route of the API (``/api/v1``, ADR-091), or one the app serves
outside it (``/health``), and send options that its command accepts (a job's start, the
options of its long command); the routes the documents name exist; and the commands of
the shell blocks start programs and options that exist.
"""

import importlib
import json
import re
import shlex
import subprocess
import sys
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

from pydantic import BaseModel
from starlette.routing import Match

from api import API_BASE, catalog
from api.jobs import JobStart
from api.main import app
from models import schemas

ROOT = Path(__file__).resolve().parents[3]
DOCS = (ROOT / "README.md", ROOT / "docs" / "USAGE.md")
BACKEND = Path(__file__).resolve().parents[2]
SITE = "http://localhost:8080"
# Commands the test does not run and does not look into: setup, Docker, writing a key
# and reading the logs.
NOT_CHECKED = {"git", "cd", "cp", "docker", "umask", "echo", "jq"}
# Programs that `uv run` starts in the documents.
UV_RUN_PROGRAMS = {"alembic", "uvicorn", "python"}
COMMANDS = {command.operation_id: command for command in catalog.COMMANDS}


def _text() -> str:
    return "\n".join(doc.read_text(encoding="utf-8") for doc in DOCS)


def _commands() -> list[list[str]]:
    """Return the commands of the documents' bash blocks, continuation lines joined."""
    text = _text()
    commands: list[list[str]] = []
    for block in re.findall(r"```bash\n(.*?)```", text, flags=re.S):
        for line in re.sub(r"\\\n", " ", block).splitlines():
            words = shlex.split(line, comments=True)
            if words:
                commands.append(words)
    return commands


def _check_options(operation: dict[str, Any], options: dict[str, Any]) -> None:
    """Check the options of a call against the model of its route."""
    operation_id = operation["operationId"]
    if operation_id == "start_job":
        start = JobStart.model_validate(options)
        catalog.find(start.command).options.model_validate(start.options)
    elif operation_id in COMMANDS:
        COMMANDS[operation_id].options.model_validate(options)
    else:
        schema = operation["requestBody"]["content"]["application/json"]["schema"]
        model: type[BaseModel] = getattr(schemas, schema["$ref"].rsplit("/", 1)[1])
        model.model_validate(options)


def test_readme_commands_start_known_programs():
    unknown = []
    for words in _commands():
        if words[0] in NOT_CHECKED or words[0] == "curl":
            continue
        if words[:2] == ["uv", "sync"]:
            continue
        if words[:2] == ["uv", "run"] and words[2] in UV_RUN_PROGRAMS:
            continue
        unknown.append(" ".join(words))

    assert not unknown, f"documented commands this test does not know: {unknown}"


def _served_outside_the_api(method: str, path: str) -> bool:
    """Whether the app serves ``method path`` outside its OpenAPI (``/health``)."""
    scope = {"type": "http", "path": path, "method": method, "root_path": ""}
    return any(route.matches(scope)[0] is Match.FULL for route in app.routes)


def test_readme_curl_examples_match_the_routes():
    paths = app.openapi()["paths"]
    curls = [words for words in _commands() if words[0] == "curl"]
    assert curls, "the documents have no curl example"

    for words in curls:
        method = words[words.index("-X") + 1] if "-X" in words else "GET"
        url = next(word for word in words if word.startswith("http"))
        assert url.startswith(f"{SITE}/"), url
        parts = urlsplit(url[len(SITE) :])
        if not parts.path.startswith(f"{API_BASE}/"):
            assert _served_outside_the_api(method, parts.path), f"{method} {parts.path}"
            continue
        api_path = parts.path.removeprefix(API_BASE)
        operation = paths.get(api_path, {}).get(method.lower())
        assert operation is not None, f"documented {method} {parts.path}"
        if "-d" in words:
            _check_options(operation, json.loads(words[words.index("-d") + 1]))
        elif parts.query:
            query = parse_qs(parts.query, strict_parsing=True)
            _check_options(operation, {key: v[-1] for key, v in query.items()})


def test_readme_capabilities_name_existing_routes():
    paths = app.openapi()["paths"]
    # `METHOD /route`: in the table under the prefix /api/v1, elsewhere with it;
    # routes with a {placeholder}, a <placeholder> or a * are not matched.
    listed = re.findall(r"`(GET|POST|PUT|DELETE) (/[^`{<*]*)`", _text())
    assert listed, "the documents list no route"

    missing = [
        f"{method} {path}"
        for method, path in listed
        if method.lower() not in paths.get(path.removeprefix(API_BASE), {})
    ]

    assert not missing, f"documented routes that the API lacks: {missing}"


def test_readme_bootstrap_options_exist():
    commands = [
        words
        for words in _commands()
        if words[:5] == ["uv", "run", "python", "-m", "scripts.bootstrap"]
    ]
    assert commands, "the documents have no bootstrap example"
    help_text = subprocess.run(
        [sys.executable, "-m", "scripts.bootstrap", "--help"],
        cwd=BACKEND,
        capture_output=True,
        text=True,
        check=True,
    ).stdout

    for words in commands:
        for option in (word for word in words if word.startswith("--")):
            assert option in help_text, f"bootstrap has no option {option}"


def test_readme_uvicorn_target_exists():
    targets = [
        words[3] for words in _commands() if words[:3] == ["uv", "run", "uvicorn"]
    ]
    assert targets, "the documents have no uvicorn example"

    for target in targets:
        module, attribute = target.split(":")
        assert hasattr(importlib.import_module(module), attribute), target
