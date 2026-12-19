"""Application service container (W5-owned)."""

from __future__ import annotations

from dataclasses import dataclass

from app.services.engine import EngineRuntime, ProviderRuntime
from app.settings import Settings
from app.store.database import Database


@dataclass(frozen=True)
class Services:
    settings: Settings
    database: Database
    engine_runtime: EngineRuntime
    provider_runtime: ProviderRuntime
