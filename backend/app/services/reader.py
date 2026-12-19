"""Read-only data access for engine implementations.

The W0 engine protocol (``reconstruct_state``/``decide``) does not define how an
engine reads deal history.  W5 provides this small reader so an engine can work
against the repository without owning SQL.  It opens one short-lived connection
per call, so it never shares a connection across FastAPI's thread pool.
"""

from __future__ import annotations

from app.domain.context import Brand, Creator, Deal, DealState, Event
from app.domain.intelligence import Decision, Policy, PreferenceSnapshot
from app.store.database import Database
from app.store.repository import Repository


class DatabaseReader:
    """Structural implementation of the double engine's ``DealReader``."""

    def __init__(self, database: Database) -> None:
        self._database = database

    def _with_repository(self, operation):
        with self._database.connection() as connection:
            return operation(Repository(connection))

    def get_deal(self, deal_id: str) -> Deal | None:
        return self._with_repository(lambda repo: repo.get_deal(deal_id))

    def get_deal_with_parties(self, deal_id: str) -> tuple[Deal, Creator, Brand] | None:
        return self._with_repository(lambda repo: repo.get_deal_with_parties(deal_id))

    def list_events(self, deal_id: str) -> list[Event]:
        return self._with_repository(lambda repo: repo.list_events(deal_id))

    def latest_preference_snapshot(self) -> PreferenceSnapshot | None:
        return self._with_repository(lambda repo: repo.latest_preference_snapshot())

    def list_preference_snapshots(self) -> list[PreferenceSnapshot]:
        return self._with_repository(lambda repo: repo.list_preference_snapshots())

    def latest_decision(self, deal_id: str) -> Decision | None:
        return self._with_repository(lambda repo: repo.latest_decision(deal_id))

    # W8 integration: lets the integrated engine handle feedback after a restart
    # (decision and its exact state come from storage, not process memory).
    def get_decision(self, decision_id: str) -> Decision | None:
        return self._with_repository(lambda repo: repo.get_decision(decision_id))

    def state_by_hash(self, deal_id: str, state_hash: str) -> DealState | None:
        def read(repo: Repository) -> DealState | None:
            revision = repo.find_state_revision_by_hash(deal_id, state_hash)
            return revision.state if revision is not None else None

        return self._with_repository(read)

    # W8: persisted policies are read per decision so edits apply to the next decision.
    def list_policies(self) -> list[Policy]:
        return self._with_repository(lambda repo: repo.list_policies())
