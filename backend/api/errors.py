"""Problem responses of the REST API (ERR-4, AGI-6.2, AGI-6.3, AGI-6.4).

Every error of the API is ``application/problem+json`` (RFC 9457): ``type`` (the entry
of the code on the registry page), ``title``, ``status`` (the HTTP status of the code),
``detail``, ``instance`` (the request path), ``code``, ``hint`` when a fix is known,
``details`` (its ``reason`` is the project's own cause, ERR-1), ``command`` on the
route of a command and in a job's result (the catalog's name, as ``hydrograf-error/1``
names it) and, for invalid request values, ``errors[]`` with a JSON Pointer, the type
and the message of each value.

The texts follow ``Accept-Language``: English without the header, Polish for ``pl``
(the interface sends it); ``Content-Language`` names the language. So do the messages
of ``errors[]``: pydantic's own in English, a Polish text of the error type in Polish.
Codes, keys, pointers, types and reasons do not change with it. An error that the code
raises is a ``HydrografError``; the framework's own errors (an unknown route, a wrong
method, invalid values) and every unexpected exception are mapped to registry codes
here.

The OpenAPI document (``install_openapi``) is the API's, at ``/api/v1/openapi.json``:
its paths relative to the API's base and its ``servers`` URL relative to the
document, so that it reads right behind a prefix (AGI-6.2). It documents the problem
of each status an operation answers with and shows FastAPI's 422 as the 400
``validation_error`` that the API sends. Every operation names the client's key it
needs on a server that has a file of them (``api.front``).
"""

import logging
from collections.abc import Iterable, Mapping
from typing import Any, Final

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from psycopg2.errors import QueryCanceled
from pydantic import BaseModel, Field
from sqlalchemy.exc import OperationalError
from sqlalchemy.exc import TimeoutError as PoolTimeoutError
from starlette.exceptions import HTTPException as StarletteHTTPException

from api import API_BASE
from api.envelope import TOOL
from core._errors import BY_CODE
from core.errors import HydrografError, StoreUnavailableError
from core.messages import MESSAGES, Language, render

logger = logging.getLogger(__name__)

PROBLEM_MEDIA_TYPE: Final = "application/problem+json"
# The page of the registry; `#<code>` is the anchor of a code (ERR-4).
REGISTRY_PAGE: Final = (
    "https://github.com/Daldek/Nogat/blob/main/standards/ERROR_REGISTRY.md"
)
# The start of the operationId of a command's route (api.catalog)
COMMAND_PREFIX: Final = f"{TOOL}_"
# When to ask again after the database had no time or no connection for a request
BUSY_RETRY_AFTER_S: Final = 5
# The `servers` URL of the OpenAPI document, relative to the document at
# <base>/openapi.json: the base itself, /api/v1 here and /hydrograf/v1 behind Latarnik
SERVERS: Final = [
    {
        "url": "../v1",
        "description": "The API's base, relative to this document: /api/v1 on "
        "Hydrograf's own server, the base of its proxy behind one",
    }
]
# Codes of the framework's own HTTP errors; other 4xx are `validation_error`, 5xx
# `internal_error`.
_HTTP_CODES: Final = {
    401: "unauthorized",
    403: "forbidden",
    404: "not_found",
    405: "method_not_allowed",
    409: "conflict",
    429: "rate_limited",
}


class ProblemError(BaseModel):
    """One invalid value of a request."""

    pointer: str = Field(
        ..., description="JSON Pointer to the value", examples=["/body/latitude"]
    )
    type: str = Field(
        ..., description="Type of the failure", examples=["less_than_equal"]
    )
    message: str = Field(
        ..., description="What is wrong with the value, in the language of the response"
    )


class Problem(BaseModel):
    """RFC 9457 problem document of the API (``application/problem+json``)."""

    type: str = Field(..., description="Entry of the code on the registry page")
    title: str = Field(..., description="Registry title of the code")
    status: int = Field(..., description="HTTP status of the code")
    detail: str = Field(..., description="What happened")
    instance: str = Field(..., description="Path of the request that failed")
    code: str = Field(..., description="Code of the shared error registry")
    hint: str | None = Field(None, description="How to fix it, when known")
    details: dict[str, Any] = Field(
        ..., description="`reason` (the project's cause) and the context of the error"
    )
    command: str | None = Field(
        None,
        description="The catalog name of the command, on a command's route and in "
        "a job's result",
    )
    errors: list[ProblemError] | None = Field(
        None, description="Invalid request values, for `validation_error`"
    )


def language_of(header: str | None) -> Language:
    """Return the language an ``Accept-Language`` header asks for.

    Parameters
    ----------
    header : str or None
        Value of the header.

    Returns
    -------
    {"en", "pl"}
        ``"pl"`` when Polish has the highest weight among Polish and English, else
        ``"en"`` (also for a missing header or other languages).
    """
    best: tuple[float, Language] | None = None
    for item in (header or "").split(","):
        tag, _, params = item.strip().partition(";")
        primary = tag.strip().lower().split("-")[0]
        if primary not in ("pl", "en"):
            continue
        weight = 1.0
        for param in params.split(";"):
            name, _, value = param.partition("=")
            if name.strip().lower() == "q":
                try:
                    weight = float(value)
                except ValueError:
                    weight = 0.0
        language: Language = "pl" if primary == "pl" else "en"
        if weight > 0 and (best is None or weight > best[0]):
            best = (weight, language)
    return best[1] if best else "en"


def pointer_of(location: Iterable[object]) -> str:
    """Return the JSON Pointer (RFC 6901) of a FastAPI error location.

    Parameters
    ----------
    location : Iterable[object]
        The ``loc`` of a validation error, e.g. ``("body", "latitude")``.
    """
    parts = (str(part).replace("~", "~0").replace("/", "~1") for part in location)
    return "".join(f"/{part}" for part in parts)


def problem_body(
    code: str,
    *,
    detail: str,
    instance: str,
    lang: Language = "en",
    hint: str | None = None,
    details: Mapping[str, Any] | None = None,
    errors: Iterable[Mapping[str, str]] = (),
    command: str | None = None,
) -> dict[str, Any]:
    """Return the members of a problem document (RFC 9457, AGI-6.3).

    Parameters
    ----------
    code : str
        Registry code; it gives ``type``, ``title`` and ``status``.
    detail : str
        What happened, in ``lang``.
    instance : str
        Path of the request that failed.
    lang : {"en", "pl"}, optional
        Language of ``title``.
    hint : str or None, optional
        How to fix it, in ``lang``.
    details : Mapping[str, Any] or None, optional
        ``reason`` and the context of the error.
    errors : Iterable[Mapping[str, str]], optional
        Invalid values: ``pointer``, ``type``, ``message``.
    command : str or None, optional
        The catalog name of the command that failed.

    Returns
    -------
    dict[str, Any]
        The document; ``hint``, ``command`` and ``errors`` appear only when there are
        any.
    """
    entry = BY_CODE[code]
    body: dict[str, Any] = {
        "type": f"{REGISTRY_PAGE}#{code}",
        "title": entry.title_pl if lang == "pl" else entry.title,
        "status": entry.http_status,
        "detail": detail,
        "instance": instance,
        "code": code,
    }
    if hint:
        body["hint"] = hint
    body["details"] = dict(details or {})
    if command:
        body["command"] = command
    listed = list(errors)
    if listed:
        body["errors"] = listed
    return body


def command_of(request: Request) -> str | None:
    """Return the catalog name of the command whose route ``request`` matched.

    The ``operationId`` of a command's route is ``hydrograf_<group>_<verb>``
    (``api.catalog``); no other route's starts with ``hydrograf_``.
    """
    operation = getattr(request.scope.get("route"), "operation_id", None) or ""
    if not operation.startswith(COMMAND_PREFIX):
        return None
    return operation.removeprefix(COMMAND_PREFIX).replace("_", " ", 1)


def problem_response(
    request: Request,
    code: str,
    *,
    message_id: str,
    details: Mapping[str, Any],
    errors: Iterable[Mapping[str, str]] = (),
    headers: Mapping[str, str] | None = None,
    command: str | None = None,
) -> JSONResponse:
    """Return the ``application/problem+json`` response for a catalogued message.

    The text, the hint and the title follow the ``Accept-Language`` of ``request``.

    Parameters
    ----------
    request : Request
        The failed request.
    code : str
        Registry code.
    message_id : str
        ID of the message in the catalogue.
    details : Mapping[str, Any]
        ``details`` of the problem; they also fill the fields of the message.
    errors : Iterable[Mapping[str, str]], optional
        Invalid values of the request.
    headers : Mapping[str, str] or None, optional
        Further headers, e.g. ``Allow``.
    command : str or None, optional
        The command that failed; the command of the route ``request`` matched when
        omitted (``command_of``).
    """
    lang = language_of(request.headers.get("accept-language"))
    message = MESSAGES[message_id]
    hint = message.hint(lang)
    body = problem_body(
        code,
        detail=render(message.text(lang), details),
        instance=request.url.path,
        lang=lang,
        hint=None if hint is None else render(hint, details),
        details=details,
        errors=errors,
        command=command or command_of(request),
    )
    return JSONResponse(
        body,
        status_code=BY_CODE[code].http_status or 500,
        media_type=PROBLEM_MEDIA_TYPE,
        headers={"Content-Language": lang, **(headers or {})},
    )


def _busy(error: BaseException | None) -> StoreUnavailableError | None:
    """Return the error of a request the database had no time for, None for another.

    A command wraps what it did not expect in an ``InternalError``, and SQLAlchemy the
    driver's error, so the causes are read too.
    """
    while error is not None:
        if isinstance(error, PoolTimeoutError):
            return StoreUnavailableError(
                "no_free_connection",
                reason="no_free_connection",
                retry_after_s=BUSY_RETRY_AFTER_S,
            )
        if isinstance(error, QueryCanceled):
            return StoreUnavailableError(
                "query_timeout",
                reason="query_timeout",
                retry_after_s=BUSY_RETRY_AFTER_S,
            )
        error = error.__cause__
    return None


async def _raised_error(request: Request, error: Exception) -> JSONResponse:
    """Answer an error of the project or of the database.

    A query over its time limit and a wait in vain for a connection pass by themselves:
    the client learns when to ask again, and the log gets a line without a traceback.
    A failed job's result does not come here and keeps the error of its command.
    """
    busy = _busy(error)
    if busy is not None:
        logger.warning("%s on %s", busy.message_id, request.url.path)
        return problem_response(
            request,
            busy.code,
            message_id=busy.message_id,
            details=busy.details,
            headers={
                "Retry-After": str(BUSY_RETRY_AFTER_S),
                "Cache-Control": "no-store",
            },
        )
    if isinstance(error, HydrografError):
        return hydrograf_problem(request, error)
    raise error


def hydrograf_problem(
    request: Request, error: HydrografError, *, command: str | None = None
) -> JSONResponse:
    """Return the problem response of ``error`` in the language of ``request``.

    Parameters
    ----------
    request : Request
        The request that answers it (the language, the path).
    error : HydrografError
        The error.
    command : str or None, optional
        The command that raised it, when not that of the route of ``request``.
    """
    if error.http_status >= 500:
        logger.error("%s: %s", error.code, error.message, exc_info=error)
    return problem_response(
        request,
        error.code,
        message_id=error.message_id,
        details=error.details,
        command=command,
    )


# Polish ``errors[].message`` by the type of pydantic's error; ``{name}`` fields come
# from the context of the error. English keeps pydantic's own message, and so does a
# type that is not listed here.
_VALUE_MESSAGES_PL: Final = {
    "missing": "Brak wymaganej wartości.",
    "greater_than": "Wartość musi być większa od {gt}.",
    "greater_than_equal": "Wartość nie może być mniejsza niż {ge}.",
    "less_than": "Wartość musi być mniejsza od {lt}.",
    "less_than_equal": "Wartość nie może być większa niż {le}.",
    "multiple_of": "Wartość musi być wielokrotnością {multiple_of}.",
    "finite_number": "Wartość musi być skończoną liczbą.",
    "float_parsing": "Wartość musi być liczbą.",
    "float_type": "Wartość musi być liczbą.",
    "int_parsing": "Wartość musi być liczbą całkowitą.",
    "int_type": "Wartość musi być liczbą całkowitą.",
    "int_from_float": "Wartość musi być liczbą całkowitą.",
    "bool_parsing": "Wartość musi być logiczna (true albo false).",
    "bool_type": "Wartość musi być logiczna (true albo false).",
    "string_type": "Wartość musi być tekstem.",
    "string_too_short": "Tekst jest za krótki (minimum: {min_length}).",
    "string_too_long": "Tekst jest za długi (maksimum: {max_length}).",
    "string_pattern_mismatch": "Niedozwolona wartość.",
    "literal_error": "Dozwolone wartości: {expected}.",
    "enum": "Dozwolone wartości: {expected}.",
    "too_short": "Za mało elementów (minimum: {min_length}).",
    "too_long": "Za dużo elementów (maksimum: {max_length}).",
    "list_type": "Wartość musi być listą.",
    "dict_type": "Wartość musi być obiektem.",
    "model_type": "Wartość musi być obiektem.",
    "model_attributes_type": "Wartość musi być obiektem.",
    "json_invalid": "Nieprawidłowy JSON.",
    "extra_forbidden": "Nieznane pole.",
}
# Pydantic's prefixes of the messages of the project's own validators, which are Polish.
_VALIDATOR_PREFIXES: Final = ("Value error, ", "Assertion failed, ")


def _polish_context(key: str, value: object) -> object:
    """Return a context value of a pydantic error as a Polish text shows it."""
    if isinstance(value, bool):
        return value
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    if isinstance(value, int | float):
        return str(value).replace(".", ",")
    if key == "expected" and isinstance(value, str):
        return value.replace(" or ", " lub ")
    return value


def value_message(item: Mapping[str, Any], lang: Language) -> str:
    """Return the message of one invalid value of a request in ``lang``.

    Parameters
    ----------
    item : Mapping[str, Any]
        One error of ``RequestValidationError.errors()``: ``type``, ``msg``, ``ctx``.
    lang : {"en", "pl"}
        Language of the response.

    Returns
    -------
    str
        Pydantic's message in English. In Polish the text of the error type with the
        limits of its context (``0,8``), the text of a project validator without
        pydantic's prefix (it is Polish already), or pydantic's message for a type
        without a Polish text.
    """
    message = str(item["msg"])
    if lang != "pl":
        return message
    for prefix in _VALIDATOR_PREFIXES:
        if message.startswith(prefix):
            return message.removeprefix(prefix)
    template = _VALUE_MESSAGES_PL.get(str(item["type"]))
    if template is None:
        return message
    context = item.get("ctx") or {}
    return render(
        template, {key: _polish_context(key, value) for key, value in context.items()}
    )


async def _validation_error(
    request: Request, error: RequestValidationError
) -> JSONResponse:
    lang = language_of(request.headers.get("accept-language"))
    errors = [
        {
            "pointer": pointer_of(item["loc"]),
            "type": str(item["type"]),
            "message": value_message(item, lang),
        }
        for item in error.errors()
    ]
    details = {
        "reason": "invalid_request",
        "fields": sorted({item["pointer"] for item in errors}),
    }
    return problem_response(
        request,
        "validation_error",
        message_id="invalid_request",
        details=details,
        errors=errors,
    )


async def _http_error(request: Request, error: StarletteHTTPException) -> JSONResponse:
    status = error.status_code
    headers = {
        key.lower(): value
        for key, value in (error.headers or {}).items()
        if key.lower() in ("allow", "retry-after")
    }
    if status == 404:
        return problem_response(
            request,
            "not_found",
            message_id="route_not_found",
            details={"reason": "route_not_found", "path": request.url.path},
            headers=headers,
        )
    if status == 405:
        return problem_response(
            request,
            "method_not_allowed",
            message_id="method_not_supported",
            details={
                "reason": "method_not_supported",
                "method": request.method,
                "path": request.url.path,
                "allowed": [
                    m.strip() for m in headers.get("allow", "").split(",") if m
                ],
            },
            headers=headers,
        )
    code = _HTTP_CODES.get(
        status, "validation_error" if status < 500 else "internal_error"
    )
    return problem_response(
        request,
        code,
        message_id="http_error",
        details={"reason": "http_error", "status": status},
        headers=headers,
    )


async def _internal_error(request: Request, error: Exception) -> JSONResponse:
    logger.error(
        "Unhandled %s on %s", type(error).__name__, request.url.path, exc_info=error
    )
    return problem_response(
        request,
        "internal_error",
        message_id="internal_error",
        details={"reason": "unexpected_exception"},
    )


def install_error_handlers(app: FastAPI) -> None:
    """Answer every failure of a request with a problem (see the module)."""
    for raised in (HydrografError, OperationalError, PoolTimeoutError, QueryCanceled):
        app.exception_handler(raised)(_raised_error)
    app.exception_handler(RequestValidationError)(_validation_error)
    app.exception_handler(StarletteHTTPException)(_http_error)
    app.exception_handler(Exception)(_internal_error)


# ---- OpenAPI -------------------------------------------------------------------------

# The scheme of a client's key (AGI-6.13), and the refusal of Tuga's layer without one
CLIENT_KEY: Final = "ClientKey"
_CLIENT_REFUSAL: Final = "ClientRefusal"

# The example of a problem in the document: (code, message ID, details)
Example = tuple[str, str, dict[str, Any]]
# One example per documented status
_EXAMPLES: Final[dict[int, Example]] = {
    400: (
        "validation_error",
        "invalid_request",
        {"reason": "invalid_request", "fields": ["/body/latitude"]},
    ),
    403: (
        "forbidden",
        "path_outside_project",
        {"reason": "path_outside_project"},
    ),
    404: (
        "not_found",
        "no_catchment_at_point",
        {"reason": "no_catchment_at_point"},
    ),
    405: (
        "method_not_allowed",
        "method_not_supported",
        {
            "reason": "method_not_supported",
            "method": "GET",
            "path": "/api/v1/example",
            "allowed": ["POST"],
        },
    ),
    409: ("conflict", "bootstrap_running", {"reason": "bootstrap_running"}),
    422: (
        "unsupported",
        "catchment_too_large",
        {"reason": "catchment_too_large", "area_km2": 312.4, "limit_km2": 250},
    ),
    429: (
        "rate_limited",
        "request_limit",
        {"reason": "request_limit", "retry_after_s": 12, "limit": 300, "window_s": 60},
    ),
    500: ("internal_error", "internal_error", {"reason": "unexpected_exception"}),
    503: (
        "store_unavailable",
        "catchment_graph_unavailable",
        {"reason": "catchment_graph_unavailable"},
    ),
}
# Statuses that two codes share get a description of their own.
_DESCRIPTIONS: Final = {
    422: "Unsupported request (`unsupported`) or no result (`calculation_error`)"
}
# The example of each code a command's route answers (api.catalog); a long command's
# `conflict` is its refusal to run outside a job, named in `command_responses`
_CODE_EXAMPLES: Final[dict[str, Example]] = {
    "validation_error": _EXAMPLES[400],
    "not_found": _EXAMPLES[404],
    "no_data": (
        "no_data",
        "no_elevation_data",
        {"reason": "no_elevation_data"},
    ),
    "unsupported": _EXAMPLES[422],
    "calculation_error": (
        "calculation_error",
        "boundary_build_failed",
        {"reason": "boundary_build_failed"},
    ),
    "store_unavailable": _EXAMPLES[503],
    "rate_limited": _EXAMPLES[429],
    "internal_error": _EXAMPLES[500],
}


def problem_responses(*problems: int | Example) -> dict[int | str, dict[str, Any]]:
    """Return the OpenAPI ``responses`` that document problems of a route.

    Parameters
    ----------
    *problems : int or Example
        An HTTP status a route answers with a problem, e.g. ``404``, documented with
        its example in ``_EXAMPLES``; or the problem of the route itself, ``(code,
        message ID, details)``, documented under the status of its code.
    """
    responses: dict[int | str, dict[str, Any]] = {}
    for problem in problems:
        if isinstance(problem, int):
            code, message_id, details = _EXAMPLES[problem]
            description = _DESCRIPTIONS.get(problem, BY_CODE[code].title)
        else:
            code, message_id, details = problem
            description = BY_CODE[code].title
        status = BY_CODE[code].http_status
        if status is None:
            raise ValueError(f"{code!r} is not a registry code with an HTTP status")
        hint_en = MESSAGES[message_id].hint_en
        example = problem_body(
            code,
            detail=render(MESSAGES[message_id].text("en"), details),
            instance="/api/v1/example",
            hint=None if hint_en is None else render(hint_en, details),
            details=details,
        )
        responses[status] = {
            "description": description,
            "content": {
                PROBLEM_MEDIA_TYPE: {
                    "schema": {"$ref": "#/components/schemas/Problem"},
                    "example": example,
                }
            },
        }
    return responses


def command_responses(
    command: str, codes: Iterable[str]
) -> dict[int | str, dict[str, Any]]:
    """Return the OpenAPI ``responses`` of the registry codes a command answers.

    One response per HTTP status, with the example of its first code; a status that
    several codes share names each of them. ``conflict`` is the refusal of the long
    command ``command`` to run outside a job (``run_as_job``).
    """
    examples = {
        **_CODE_EXAMPLES,
        "conflict": (
            "conflict",
            "run_as_job",
            {"reason": "run_as_job", "command": command},
        ),
    }
    by_status: dict[int, list[str]] = {}
    for code in codes:
        status = BY_CODE[code].http_status
        if status is None:
            raise ValueError(f"{code!r} is not a registry code with an HTTP status")
        by_status.setdefault(status, []).append(code)
    responses: dict[int | str, dict[str, Any]] = {}
    for status, shared in sorted(by_status.items()):
        response = problem_responses(examples[shared[0]])[status]
        if len(shared) > 1:
            response["description"] = " or ".join(
                f"{BY_CODE[code].title} (`{code}`)" for code in shared
            )
        responses[status] = response
    return responses


def operation_id(route: APIRoute) -> str:
    """Name an operation after its route function, e.g. ``start_job``.

    A command's route is named by the catalog (``hydrograf_<group>_<verb>``).
    """
    return route.name


def install_openapi(app: FastAPI) -> None:
    """Make the app's OpenAPI document the API's (AGI-6.2).

    The paths become relative to ``API_BASE`` (a route outside it is no part of the
    API and left out), ``servers`` names the base relative to the document, and the
    problems are documented.
    """
    build = app.openapi

    def document() -> dict[str, Any]:
        if app.openapi_schema is None:
            schema = build()
            schema["paths"] = {
                path.removeprefix(API_BASE): item
                for path, item in schema.get("paths", {}).items()
                if path.startswith(f"{API_BASE}/")
            }
            schema["servers"] = SERVERS
            _document_problems(schema)
            _document_client_key(schema)
        return app.openapi_schema or {}

    app.openapi = document  # type: ignore[method-assign]


def _document_client_key(schema: dict[str, Any]) -> None:
    """Add the clients' key to every operation, as what some servers ask (AGI-6.13)."""
    components = schema["components"]
    components.setdefault("securitySchemes", {})[CLIENT_KEY] = {
        "type": "http",
        "scheme": "bearer",
        "description": "The key of a front or a calling tool, on a server with a file "
        "of its clients' keys; another server asks for none",
    }
    components["responses"] = {
        _CLIENT_REFUSAL: {
            "description": "Unauthorized: a server with a file of its clients' keys "
            "got none (`front_key_missing`) or one it does not know "
            "(`front_key_invalid`)",
            "content": {
                PROBLEM_MEDIA_TYPE: {
                    "schema": {"$ref": "#/components/schemas/Problem"},
                    "example": problem_body(
                        "unauthorized",
                        detail="The request carries no client key",
                        instance="/api/v1/example",
                        hint="Send the client's key as Authorization: Bearer <key>.",
                        details={"reason": "front_key_missing"},
                    ),
                }
            },
        }
    }
    refusal = {"$ref": f"#/components/responses/{_CLIENT_REFUSAL}"}
    for operations in schema["paths"].values():
        for operation in operations.values():
            operation["security"] = [{}, {CLIENT_KEY: []}]
            operation["responses"]["401"] = refusal


def _document_problems(schema: dict[str, Any]) -> None:
    """Add the problem schema and the problem responses to an OpenAPI document.

    FastAPI's 422 and its validation schemas are replaced by the 400 ``Problem`` that
    the API sends, and every operation documents ``500`` and the ``429`` of the
    request limit (``api/traffic.py``).
    """
    schemas: dict[str, Any] = schema.setdefault("components", {}).setdefault(
        "schemas", {}
    )
    schemas.pop("HTTPValidationError", None)
    schemas.pop("ValidationError", None)
    definitions = Problem.model_json_schema(ref_template="#/components/schemas/{model}")
    schemas.update(definitions.pop("$defs", {}))
    schemas["Problem"] = definitions
    for operations in schema.get("paths", {}).values():
        for operation in operations.values():
            responses: dict[str, Any] = operation.setdefault("responses", {})
            default = responses.get("422")
            if default is not None and default.get("description") == "Validation Error":
                del responses["422"]
            if operation.get("requestBody") or operation.get("parameters"):
                responses.setdefault("400", problem_responses(400)[400])
            responses.setdefault("429", problem_responses(429)[429])
            responses.setdefault("500", problem_responses(500)[500])
