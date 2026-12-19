"""FastAPI dependency providers (W5-owned)."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Request

from app.services.container import Services
from app.services.workflow import Workflow
from app.store.repository import Repository


def get_services(request: Request) -> Services:
    return request.app.state.services


def get_repository(request: Request) -> Iterator[Repository]:
    database = request.app.state.services.database
    connection = database.connect()
    try:
        yield Repository(connection)
    finally:
        connection.close()


ServicesDep = Annotated[Services, Depends(get_services)]
RepositoryDep = Annotated[Repository, Depends(get_repository)]


def get_workflow(repository: RepositoryDep, services: ServicesDep) -> Workflow:
    return Workflow(
        repository,
        engine_runtime=services.engine_runtime,
        provider_runtime=services.provider_runtime,
        settings=services.settings,
    )


WorkflowDep = Annotated[Workflow, Depends(get_workflow)]
