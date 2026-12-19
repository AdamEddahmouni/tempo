"""Consistent error envelope for every API failure (W5-owned).

Every error is returned as the W0 ``ErrorResponse`` contract:
``{"code": ..., "message": ..., "details": {...}}``.  Internal exception text and
secrets are never exposed; details carry only structured, safe fields.
"""

from __future__ import annotations

import logging
import sqlite3
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.contracts import ErrorResponse
from app.domain.base import JsonValue
from app.services.workflow import WorkflowError
from app.store.repository import ConflictError, DuplicateError, NotFoundError, RepositoryError

logger = logging.getLogger("adi.errors")

_STATUS_CODES = {
    400: "bad_request",
    401: "unauthorized",
    403: "forbidden",
    404: "not_found",
    405: "method_not_allowed",
    409: "conflict",
    413: "payload_too_large",
    415: "unsupported_media_type",
    422: "validation_error",
    429: "too_many_requests",
    500: "internal_error",
    502: "bad_gateway",
    503: "service_unavailable",
}


class ApiError(Exception):
    """A route-level error rendered through the standard envelope."""

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        details: dict[str, JsonValue] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details or {}


def _envelope(
    code: str, message: str, details: dict[str, JsonValue] | None = None
) -> dict[str, Any]:
    return ErrorResponse(code=code, message=message, details=details or {}).model_dump(mode="json")


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(WorkflowError)
    async def workflow_error(_request: Request, exc: WorkflowError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=_envelope(exc.code, exc.message, exc.details),
        )

    @app.exception_handler(ApiError)
    async def api_error(_request: Request, exc: ApiError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=_envelope(exc.code, exc.message, exc.details),
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
        errors = [
            {
                "loc": [str(part) for part in error.get("loc", ())],
                "msg": str(error.get("msg", "invalid value")),
                "type": str(error.get("type", "value_error")),
            }
            for error in exc.errors()
        ]
        return JSONResponse(
            status_code=422,
            content=_envelope(
                "validation_error",
                "The request payload did not match the contract.",
                {"errors": errors},
            ),
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_error(_request: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = _STATUS_CODES.get(exc.status_code, "http_error")
        message = str(exc.detail) if exc.detail else code.replace("_", " ").capitalize()
        return JSONResponse(
            status_code=exc.status_code,
            content=_envelope(code, message),
            headers=getattr(exc, "headers", None),
        )

    @app.exception_handler(sqlite3.IntegrityError)
    async def integrity_error(request: Request, exc: sqlite3.IntegrityError) -> JSONResponse:
        logger.warning(
            "database constraint failure request_id=%s reason=%s",
            getattr(request.state, "request_id", "-"),
            exc.__class__.__name__,
        )
        return JSONResponse(
            status_code=409,
            content=_envelope(
                "database_constraint",
                "The write violated a database constraint (duplicate id or invalid reference).",
            ),
        )

    @app.exception_handler(sqlite3.Error)
    async def database_error(request: Request, exc: sqlite3.Error) -> JSONResponse:
        logger.error(
            "database failure request_id=%s reason=%s",
            getattr(request.state, "request_id", "-"),
            exc.__class__.__name__,
        )
        return JSONResponse(
            status_code=500,
            content=_envelope(
                "database_error",
                "The database could not complete the operation. This is an operational "
                "failure, not a diagnosis.",
            ),
        )

    @app.exception_handler(RepositoryError)
    async def repository_error(_request: Request, exc: RepositoryError) -> JSONResponse:
        if isinstance(exc, (DuplicateError, ConflictError)):
            return JSONResponse(status_code=409, content=_envelope("conflict", str(exc)))
        if isinstance(exc, NotFoundError):
            return JSONResponse(status_code=404, content=_envelope("not_found", str(exc)))
        return JSONResponse(status_code=500, content=_envelope("repository_error", str(exc)))

    @app.exception_handler(Exception)
    async def unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        logger.exception(
            "unhandled error request_id=%s",
            getattr(request.state, "request_id", "-"),
        )
        return JSONResponse(
            status_code=500,
            content=_envelope("internal_error", "An unexpected internal error occurred."),
        )
