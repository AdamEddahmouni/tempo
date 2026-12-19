"""Fixture and scenario loading for local development and demonstrations.

Loads only authoritative payloads: W0 fixtures (``contracts/fixtures``) and
W3-compatible ``ScenarioSpec`` JSON files.  It never imports another
workstream's code, never reads hidden ground-truth fields into the deal, and is
idempotent: re-running a seed does not duplicate records.

Callers own the transaction (``Database.transaction`` -> ``Repository``).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, fields
from pathlib import Path

from app.canonical import canonical_json
from app.domain.context import (
    Brand,
    Creator,
    Deal,
    DealBundle,
    DealStage,
    DealState,
    DealStatus,
    DealTerms,
    Event,
)
from app.domain.eval import EvalReport, ScenarioSpec
from app.domain.intelligence import Decision, DecisionFeedback, PreferenceSnapshot
from app.store.repository import ConflictError, Repository

PROJECT_ROOT = Path(__file__).resolve().parents[3]
FIXTURES_DIR = PROJECT_ROOT / "contracts" / "fixtures"

CORE_FIXTURES = (
    "deal_usage_rights_stall.json",
    "deal_state_usage_rights.json",
    "decision_usage_rights.json",
    "feedback_usage_rights.json",
    "preference_snapshot_v2.json",
)
EVAL_FIXTURE = "eval_report_example.json"


@dataclass
class SeedSummary:
    creators: int = 0
    brands: int = 0
    deals: int = 0
    events: int = 0
    claims: int = 0
    dependencies: int = 0
    commitments: int = 0
    state_revisions: int = 0
    decisions: int = 0
    feedback: int = 0
    preference_snapshots: int = 0
    eval_reports: int = 0
    skipped: int = 0
    files: list[str] | None = None

    def merge(self, other: SeedSummary) -> SeedSummary:
        merged = SeedSummary(files=list(self.files or []))
        for item in fields(SeedSummary):
            if item.name == "files":
                continue
            setattr(merged, item.name, getattr(self, item.name) + getattr(other, item.name))
        merged.files = list(self.files or []) + list(other.files or [])
        return merged

    def describe(self) -> str:
        parts = [
            f"{field.name}={getattr(self, field.name)}"
            for field in fields(SeedSummary)
            if field.name != "files" and getattr(self, field.name)
        ]
        return "seeded " + (", ".join(parts) if parts else "nothing new")


def load_fixture(name: str) -> dict:
    path = Path(name)
    if not path.is_absolute():
        path = FIXTURES_DIR / name
    return json.loads(path.read_text(encoding="utf-8"))


def classify_payload(payload: dict) -> str:
    if {"creator", "brand", "deal"} <= payload.keys():
        return "deal_bundle"
    if "parties" in payload and "hidden_blockers" in payload:
        return "scenario_spec"
    if "reconstructed_at" in payload and "claims" in payload:
        return "deal_state"
    if "diagnosis" in payload and "ranking" in payload:
        return "decision"
    if "decision_id" in payload and "verdict" in payload:
        return "feedback"
    if "weights" in payload and "version" in payload:
        return "preference_snapshot"
    if "run_id" in payload and "dataset_hash" in payload:
        return "eval_report"
    if "deals" in payload and "generated_at" in payload:
        return "operations_queue"
    raise ValueError("unrecognised fixture payload; refusing to guess")


def seed_payload(repository: Repository, payload: dict, *, source: str = "fixture") -> SeedSummary:
    kind = classify_payload(payload)
    summary = SeedSummary(files=[f"{source}:{kind}"])
    if kind == "deal_bundle":
        seed_bundle(repository, DealBundle.model_validate(payload), summary)
    elif kind == "scenario_spec":
        seed_bundle(
            repository,
            bundle_from_scenario(ScenarioSpec.model_validate(payload)),
            summary,
        )
    elif kind == "deal_state":
        seed_state(repository, DealState.model_validate(payload), summary)
    elif kind == "decision":
        seed_decision(repository, Decision.model_validate(payload), summary)
    elif kind == "feedback":
        seed_feedback(repository, DecisionFeedback.model_validate(payload), summary)
    elif kind == "preference_snapshot":
        seed_preference(repository, PreferenceSnapshot.model_validate(payload), summary)
    elif kind == "eval_report":
        seed_eval_report(repository, EvalReport.model_validate(payload), summary)
    else:  # operations_queue is a response shape, not stored data
        summary.skipped += 1
    return summary


def seed_fixture_file(
    repository: Repository, path: Path | str, *, include_eval: bool = False
) -> SeedSummary:
    payload = load_fixture(str(path))
    if classify_payload(payload) == "eval_report" and not include_eval:
        skipped = SeedSummary(skipped=1, files=[f"{path}:eval_report (skipped)"])
        return skipped
    return seed_payload(repository, payload, source=Path(path).name)


def seed_bundle(repository: Repository, bundle: DealBundle, summary: SeedSummary) -> None:
    repository.upsert_creator(bundle.creator)
    repository.upsert_brand(bundle.brand)
    repository.upsert_deal(bundle.deal)
    summary.creators += 1
    summary.brands += 1
    summary.deals += 1
    for event in bundle.events:
        existing = repository.get_event(event.id)
        if existing is not None:
            if (
                existing.deal_id != event.deal_id
                or existing.occurred_at != event.occurred_at
                or existing.kind != event.kind
                or existing.raw_text != event.raw_text
            ):
                raise ConflictError(
                    f"event {event.id} already exists with different content; refusing to overwrite"
                )
            summary.skipped += 1
            continue
        repository.insert_event(event)
        summary.events += 1
    repository.touch_deal(bundle.deal.id, bundle.deal.updated_at)


def seed_state(repository: Repository, state: DealState, summary: SeedSummary) -> None:
    if repository.get_deal(state.deal_id) is None:
        raise ConflictError(f"state references unknown deal {state.deal_id}")
    from app.canonical import resolved_state_hash

    state_hash = resolved_state_hash(state)
    existing = repository.find_state_revision_by_hash(state.deal_id, state_hash)
    if existing is not None:
        summary.skipped += 1
        return
    repository.insert_state_revision(deal_id=state.deal_id, state=state, trigger="seed")
    repository.sync_state_projection(state)
    summary.state_revisions += 1
    summary.claims += len(state.claims)
    summary.dependencies += len(state.dependencies)
    summary.commitments += len(state.commitments)


def seed_decision(repository: Repository, decision: Decision, summary: SeedSummary) -> None:
    if repository.get_deal(decision.deal_id) is None:
        raise ConflictError(f"decision references unknown deal {decision.deal_id}")
    existing = repository.get_decision(decision.id)
    if existing is not None:
        if canonical_json(existing.model_dump(mode="json")) != canonical_json(
            decision.model_dump(mode="json")
        ):
            raise ConflictError(f"decision {decision.id} already exists with different content")
        summary.skipped += 1
        return
    repository.insert_decision(decision)
    summary.decisions += 1
    if decision.state_hash:
        revision = repository.find_state_revision_by_hash(decision.deal_id, decision.state_hash)
        if revision is not None and revision.decision_id is None:
            repository.attach_decision_to_revision(revision.id, decision.id)


def seed_feedback(repository: Repository, feedback: DecisionFeedback, summary: SeedSummary) -> None:
    if repository.get_decision(feedback.decision_id) is None:
        raise ConflictError(f"feedback references unknown decision {feedback.decision_id}")
    existing = repository.get_feedback(feedback.id)
    if existing is not None:
        if canonical_json(existing.model_dump(mode="json")) != canonical_json(
            feedback.model_dump(mode="json")
        ):
            raise ConflictError(f"feedback {feedback.id} already exists with different content")
        summary.skipped += 1
        return
    repository.insert_feedback(feedback)
    summary.feedback += 1


def seed_preference(
    repository: Repository, snapshot: PreferenceSnapshot, summary: SeedSummary
) -> None:
    existing = repository.latest_preference_snapshot()
    if existing is not None and existing.version == snapshot.version:
        summary.skipped += 1
        return
    repository.insert_preference_snapshot(snapshot)
    for update in snapshot.updates:
        repository.upsert_preference(
            scope=update.scope.value,
            scope_id=update.scope_id,
            key=update.key,
            value=update.after,
            source="learned",
            confidence=0.6,
            updated_at=snapshot.updated_at,
        )
    summary.preference_snapshots += 1


def seed_eval_report(repository: Repository, report: EvalReport, summary: SeedSummary) -> None:
    if any(item.run_id == report.run_id for item in repository.list_eval_reports()):
        summary.skipped += 1
        return
    repository.insert_eval_report(report)
    summary.eval_reports += 1


def bundle_from_scenario(spec: ScenarioSpec) -> DealBundle:
    """Convert a W3-compatible ScenarioSpec into a seedable deal bundle.

    Only rendered, human-visible events are used.  Hidden blockers, facts and
    acceptable-action sets are ground truth and are deliberately discarded.
    """
    deal_id = f"deal_{spec.id}"
    events = [
        Event(
            id=f"evt_{spec.id}_{event.index:03d}",
            deal_id=deal_id,
            occurred_at=event.occurred_at,
            kind=event.kind,
            source=f"scenario:{spec.id}",
            actor=event.actor,
            raw_text=event.text,
            metadata={"scenario_id": spec.id, "event_index": event.index},
        )
        for event in spec.events
    ]
    first = events[0].occurred_at
    last = max(event.occurred_at for event in events)
    return DealBundle(
        creator=Creator(id=spec.parties.creator_id, name=spec.parties.creator_name),
        brand=Brand(id=spec.parties.brand_id, name=spec.parties.brand_name),
        deal=Deal(
            id=deal_id,
            creator_id=spec.parties.creator_id,
            brand_id=spec.parties.brand_id,
            title=f"Synthetic scenario {spec.id}",
            stage=DealStage.NEGOTIATION,
            status=DealStatus.STALLED,
            value_cents=None,
            currency="USD",
            terms=DealTerms(),
            opened_at=first,
            updated_at=last,
        ),
        events=events,
    )


def scenario_files(directory: Path) -> list[Path]:
    return sorted(directory.glob("*.json"))
