"""SQLite repositories for the W5 application (owned by W5).

Every statement is parameterized.  Callers own connection and transaction
lifetime: ``Database.transaction()`` gives one connection for a unit of work,
and multi-record writes must run inside it so a failure rolls back cleanly.

JSON columns use the canonical serializer so persisted payloads round-trip
exactly and hashes stay stable across runs.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from app.canonical import canonical_json, resolved_state_hash
from app.domain.base import JsonValue
from app.domain.context import (
    Brand,
    Claim,
    Commitment,
    Creator,
    Deal,
    DealState,
    Dependency,
    Event,
    EvidenceRef,
    PlatformAudience,
)
from app.domain.eval import EvalReport
from app.domain.intelligence import (
    Decision,
    DecisionDiff,
    DecisionFeedback,
    DecisionStatus,
    Policy,
    PreferenceSnapshot,
)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def iso(value: datetime) -> str:
    return value.isoformat()


def _dump(value: Any) -> str:
    return canonical_json(value)


def _load(text: str) -> Any:
    return json.loads(text)


class RepositoryError(RuntimeError):
    """Base class for persistence errors raised by the repository."""


class NotFoundError(RepositoryError):
    """A referenced record does not exist."""


class DuplicateError(RepositoryError):
    """A unique identifier is already stored."""


class ConflictError(RepositoryError):
    """Stored data conflicts with the requested write."""


@dataclass(frozen=True)
class StateRevision:
    id: int
    deal_id: str
    revision_no: int
    state_hash: str
    state: DealState
    trigger: str
    event_id: str | None
    decision_id: str | None
    created_at: datetime


@dataclass(frozen=True)
class IdempotencyRecord:
    scope: str
    key: str
    request_hash: str
    resource_id: str | None
    response: dict[str, Any] | None
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True)
class ActionRecord:
    id: str
    deal_id: str
    decision_id: str
    type: str
    params: dict[str, Any]
    status: str
    created_at: datetime
    approved_at: datetime | None


class Repository:
    """All persistence operations for the API and scripts."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection

    @contextmanager
    def transaction(self) -> Iterator[Repository]:
        """Run a unit of work on this connection; rollback on any failure."""
        self.connection.execute("BEGIN IMMEDIATE")
        try:
            yield self
        except BaseException:
            self.connection.execute("ROLLBACK")
            raise
        else:
            self.connection.execute("COMMIT")

    # ------------------------------------------------------------------
    # metadata
    # ------------------------------------------------------------------

    def get_meta(self, key: str) -> str | None:
        row = self.connection.execute(
            "SELECT value FROM schema_meta WHERE key = ?", (key,)
        ).fetchone()
        return row[0] if row else None

    def set_meta(self, key: str, value: str) -> None:
        self.connection.execute(
            "INSERT INTO schema_meta (key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )

    # ------------------------------------------------------------------
    # creators, brands, deals
    # ------------------------------------------------------------------

    def upsert_creator(self, creator: Creator, *, created_at: datetime | None = None) -> None:
        self.connection.execute(
            """
            INSERT INTO creators (id, name, niche, rate_floor_cents, audience_json,
                                  stated_preferences_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                name = excluded.name,
                niche = excluded.niche,
                rate_floor_cents = excluded.rate_floor_cents,
                audience_json = excluded.audience_json,
                stated_preferences_json = excluded.stated_preferences_json
            """,
            (
                creator.id,
                creator.name,
                creator.niche,
                creator.rate_floor_cents,
                _dump([item.model_dump(mode="json") for item in creator.audience]),
                _dump(creator.stated_preferences),
                iso(created_at or utc_now()),
            ),
        )

    def get_creator(self, creator_id: str) -> Creator | None:
        row = self.connection.execute(
            "SELECT * FROM creators WHERE id = ?", (creator_id,)
        ).fetchone()
        if row is None:
            return None
        return Creator(
            id=row["id"],
            name=row["name"],
            niche=row["niche"],
            audience=[
                PlatformAudience.model_validate(item) for item in _load(row["audience_json"])
            ],
            rate_floor_cents=row["rate_floor_cents"],
            stated_preferences=_load(row["stated_preferences_json"]),
        )

    def upsert_brand(self, brand: Brand, *, created_at: datetime | None = None) -> None:
        self.connection.execute(
            """
            INSERT INTO brands (id, name, category, contacts_json, notes_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                name = excluded.name,
                category = excluded.category,
                contacts_json = excluded.contacts_json,
                notes_json = excluded.notes_json
            """,
            (
                brand.id,
                brand.name,
                brand.category,
                _dump([contact.model_dump(mode="json") for contact in brand.contacts]),
                _dump(brand.notes),
                iso(created_at or utc_now()),
            ),
        )

    def get_brand(self, brand_id: str) -> Brand | None:
        row = self.connection.execute("SELECT * FROM brands WHERE id = ?", (brand_id,)).fetchone()
        if row is None:
            return None
        return Brand(
            id=row["id"],
            name=row["name"],
            category=row["category"],
            contacts=_load(row["contacts_json"]),
            notes=_load(row["notes_json"]),
        )

    def upsert_deal(self, deal: Deal) -> None:
        self.connection.execute(
            """
            INSERT INTO deals (id, creator_id, brand_id, title, stage, status, value_cents,
                               currency, terms_json, opened_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                creator_id = excluded.creator_id,
                brand_id = excluded.brand_id,
                title = excluded.title,
                stage = excluded.stage,
                status = excluded.status,
                value_cents = excluded.value_cents,
                currency = excluded.currency,
                terms_json = excluded.terms_json,
                opened_at = excluded.opened_at,
                updated_at = excluded.updated_at
            """,
            (
                deal.id,
                deal.creator_id,
                deal.brand_id,
                deal.title,
                deal.stage.value,
                deal.status.value,
                deal.value_cents,
                deal.currency,
                _dump(deal.terms.model_dump(mode="json")),
                iso(deal.opened_at),
                iso(deal.updated_at),
            ),
        )

    def get_deal(self, deal_id: str) -> Deal | None:
        row = self.connection.execute("SELECT * FROM deals WHERE id = ?", (deal_id,)).fetchone()
        return self._deal(row) if row else None

    def get_deal_with_parties(self, deal_id: str) -> tuple[Deal, Creator, Brand] | None:
        deal = self.get_deal(deal_id)
        if deal is None:
            return None
        creator = self.get_creator(deal.creator_id)
        brand = self.get_brand(deal.brand_id)
        if creator is None or brand is None:
            raise RepositoryError(
                f"deal {deal_id} references a missing creator or brand "
                "(foreign keys should have prevented this)"
            )
        return deal, creator, brand

    def _deal_filter(self, stage: str | None, status: str | None) -> tuple[str, list[Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if stage:
            clauses.append("stage = ?")
            params.append(stage)
        if status:
            clauses.append("status = ?")
            params.append(status)
        where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
        return where, params

    def list_deals(
        self,
        *,
        stage: str | None = None,
        status: str | None = None,
        limit: int | None = None,
        offset: int = 0,
        exclude_archived: bool = False,
    ) -> list[Deal]:
        where, params = self._deal_filter(stage, status)
        if exclude_archived:
            where += (" AND " if where else " WHERE ") + "status != 'archived'"
        sql = "SELECT * FROM deals" + where + " ORDER BY julianday(updated_at) DESC, id ASC"
        if limit is not None:
            sql += " LIMIT ? OFFSET ?"
            params.extend([limit, offset])
        rows = self.connection.execute(sql, params).fetchall()
        return [self._deal(row) for row in rows]

    def count_deals(self, *, stage: str | None = None, status: str | None = None) -> int:
        where, params = self._deal_filter(stage, status)
        row = self.connection.execute("SELECT COUNT(*) FROM deals" + where, params).fetchone()
        return int(row[0])

    def touch_deal(self, deal_id: str, at: datetime) -> None:
        self.connection.execute(
            "UPDATE deals SET updated_at = CASE "
            "WHEN julianday(updated_at) > julianday(?) THEN updated_at ELSE ? END "
            "WHERE id = ?",
            (iso(at), iso(at), deal_id),
        )

    @staticmethod
    def _deal(row: sqlite3.Row) -> Deal:
        from app.domain.context import DealTerms

        return Deal(
            id=row["id"],
            creator_id=row["creator_id"],
            brand_id=row["brand_id"],
            title=row["title"],
            stage=row["stage"],
            status=row["status"],
            value_cents=row["value_cents"],
            currency=row["currency"],
            terms=DealTerms.model_validate(_load(row["terms_json"])),
            opened_at=row["opened_at"],
            updated_at=row["updated_at"],
        )

    # ------------------------------------------------------------------
    # events
    # ------------------------------------------------------------------

    def insert_event(self, event: Event) -> None:
        try:
            self.connection.execute(
                """
                INSERT INTO events (id, deal_id, occurred_at, kind, source, actor, raw_text,
                                    metadata_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event.id,
                    event.deal_id,
                    iso(event.occurred_at),
                    event.kind.value,
                    event.source,
                    event.actor.value if event.actor else None,
                    event.raw_text,
                    _dump(event.metadata),
                ),
            )
        except sqlite3.IntegrityError as exc:
            raise DuplicateError(
                f"event already exists or references an unknown deal: {event.id}"
            ) from exc

    def insert_event_if_absent(self, event: Event) -> bool:
        cursor = self.connection.execute(
            """
            INSERT INTO events (id, deal_id, occurred_at, kind, source, actor, raw_text,
                                metadata_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO NOTHING
            """,
            (
                event.id,
                event.deal_id,
                iso(event.occurred_at),
                event.kind.value,
                event.source,
                event.actor.value if event.actor else None,
                event.raw_text,
                _dump(event.metadata),
            ),
        )
        return cursor.rowcount > 0

    def get_event(self, event_id: str) -> Event | None:
        row = self.connection.execute("SELECT * FROM events WHERE id = ?", (event_id,)).fetchone()
        return self._event(row) if row else None

    def list_events(self, deal_id: str) -> list[Event]:
        rows = self.connection.execute(
            "SELECT * FROM events WHERE deal_id = ? ORDER BY julianday(occurred_at) ASC, id ASC",
            (deal_id,),
        ).fetchall()
        return [self._event(row) for row in rows]

    @staticmethod
    def _event(row: sqlite3.Row) -> Event:
        return Event(
            id=row["id"],
            deal_id=row["deal_id"],
            occurred_at=row["occurred_at"],
            kind=row["kind"],
            source=row["source"],
            actor=row["actor"],
            raw_text=row["raw_text"],
            metadata=_load(row["metadata_json"]),
        )

    # ------------------------------------------------------------------
    # evidence, claims, dependencies, commitments
    # ------------------------------------------------------------------

    def replace_evidence(self, owner_type: str, owner_id: str, refs: Sequence[EvidenceRef]) -> None:
        self.connection.execute(
            "DELETE FROM evidence_refs WHERE owner_type = ? AND owner_id = ?",
            (owner_type, owner_id),
        )
        for ref in refs:
            self.connection.execute(
                """
                INSERT INTO evidence_refs (owner_type, owner_id, event_id, quote, supports, rationale)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    owner_type,
                    owner_id,
                    ref.event_id,
                    ref.quote,
                    1 if ref.supports else 0,
                    ref.rationale,
                ),
            )

    def list_evidence(self, owner_type: str, owner_id: str) -> list[EvidenceRef]:
        rows = self.connection.execute(
            "SELECT * FROM evidence_refs WHERE owner_type = ? AND owner_id = ? ORDER BY id ASC",
            (owner_type, owner_id),
        ).fetchall()
        return [
            EvidenceRef(
                event_id=row["event_id"],
                quote=row["quote"],
                supports=bool(row["supports"]),
                rationale=row["rationale"],
            )
            for row in rows
        ]

    def upsert_claim(self, claim: Claim) -> None:
        self.connection.execute(
            """
            INSERT INTO claims (id, deal_id, subject, predicate, value_json, status, modality,
                                party, confidence, authority, valid_from, valid_to, note)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                subject = excluded.subject,
                predicate = excluded.predicate,
                value_json = excluded.value_json,
                status = excluded.status,
                modality = excluded.modality,
                party = excluded.party,
                confidence = excluded.confidence,
                authority = excluded.authority,
                valid_from = excluded.valid_from,
                valid_to = excluded.valid_to,
                note = excluded.note
            """,
            (
                claim.id,
                claim.deal_id,
                claim.subject,
                claim.predicate,
                _dump(claim.value),
                claim.status.value,
                claim.modality.value if claim.modality else None,
                claim.party.value if claim.party else None,
                claim.confidence,
                claim.authority,
                iso(claim.valid_from) if claim.valid_from else None,
                iso(claim.valid_to) if claim.valid_to else None,
                claim.note,
            ),
        )
        self.replace_evidence("claim", claim.id, claim.evidence)

    def list_claims(self, deal_id: str) -> list[Claim]:
        rows = self.connection.execute(
            "SELECT * FROM claims WHERE deal_id = ? ORDER BY id ASC", (deal_id,)
        ).fetchall()
        return [self._claim(row) for row in rows]

    def _claim(self, row: sqlite3.Row) -> Claim:
        return Claim(
            id=row["id"],
            deal_id=row["deal_id"],
            subject=row["subject"],
            predicate=row["predicate"],
            value=_load(row["value_json"]),
            status=row["status"],
            modality=row["modality"],
            party=row["party"],
            confidence=row["confidence"],
            evidence=self.list_evidence("claim", row["id"]),
            authority=row["authority"],
            valid_from=row["valid_from"],
            valid_to=row["valid_to"],
            note=row["note"],
        )

    def upsert_dependency(self, dependency: Dependency) -> None:
        self.connection.execute(
            """
            INSERT INTO dependencies (id, deal_id, kind, owner, status, summary, due_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                kind = excluded.kind,
                owner = excluded.owner,
                status = excluded.status,
                summary = excluded.summary,
                due_at = excluded.due_at
            """,
            (
                dependency.id,
                dependency.deal_id,
                dependency.kind.value,
                dependency.owner.value,
                dependency.status.value,
                dependency.summary,
                iso(dependency.due_at) if dependency.due_at else None,
            ),
        )
        self.replace_evidence("dependency", dependency.id, dependency.evidence)

    def list_dependencies(self, deal_id: str) -> list[Dependency]:
        rows = self.connection.execute(
            "SELECT * FROM dependencies WHERE deal_id = ? ORDER BY id ASC", (deal_id,)
        ).fetchall()
        return [
            Dependency(
                id=row["id"],
                deal_id=row["deal_id"],
                kind=row["kind"],
                owner=row["owner"],
                status=row["status"],
                summary=row["summary"],
                due_at=row["due_at"],
                evidence=self.list_evidence("dependency", row["id"]),
            )
            for row in rows
        ]

    def upsert_commitment(self, commitment: Commitment) -> None:
        self.connection.execute(
            """
            INSERT INTO commitments (id, deal_id, party, description, due_at, status)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                party = excluded.party,
                description = excluded.description,
                due_at = excluded.due_at,
                status = excluded.status
            """,
            (
                commitment.id,
                commitment.deal_id,
                commitment.party.value,
                commitment.description,
                iso(commitment.due_at) if commitment.due_at else None,
                commitment.status.value,
            ),
        )
        self.replace_evidence("commitment", commitment.id, commitment.evidence)

    def list_commitments(self, deal_id: str) -> list[Commitment]:
        rows = self.connection.execute(
            "SELECT * FROM commitments WHERE deal_id = ? ORDER BY id ASC", (deal_id,)
        ).fetchall()
        return [
            Commitment(
                id=row["id"],
                deal_id=row["deal_id"],
                party=row["party"],
                description=row["description"],
                due_at=row["due_at"],
                status=row["status"],
                evidence=self.list_evidence("commitment", row["id"]),
            )
            for row in rows
        ]

    def sync_state_projection(self, state: DealState) -> None:
        """Upsert the current claims/dependencies/commitments of a state.

        This is a projection for fast reads; the immutable history lives in
        ``state_revisions``.  Rows are never deleted, so a retracted claim stays
        inspectable.
        """
        for claim in state.claims:
            self.upsert_claim(claim)
        for dependency in state.dependencies:
            self.upsert_dependency(dependency)
        for commitment in state.commitments:
            self.upsert_commitment(commitment)

    # ------------------------------------------------------------------
    # decisions
    # ------------------------------------------------------------------

    def insert_decision(self, decision: Decision) -> None:
        try:
            self.connection.execute(
                """
                INSERT INTO decisions (id, deal_id, created_at, state_hash, status, confidence,
                                       engine_mode, policy_version, weights_version, decision_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    decision.id,
                    decision.deal_id,
                    iso(decision.created_at),
                    decision.state_hash,
                    decision.status.value,
                    decision.confidence,
                    decision.engine_mode.value,
                    decision.policy_version,
                    decision.weights_version,
                    _dump(decision.model_dump(mode="json")),
                ),
            )
        except sqlite3.IntegrityError as exc:
            raise DuplicateError(
                f"decision already exists or references an unknown deal: {decision.id}"
            ) from exc

    @staticmethod
    def _decision_from_row(row: sqlite3.Row) -> Decision:
        decision = Decision.model_validate(_load(row["decision_json"]))
        stored_status = DecisionStatus(row["status"])
        if decision.status is not stored_status:
            return decision.model_copy(update={"status": stored_status})
        return decision

    def update_decision_status(self, decision_id: str, status: DecisionStatus) -> Decision:
        """Transition only the decision's lifecycle status while keeping decision_json immutable."""
        cursor = self.connection.execute(
            "UPDATE decisions SET status = ? WHERE id = ?",
            (status.value, decision_id),
        )
        if cursor.rowcount == 0:
            raise NotFoundError(f"decision {decision_id} not found")
        updated = self.get_decision(decision_id)
        if updated is None:
            raise NotFoundError(f"decision {decision_id} not found")
        return updated

    def supersede_proposed_decisions(
        self, deal_id: str, *, exclude_decision_id: str | None = None
    ) -> int:
        """Mark prior proposed decisions for a deal as superseded without rewriting decision_json."""
        if exclude_decision_id is not None:
            cursor = self.connection.execute(
                "UPDATE decisions SET status = ? WHERE deal_id = ? AND status = ? AND id != ?",
                (
                    DecisionStatus.SUPERSEDED.value,
                    deal_id,
                    DecisionStatus.PROPOSED.value,
                    exclude_decision_id,
                ),
            )
        else:
            cursor = self.connection.execute(
                "UPDATE decisions SET status = ? WHERE deal_id = ? AND status = ?",
                (
                    DecisionStatus.SUPERSEDED.value,
                    deal_id,
                    DecisionStatus.PROPOSED.value,
                ),
            )
        return int(cursor.rowcount)

    def get_decision(self, decision_id: str) -> Decision | None:
        row = self.connection.execute(
            "SELECT decision_json, status FROM decisions WHERE id = ?", (decision_id,)
        ).fetchone()
        return self._decision_from_row(row) if row else None

    def list_decisions(
        self, deal_id: str, *, newest_first: bool = False, limit: int | None = None
    ) -> list[Decision]:
        order = "DESC" if newest_first else "ASC"
        sql = (
            f"SELECT decision_json, status FROM decisions WHERE deal_id = ? "
            f"ORDER BY julianday(created_at) {order}, id {order}"
        )
        params: list[Any] = [deal_id]
        if limit is not None:
            sql += " LIMIT ?"
            params.append(limit)
        rows = self.connection.execute(sql, params).fetchall()
        return [self._decision_from_row(row) for row in rows]

    def latest_decision(self, deal_id: str) -> Decision | None:
        row = self.connection.execute(
            "SELECT decision_json, status FROM decisions WHERE deal_id = ? "
            "ORDER BY julianday(created_at) DESC, id DESC LIMIT 1",
            (deal_id,),
        ).fetchone()
        return self._decision_from_row(row) if row else None

    # ------------------------------------------------------------------
    # state revisions
    # ------------------------------------------------------------------

    def next_revision_no(self, deal_id: str) -> int:
        row = self.connection.execute(
            "SELECT COALESCE(MAX(revision_no), 0) + 1 FROM state_revisions WHERE deal_id = ?",
            (deal_id,),
        ).fetchone()
        return int(row[0])

    def insert_state_revision(
        self,
        *,
        deal_id: str,
        state: DealState,
        trigger: str,
        created_at: datetime | None = None,
        event_id: str | None = None,
        decision_id: str | None = None,
    ) -> int:
        state_hash = resolved_state_hash(state)
        normalized_state = (
            state if state.state_hash else state.model_copy(update={"state_hash": state_hash})
        )
        cursor = self.connection.execute(
            """
            INSERT INTO state_revisions (deal_id, revision_no, state_hash, state_json, trigger,
                                         event_id, decision_id, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                deal_id,
                self.next_revision_no(deal_id),
                state_hash,
                _dump(normalized_state.model_dump(mode="json")),
                trigger,
                event_id,
                decision_id,
                iso(created_at or utc_now()),
            ),
        )
        return int(cursor.lastrowid)

    def attach_decision_to_revision(self, revision_id: int, decision_id: str) -> None:
        self.connection.execute(
            "UPDATE state_revisions SET decision_id = ? WHERE id = ?",
            (decision_id, revision_id),
        )

    def get_state_revision(self, revision_id: int) -> StateRevision | None:
        row = self.connection.execute(
            "SELECT * FROM state_revisions WHERE id = ?", (revision_id,)
        ).fetchone()
        return self._state_revision(row) if row else None

    def latest_state_revision(self, deal_id: str) -> StateRevision | None:
        row = self.connection.execute(
            "SELECT * FROM state_revisions WHERE deal_id = ? ORDER BY revision_no DESC LIMIT 1",
            (deal_id,),
        ).fetchone()
        return self._state_revision(row) if row else None

    def find_state_revision_by_hash(self, deal_id: str, state_hash: str) -> StateRevision | None:
        row = self.connection.execute(
            "SELECT * FROM state_revisions WHERE deal_id = ? AND state_hash = ? "
            "ORDER BY revision_no DESC LIMIT 1",
            (deal_id, state_hash),
        ).fetchone()
        return self._state_revision(row) if row else None

    def list_state_revisions(self, deal_id: str) -> list[StateRevision]:
        rows = self.connection.execute(
            "SELECT * FROM state_revisions WHERE deal_id = ? ORDER BY revision_no ASC",
            (deal_id,),
        ).fetchall()
        return [self._state_revision(row) for row in rows]

    @staticmethod
    def _state_revision(row: sqlite3.Row) -> StateRevision:
        return StateRevision(
            id=row["id"],
            deal_id=row["deal_id"],
            revision_no=row["revision_no"],
            state_hash=row["state_hash"],
            state=DealState.model_validate(_load(row["state_json"])),
            trigger=row["trigger"],
            event_id=row["event_id"],
            decision_id=row["decision_id"],
            created_at=datetime.fromisoformat(row["created_at"]),
        )

    # ------------------------------------------------------------------
    # decision diffs
    # ------------------------------------------------------------------

    def insert_decision_diff(
        self, diff: DecisionDiff, *, created_at: datetime | None = None
    ) -> None:
        try:
            self.connection.execute(
                """
                INSERT INTO decision_diffs (deal_id, previous_decision_id, new_decision_id,
                                            change_kind, state_hash_before, state_hash_after,
                                            weights_version_before, weights_version_after,
                                            diff_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    diff.deal_id,
                    diff.previous_decision_id,
                    diff.new_decision_id,
                    diff.change_kind.value if diff.change_kind else None,
                    diff.state_hash_before,
                    diff.state_hash_after,
                    diff.weights_version_before,
                    diff.weights_version_after,
                    _dump(diff.model_dump(mode="json")),
                    iso(created_at or utc_now()),
                ),
            )
        except sqlite3.IntegrityError as exc:
            raise DuplicateError(
                f"a diff already exists for decision {diff.new_decision_id}"
            ) from exc

    def get_decision_diff(self, new_decision_id: str) -> DecisionDiff | None:
        row = self.connection.execute(
            "SELECT diff_json FROM decision_diffs WHERE new_decision_id = ?",
            (new_decision_id,),
        ).fetchone()
        return DecisionDiff.model_validate(_load(row["diff_json"])) if row else None

    def list_decision_diffs(self, deal_id: str) -> list[DecisionDiff]:
        rows = self.connection.execute(
            "SELECT diff_json FROM decision_diffs WHERE deal_id = ? "
            "ORDER BY julianday(created_at) ASC, id ASC",
            (deal_id,),
        ).fetchall()
        return [DecisionDiff.model_validate(_load(row["diff_json"])) for row in rows]

    # ------------------------------------------------------------------
    # feedback
    # ------------------------------------------------------------------

    def insert_feedback(self, feedback: DecisionFeedback) -> None:
        try:
            self.connection.execute(
                """
                INSERT INTO feedback (id, decision_id, verdict, reason_code, note,
                                      edited_action_json, context_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    feedback.id,
                    feedback.decision_id,
                    feedback.verdict.value,
                    feedback.reason_code.value,
                    feedback.note,
                    _dump(feedback.edited_action.model_dump(mode="json"))
                    if feedback.edited_action
                    else None,
                    _dump(feedback.context),
                    iso(feedback.created_at),
                ),
            )
        except sqlite3.IntegrityError as exc:
            raise DuplicateError(
                f"feedback already exists or references an unknown decision: {feedback.id}"
            ) from exc

    def get_feedback(self, feedback_id: str) -> DecisionFeedback | None:
        row = self.connection.execute(
            "SELECT * FROM feedback WHERE id = ?", (feedback_id,)
        ).fetchone()
        return self._feedback(row) if row else None

    def list_feedback(self, decision_id: str) -> list[DecisionFeedback]:
        rows = self.connection.execute(
            "SELECT * FROM feedback WHERE decision_id = ? ORDER BY julianday(created_at) ASC, id ASC",
            (decision_id,),
        ).fetchall()
        return [self._feedback(row) for row in rows]

    @staticmethod
    def _feedback(row: sqlite3.Row) -> DecisionFeedback:
        edited = _load(row["edited_action_json"]) if row["edited_action_json"] else None
        return DecisionFeedback(
            id=row["id"],
            decision_id=row["decision_id"],
            verdict=row["verdict"],
            reason_code=row["reason_code"],
            note=row["note"],
            edited_action=edited,
            created_at=row["created_at"],
            context=_load(row["context_json"]),
        )

    # ------------------------------------------------------------------
    # preferences
    # ------------------------------------------------------------------

    def insert_preference_snapshot(self, snapshot: PreferenceSnapshot) -> None:
        existing = self.connection.execute(
            "SELECT snapshot_json FROM preference_snapshots WHERE version = ?",
            (snapshot.version,),
        ).fetchone()
        payload = _dump(snapshot.model_dump(mode="json"))
        if existing is not None:
            if existing["snapshot_json"] != payload:
                raise ConflictError(
                    f"preference snapshot {snapshot.version} already exists with different content"
                )
            return
        self.connection.execute(
            "INSERT INTO preference_snapshots (version, snapshot_json, created_at) VALUES (?, ?, ?)",
            (snapshot.version, payload, iso(snapshot.updated_at)),
        )

    def latest_preference_snapshot(self) -> PreferenceSnapshot | None:
        row = self.connection.execute(
            "SELECT snapshot_json FROM preference_snapshots "
            "ORDER BY julianday(created_at) DESC, rowid DESC LIMIT 1"
        ).fetchone()
        return PreferenceSnapshot.model_validate(_load(row["snapshot_json"])) if row else None

    def list_preference_snapshots(self) -> list[PreferenceSnapshot]:
        rows = self.connection.execute(
            "SELECT snapshot_json FROM preference_snapshots "
            "ORDER BY julianday(created_at) ASC, rowid ASC"
        ).fetchall()
        return [PreferenceSnapshot.model_validate(_load(row["snapshot_json"])) for row in rows]

    def upsert_preference(
        self,
        *,
        scope: str,
        scope_id: str,
        key: str,
        value: JsonValue,
        source: str,
        confidence: float,
        updated_at: datetime | None = None,
    ) -> None:
        preference_id = f"pref_{scope}_{scope_id}_{key}"
        self.connection.execute(
            """
            INSERT INTO preferences (id, scope, scope_id, key, value_json, source, confidence, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(scope, scope_id, key) DO UPDATE SET
                value_json = excluded.value_json,
                source = excluded.source,
                confidence = excluded.confidence,
                updated_at = excluded.updated_at
            """,
            (
                preference_id,
                scope,
                scope_id,
                key,
                _dump(value),
                source,
                confidence,
                iso(updated_at or utc_now()),
            ),
        )

    def get_preference(
        self, *, scope: str, scope_id: str, key: str
    ) -> tuple[JsonValue, str, float, datetime] | None:
        row = self.connection.execute(
            "SELECT value_json, source, confidence, updated_at FROM preferences "
            "WHERE scope = ? AND scope_id = ? AND key = ?",
            (scope, scope_id, key),
        ).fetchone()
        if row is None:
            return None
        return (
            _load(row["value_json"]),
            row["source"],
            row["confidence"],
            datetime.fromisoformat(row["updated_at"]),
        )

    # ------------------------------------------------------------------
    # policies
    # ------------------------------------------------------------------

    def upsert_policy(self, policy: Policy) -> None:
        self.connection.execute(
            """
            INSERT INTO policies (id, scope, scope_id, rule_key, params_json, severity, enabled)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                scope = excluded.scope,
                scope_id = excluded.scope_id,
                rule_key = excluded.rule_key,
                params_json = excluded.params_json,
                severity = excluded.severity,
                enabled = excluded.enabled
            """,
            (
                policy.id,
                policy.scope.value,
                policy.scope_id,
                policy.rule_key,
                _dump(policy.params),
                policy.severity.value,
                1 if policy.enabled else 0,
            ),
        )

    def list_policies(self) -> list[Policy]:
        rows = self.connection.execute("SELECT * FROM policies ORDER BY id ASC").fetchall()
        return [
            Policy(
                id=row["id"],
                scope=row["scope"],
                scope_id=row["scope_id"],
                rule_key=row["rule_key"],
                params=_load(row["params_json"]),
                severity=row["severity"],
                enabled=bool(row["enabled"]),
            )
            for row in rows
        ]

    def get_policy(self, policy_id: str) -> Policy | None:
        row = self.connection.execute(
            "SELECT * FROM policies WHERE id = ?", (policy_id,)
        ).fetchone()
        if row is None:
            return None
        return Policy(
            id=row["id"],
            scope=row["scope"],
            scope_id=row["scope_id"],
            rule_key=row["rule_key"],
            params=_load(row["params_json"]),
            severity=row["severity"],
            enabled=bool(row["enabled"]),
        )

    # ------------------------------------------------------------------
    # actions (simulated dispositions only)
    # ------------------------------------------------------------------

    def insert_action(
        self,
        *,
        action_id: str,
        deal_id: str,
        decision_id: str,
        action_type: str,
        params: dict[str, Any],
        status: str,
        created_at: datetime,
        approved_at: datetime | None = None,
    ) -> None:
        self.connection.execute(
            """
            INSERT INTO actions (id, deal_id, decision_id, type, params_json, status, created_at,
                                 approved_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                action_id,
                deal_id,
                decision_id,
                action_type,
                _dump(params),
                status,
                iso(created_at),
                iso(approved_at) if approved_at else None,
            ),
        )

    def list_actions(self, deal_id: str) -> list[ActionRecord]:
        rows = self.connection.execute(
            "SELECT * FROM actions WHERE deal_id = ? ORDER BY julianday(created_at) ASC, id ASC",
            (deal_id,),
        ).fetchall()
        return [
            ActionRecord(
                id=row["id"],
                deal_id=row["deal_id"],
                decision_id=row["decision_id"],
                type=row["type"],
                params=_load(row["params_json"]),
                status=row["status"],
                created_at=datetime.fromisoformat(row["created_at"]),
                approved_at=datetime.fromisoformat(row["approved_at"])
                if row["approved_at"]
                else None,
            )
            for row in rows
        ]

    # ------------------------------------------------------------------
    # evaluation
    # ------------------------------------------------------------------

    def insert_eval_report(self, report: EvalReport) -> None:
        try:
            self.connection.execute(
                """
                INSERT INTO eval_runs (id, created_at, dataset_hash, systems_json, report_json)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    report.run_id,
                    iso(report.created_at),
                    report.dataset_hash,
                    _dump([system.value for system in report.systems]),
                    _dump(report.model_dump(mode="json")),
                ),
            )
        except sqlite3.IntegrityError as exc:
            raise DuplicateError(f"evaluation run already exists: {report.run_id}") from exc

    def latest_eval_report(self) -> EvalReport | None:
        row = self.connection.execute(
            "SELECT report_json FROM eval_runs ORDER BY julianday(created_at) DESC, rowid DESC LIMIT 1"
        ).fetchone()
        return EvalReport.model_validate(_load(row["report_json"])) if row else None

    def list_eval_reports(self) -> list[EvalReport]:
        rows = self.connection.execute(
            "SELECT report_json FROM eval_runs ORDER BY julianday(created_at) ASC, rowid ASC"
        ).fetchall()
        return [EvalReport.model_validate(_load(row["report_json"])) for row in rows]

    # ------------------------------------------------------------------
    # idempotency
    # ------------------------------------------------------------------

    def get_idempotency(self, scope: str, key: str) -> IdempotencyRecord | None:
        row = self.connection.execute(
            "SELECT * FROM idempotency_keys WHERE scope = ? AND key = ?", (scope, key)
        ).fetchone()
        if row is None:
            return None
        return IdempotencyRecord(
            scope=row["scope"],
            key=row["key"],
            request_hash=row["request_hash"],
            resource_id=row["resource_id"],
            response=_load(row["response_json"]) if row["response_json"] else None,
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
        )

    def begin_idempotency(
        self,
        *,
        scope: str,
        key: str,
        request_hash: str,
        resource_id: str | None,
        now: datetime | None = None,
    ) -> bool:
        """Claim an idempotency key. Returns False when it already exists."""
        timestamp = iso(now or utc_now())
        cursor = self.connection.execute(
            """
            INSERT INTO idempotency_keys (scope, key, request_hash, resource_id, response_json,
                                          created_at, updated_at)
            VALUES (?, ?, ?, ?, NULL, ?, ?)
            ON CONFLICT(scope, key) DO NOTHING
            """,
            (scope, key, request_hash, resource_id, timestamp, timestamp),
        )
        return cursor.rowcount > 0

    def set_idempotency_resource(self, scope: str, key: str, resource_id: str) -> None:
        self.connection.execute(
            "UPDATE idempotency_keys SET resource_id = ?, updated_at = ? WHERE scope = ? AND key = ?",
            (resource_id, iso(utc_now()), scope, key),
        )

    def complete_idempotency(
        self, scope: str, key: str, response: dict[str, Any], *, now: datetime | None = None
    ) -> None:
        self.connection.execute(
            "UPDATE idempotency_keys SET response_json = ?, updated_at = ? WHERE scope = ? AND key = ?",
            (_dump(response), iso(now or utc_now()), scope, key),
        )

    def delete_idempotency(self, scope: str, key: str) -> None:
        self.connection.execute(
            "DELETE FROM idempotency_keys WHERE scope = ? AND key = ?", (scope, key)
        )
