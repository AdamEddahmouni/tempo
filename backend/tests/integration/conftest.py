"""W8 cross-workstream fixtures: the real integrated engine behind the real API.

Every fixture pins ``llm_provider="mock"`` and the ``integrated`` engine, so a
developer's ADAPTION_API_KEY can never turn a test run into paid inference.
Data comes only from the public W3 showcase/dev corpora; W4's sealed held-out
corpus is never read.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.integration.showcase import ShowcaseSeed, seed_showcase
from app.main import create_app
from app.settings import ENGINE_INTEGRATED, Settings
from app.store.database import Database
from app.store.repository import Repository

PROJECT_ROOT = Path(__file__).resolve().parents[3]
SHOWCASE = PROJECT_ROOT / "data" / "eval" / "seeds" / "showcase"
DEV_BUNDLES = PROJECT_ROOT / "data" / "eval" / "seeds" / "dev" / "bundles"


@pytest.fixture
def settings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Settings:
    monkeypatch.delenv("ADAPTION_API_KEY", raising=False)
    base = Settings.from_env()
    return replace(
        base,
        db_path=tmp_path / "w8.db",
        environment="test",
        engine=ENGINE_INTEGRATED,
        llm_provider="mock",
    )


@pytest.fixture
def showcase(settings: Settings) -> ShowcaseSeed:
    database = Database(settings.db_path, busy_timeout_ms=settings.busy_timeout_ms)
    database.initialize()
    with database.transaction() as connection:
        return seed_showcase(Repository(connection), SHOWCASE)


@pytest.fixture
def client(showcase: ShowcaseSeed, settings: Settings):
    with TestClient(create_app(settings)) as test_client:
        yield test_client
