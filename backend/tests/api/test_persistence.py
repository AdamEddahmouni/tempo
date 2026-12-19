"""Persistence tests: schema lifecycle, transactions, foreign keys, history."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone

import pytest
from pydantic import ValidationError

from app.canonical import canonical_json, resolved_state_hash
from app.domain.context import DealBundle, DealState, Event
from app.domain.intelligence import Decision
from app.services.seeding import load_fixture
from app.store.database import (
    Database,
    IncompatibleSchemaError,
    UnsafeOperationError,
)
from app.store.repository import DuplicateError, Repository

BUNDLE = DealBundle.model_validate(load_fixture("deal_usage_rights_stall.json"))
STATE = DealState.model_validate(load_fixture("deal_state_usage_rights.json"))
DECISION = Decision.model_validate(load_fixture("decision_usage_rights.json"))


def seed_bundle(repository: Repository) -> None:
    repository.upsert_creator(BUNDLE.creator)
    repository.upsert_brand(BUNDLE.brand)
    repository.upsert_deal(BUNDLE.deal)
    for event in BUNDLE.events:
        repository.insert_event(event)


def test_initialize_is_idempotent_and_adds_w5_tables(database: Database) -> None:
    database.initialize()
    assert database.schema_version() == 1
    report = database.integrity_check()
    assert report["ok"] is True
    assert {"state_revisions", "decision_diffs", "idempotency_keys"} <= set(report["tables"])


def test_every_connection_enables_foreign_keys(database: Database) -> None:
    with database.connection() as connection:
        assert connection.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    with database.transaction() as connection:
        assert connection.execute("PRAGMA foreign_keys").fetchone()[0] == 1


def test_foreign_key_violation_is_rejected(database: Database) -> None:
    with pytest.raises(sqlite3.IntegrityError), database.transaction() as connection:
        connection.execute(
            "INSERT INTO events (id, deal_id, occurred_at, kind, source, raw_text) "
            "VALUES ('evt_bad', 'deal_missing', '2026-12-18T00:00:00+00:00', "
            "'email_inbound', 'test', 'hello')"
        )


def test_transaction_rolls_back_on_failure(database: Database) -> None:
    with pytest.raises(RuntimeError), database.transaction() as connection:
        Repository(connection).upsert_creator(BUNDLE.creator)
        raise RuntimeError("boom")
    with database.connection() as connection:
        assert Repository(connection).get_creator(BUNDLE.creator.id) is None


def test_duplicate_event_identifier_is_rejected(database: Database) -> None:
    with database.transaction() as connection:
        repository = Repository(connection)
        repository.upsert_creator(BUNDLE.creator)
        repository.upsert_brand(BUNDLE.brand)
        repository.upsert_deal(BUNDLE.deal)
        repository.insert_event(BUNDLE.events[0])
        with pytest.raises(DuplicateError):
            repository.insert_event(BUNDLE.events[0])


def test_repository_round_trip_and_reopening(database: Database) -> None:
    with database.transaction() as connection:
        repository = Repository(connection)
        seed_bundle(repository)
        repository.upsert_claim(STATE.claims[0])
    reopened = Database(database.path)
    reopened.initialize()
    with reopened.connection() as connection:
        repository = Repository(connection)
        deal = repository.get_deal(BUNDLE.deal.id)
        assert deal == BUNDLE.deal
        events = repository.list_events(BUNDLE.deal.id)
        assert [event.id for event in events] == [event.id for event in BUNDLE.events]
        claim = repository.list_claims(BUNDLE.deal.id)[0]
        assert claim.party is not None
        assert claim.evidence


def test_parameterized_sql_treats_input_as_data(database: Database) -> None:
    hostile = "x'); DROP TABLE deals; --"
    event = Event(
        id="evt_hostile",
        deal_id=BUNDLE.deal.id,
        occurred_at=BUNDLE.events[0].occurred_at,
        kind=BUNDLE.events[0].kind,
        source="test:hostile",
        raw_text=hostile,
    )
    with database.transaction() as connection:
        repository = Repository(connection)
        seed_bundle(repository)
        repository.insert_event(event)
    with database.connection() as connection:
        repository = Repository(connection)
        assert repository.get_deal(BUNDLE.deal.id) is not None
        assert repository.get_event("evt_hostile").raw_text == hostile


def test_state_revisions_preserve_history(database: Database) -> None:
    with database.transaction() as connection:
        repository = Repository(connection)
        seed_bundle(repository)
        first = repository.insert_state_revision(deal_id=STATE.deal_id, state=STATE, trigger="seed")
        changed = STATE.model_copy(update={"value_cents": 999})
        second = repository.insert_state_revision(
            deal_id=STATE.deal_id, state=changed, trigger="event"
        )
    with database.connection() as connection:
        repository = Repository(connection)
        revisions = repository.list_state_revisions(STATE.deal_id)
        assert [item.revision_no for item in revisions] == [1, 2]
        assert revisions[0].state.value_cents == STATE.value_cents
        assert revisions[1].state.value_cents == 999
        assert repository.get_state_revision(first) is not None
        assert repository.get_state_revision(second).revision_no == 2
        latest = repository.latest_state_revision(STATE.deal_id)
        assert latest.revision_no == 2


def test_decisions_are_immutable_history(database: Database) -> None:
    later = DECISION.model_copy(
        update={
            "id": "dec_demo_002",
            "created_at": DECISION.created_at + timedelta(minutes=5),
        }
    )
    with database.transaction() as connection:
        repository = Repository(connection)
        seed_bundle(repository)
        repository.insert_decision(DECISION)
        repository.insert_decision(later)
    with database.connection() as connection:
        repository = Repository(connection)
        assert repository.get_decision(DECISION.id) == DECISION
        assert repository.latest_decision(DECISION.deal_id).id == "dec_demo_002"
        history = repository.list_decisions(DECISION.deal_id)
        assert [item.id for item in history] == ["dec_demo_001", "dec_demo_002"]


def test_duplicate_decision_identifier_is_rejected(database: Database) -> None:
    with database.transaction() as connection:
        repository = Repository(connection)
        seed_bundle(repository)
        repository.insert_decision(DECISION)
        with pytest.raises(DuplicateError):
            repository.insert_decision(DECISION)


def test_incompatible_schema_version_is_refused(database: Database) -> None:
    with database.transaction() as connection:
        connection.execute("UPDATE schema_meta SET value = '99' WHERE key = 'schema_version'")
    with pytest.raises(IncompatibleSchemaError, match="version 99"):
        database.initialize()
    with database.connection() as connection:
        version = connection.execute(
            "SELECT value FROM schema_meta WHERE key = 'schema_version'"
        ).fetchone()[0]
    assert version == "99"


def test_demo_reset_refuses_an_unmarked_database(database: Database) -> None:
    assert database.is_demo_database() is False
    with pytest.raises(UnsafeOperationError):
        database.reset_demo_database(confirmed=True)
    with pytest.raises(UnsafeOperationError):
        database.reset_demo_database(confirmed=False)
    assert database.path.exists()


def test_demo_reset_deletes_only_a_marked_demo_database(database: Database) -> None:
    database.mark_as_demo()
    assert database.is_demo_database() is True
    database.reset_demo_database(confirmed=True)
    assert not database.path.exists()


def test_canonical_serialization_is_stable() -> None:
    value = {"b": 1, "a": [True, None, "é"], "c": {"z": 2, "y": 3}}
    assert canonical_json(value) == '{"a":[true,null,"é"],"b":1,"c":{"y":3,"z":2}}'
    assert canonical_json(value) == canonical_json(value)


def test_state_hash_fallback_ignores_volatile_fields() -> None:
    first = STATE.model_copy(update={"reconstructed_at": datetime(2026, 1, 1, tzinfo=timezone.utc)})
    second = STATE.model_copy(
        update={"reconstructed_at": datetime(2027, 1, 1, tzinfo=timezone.utc)}
    )
    assert resolved_state_hash(first) == resolved_state_hash(second)


def test_json_columns_reject_malformed_payload_on_read(database: Database) -> None:
    with database.transaction() as connection:
        repository = Repository(connection)
        seed_bundle(repository)
        connection.execute(
            "UPDATE deals SET terms_json = 'not json' WHERE id = ?", (BUNDLE.deal.id,)
        )
    with database.connection() as connection, pytest.raises(json.JSONDecodeError):
        Repository(connection).get_deal(BUNDLE.deal.id)


def test_decision_ordering_uses_subsecond_time_not_id(database: Database) -> None:
    base = DECISION.created_at.replace(microsecond=100_000)
    earlier = DECISION.model_copy(update={"id": "dec_z", "created_at": base})
    later = DECISION.model_copy(
        update={"id": "dec_a", "created_at": base.replace(microsecond=200_000)}
    )
    with database.transaction() as connection:
        repository = Repository(connection)
        seed_bundle(repository)
        repository.insert_decision(earlier)
        repository.insert_decision(later)
    with database.connection() as connection:
        repository = Repository(connection)
        assert repository.latest_decision(DECISION.deal_id).id == "dec_a"
        assert [item.id for item in repository.list_decisions(DECISION.deal_id)] == [
            "dec_z",
            "dec_a",
        ]


def test_event_ordering_uses_instant_across_timezone_offsets(database: Database) -> None:
    first = BUNDLE.events[0].model_copy(
        update={"id": "evt_utc", "occurred_at": datetime.fromisoformat("2026-12-18T10:00:00+00:00")}
    )
    second = BUNDLE.events[0].model_copy(
        update={
            "id": "evt_eastern",
            "occurred_at": datetime.fromisoformat("2026-12-18T09:00:00-05:00"),
        }
    )
    with database.transaction() as connection:
        repository = Repository(connection)
        seed_bundle(repository)
        repository.insert_event(second)
        repository.insert_event(first)
    with database.connection() as connection:
        ordered = Repository(connection).list_events(BUNDLE.deal.id)
    ids = [event.id for event in ordered]
    assert ids.index("evt_utc") < ids.index("evt_eastern")


def test_invalid_contract_payload_is_rejected_before_storage() -> None:
    with pytest.raises(ValidationError):
        Event.model_validate(
            {
                "id": "evt_x",
                "deal_id": "deal_001",
                "occurred_at": "2026-12-18T00:00:00",
                "kind": "email_inbound",
                "source": "x",
                "raw_text": "hello",
            }
        )
