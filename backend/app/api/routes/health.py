"""Liveness and readiness (W5-owned operational surface)."""

from __future__ import annotations

import sqlite3
from typing import Literal

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, ConfigDict

router = APIRouter(tags=["system"])


class HealthResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["ok"]


class ReadyChecks(BaseModel):
    model_config = ConfigDict(extra="forbid")
    database: Literal["ok", "error"]
    schema_version: int | None = None
    foreign_keys: Literal["on", "off", "unknown"] = "unknown"


class ReadyResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["ready", "not_ready"]
    checks: ReadyChecks


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Liveness probe (does not touch the database)",
)
def health() -> HealthResponse:
    return HealthResponse(status="ok")


@router.get(
    "/ready",
    response_model=ReadyResponse,
    summary="Readiness probe (database reachable, schema version supported)",
)
def ready(response: Response, request: Request) -> ReadyResponse:
    database = request.app.state.services.database
    try:
        with database.connection() as connection:
            row = connection.execute(
                "SELECT value FROM schema_meta WHERE key = 'schema_version'"
            ).fetchone()
            foreign_keys = connection.execute("PRAGMA foreign_keys").fetchone()[0]
        version = int(row[0]) if row else None
        if version != 1 or not foreign_keys:
            raise ValueError("unsupported schema or foreign keys disabled")
        return ReadyResponse(
            status="ready",
            checks=ReadyChecks(database="ok", schema_version=version, foreign_keys="on"),
        )
    except (sqlite3.Error, ValueError, TypeError):
        response.status_code = 503
        return ReadyResponse(
            status="not_ready",
            checks=ReadyChecks(database="error", foreign_keys="unknown"),
        )
