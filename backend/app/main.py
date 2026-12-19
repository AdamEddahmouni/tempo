"""Canonical FastAPI application entry point (W5-owned).

Run locally from ``backend/``:

    uvicorn app.main:app --reload --port 8000

The app factory accepts injected settings, engine and provider runtimes so tests
and future workstreams can replace any component without changing routes.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.errors import install_error_handlers
from app.api.middleware import RequestContextMiddleware
from app.api.routes import router
from app.config import API_PREFIX, API_VERSION, PRODUCT_NAME
from app.services.container import Services
from app.services.engine import EngineRuntime, ProviderRuntime, build_engine, build_provider
from app.services.reader import DatabaseReader
from app.settings import Settings
from app.store.database import Database

logger = logging.getLogger("adi.startup")


def configure_logging(settings: Settings) -> None:
    logger_root = logging.getLogger("adi")
    if not logger_root.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
        logger_root.addHandler(handler)
        logger_root.propagate = False
    logger_root.setLevel(settings.log_level)


def create_app(
    settings: Settings | None = None,
    *,
    engine_runtime: EngineRuntime | None = None,
    provider_runtime: ProviderRuntime | None = None,
) -> FastAPI:
    active_settings = settings or Settings.from_env()
    configure_logging(active_settings)

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        database = Database(
            active_settings.db_path, busy_timeout_ms=active_settings.busy_timeout_ms
        )
        database.initialize()
        provider = provider_runtime or build_provider(active_settings)
        engine = engine_runtime or build_engine(active_settings, DatabaseReader(database), provider)
        application.state.services = Services(
            settings=active_settings,
            database=database,
            engine_runtime=engine,
            provider_runtime=provider,
        )
        logger.info(
            "engine=%s available=%s provider=%s mock_mode=%s database_schema=%s",
            engine.name,
            engine.available,
            provider.client.provider,
            provider.mock_mode,
            database.schema_version(),
        )
        yield

    application = FastAPI(
        title=PRODUCT_NAME,
        version=API_VERSION,
        description=(
            "Evidence-grounded deal recovery API. All outbound actions are simulated; "
            "no email, message or contract is ever sent. Internal evaluation results are "
            "never OVO Arena scores."
        ),
        docs_url="/docs" if active_settings.enable_docs else None,
        redoc_url=None,
        openapi_url="/openapi.json" if active_settings.enable_docs else None,
        lifespan=lifespan,
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=list(active_settings.cors_origins),
        allow_methods=["GET", "POST", "PUT", "OPTIONS"],
        allow_headers=["content-type", "idempotency-key", "x-request-id"],
        expose_headers=[
            "x-request-id",
            "x-total-count",
            "x-adi-decision-stale",
            "x-adi-latest-decision",
            "x-adi-replayed",
            "x-adi-reanalysis",
            "x-adi-engine-mode",
            "x-adi-eval-source",
            "x-adi-change-kind",
        ],
        allow_credentials=False,
    )
    application.add_middleware(
        RequestContextMiddleware, max_request_bytes=active_settings.max_request_bytes
    )
    install_error_handlers(application)
    application.include_router(router, prefix=API_PREFIX)
    return application


app = create_app()
