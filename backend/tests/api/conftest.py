"""Shared W5 test fixtures: isolated temporary databases, seeded clients."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.domain.base import JsonValue
from app.domain.context import (
    Brand,
    Creator,
    Deal,
    DealBundle,
    DealStage,
    DealStatus,
    DealTerms,
    Event,
    EventKind,
    PartyRole,
)
from app.main import create_app
from app.services.engine import EngineRuntime, ProviderRuntime
from app.services.seeding import CORE_FIXTURES, seed_fixture_file
from app.settings import Settings
from app.store.database import Database
from app.store.repository import Repository

FIXED_TIME = datetime.fromisoformat("2026-12-18T12:00:00-05:00")


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    base = Settings.from_env()
    return replace(base, db_path=tmp_path / "adi.db", environment="test")


@pytest.fixture
def database(settings: Settings) -> Database:
    db = Database(settings.db_path, busy_timeout_ms=settings.busy_timeout_ms)
    db.initialize()
    return db


@pytest.fixture
def seeded_database(database: Database) -> Database:
    with database.transaction() as connection:
        repository = Repository(connection)
        for name in CORE_FIXTURES:
            seed_fixture_file(repository, Path(name))
    return database


@pytest.fixture
def repository(database: Database):
    with database.connection() as connection:
        yield Repository(connection)


@pytest.fixture
def client(settings: Settings):
    with TestClient(create_app(settings)) as test_client:
        yield test_client


@pytest.fixture
def seeded_client(seeded_database: Database, settings: Settings):
    with TestClient(create_app(settings)) as test_client:
        yield test_client


def make_event(
    deal_id: str,
    index: int,
    text: str,
    *,
    occurred_at: datetime = FIXED_TIME,
    kind: EventKind = EventKind.EMAIL_INBOUND,
    actor: PartyRole = PartyRole.BRAND,
    offset_minutes: int | None = None,
) -> Event:
    from datetime import timedelta

    moment = occurred_at + timedelta(
        minutes=offset_minutes if offset_minutes is not None else index * 30
    )
    return Event(
        id=f"evt_{deal_id}_{index:03d}",
        deal_id=deal_id,
        occurred_at=moment,
        kind=kind,
        source=f"test:{actor.value}",
        actor=actor,
        raw_text=text,
        metadata={},
    )


@pytest.fixture
def event_factory():
    return make_event


@pytest.fixture
def make_deal():
    def factory(
        deal_id: str,
        events: list[Event],
        *,
        creator_preferences: dict[str, JsonValue] | None = None,
        rate_floor_cents: int | None = 400_000,
        status: DealStatus = DealStatus.STALLED,
        value_cents: int | None = 400_000,
    ) -> DealBundle:
        creator = Creator(
            id=f"creator_{deal_id}",
            name=f"Creator {deal_id}",
            audience=[],
            rate_floor_cents=rate_floor_cents,
            stated_preferences=creator_preferences or {},
        )
        brand = Brand(id=f"brand_{deal_id}", name=f"Brand {deal_id}")
        deal = Deal(
            id=deal_id,
            creator_id=creator.id,
            brand_id=brand.id,
            title=f"Test deal {deal_id}",
            stage=DealStage.NEGOTIATION,
            status=status,
            value_cents=value_cents,
            terms=DealTerms(),
            opened_at=events[0].occurred_at,
            updated_at=events[-1].occurred_at,
        )
        return DealBundle(creator=creator, brand=brand, deal=deal, events=events)

    return factory


@pytest.fixture
def persist_bundle(database: Database):
    def factory(bundle: DealBundle) -> None:
        with database.transaction() as connection:
            repository = Repository(connection)
            repository.upsert_creator(bundle.creator)
            repository.upsert_brand(bundle.brand)
            repository.upsert_deal(bundle.deal)
            for event in bundle.events:
                repository.insert_event(event)

    return factory


@pytest.fixture
def make_client(settings: Settings):
    def factory(
        *,
        engine_runtime: EngineRuntime | None = None,
        provider_runtime: ProviderRuntime | None = None,
    ) -> TestClient:
        application = create_app(
            settings,
            engine_runtime=engine_runtime,
            provider_runtime=provider_runtime,
        )
        return TestClient(application, raise_server_exceptions=False)

    return factory
