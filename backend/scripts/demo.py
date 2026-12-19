"""Reproducible demonstration driver for the W5 backend.

Examples (from ``backend/``):

    python scripts/demo.py init --db demo.db
    python scripts/demo.py analyze --db demo.db --deal-id deal_001
    python scripts/demo.py replay --db demo.db --deal-id deal_001 --kind email_inbound \
        --source email:jordan@solara.example --actor brand \
        --text "We can offer $6,500 for perpetual usage if exclusivity drops to 30 days."
    python scripts/demo.py feedback --db demo.db --decision-id <id> \
        --verdict reject --reason preference_changed --note "Favor revenue recovery."
    python scripts/demo.py show --db demo.db --deal-id deal_001
    python scripts/demo.py reset --db demo.db --yes

All outbound actions are simulated.  ``reset`` only deletes a database marked as
demo data by this tooling.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
from datetime import datetime
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.api.contracts import CreateDecisionRequest, CreateEventRequest, FeedbackRequest
from app.domain.context import EventKind, PartyRole
from app.domain.intelligence import FeedbackReason, FeedbackVerdict
from app.services.engine import build_engine, build_provider
from app.services.reader import DatabaseReader
from app.services.seeding import CORE_FIXTURES, SeedSummary, seed_fixture_file
from app.services.workflow import Workflow
from app.settings import Settings
from app.store.database import Database
from app.store.repository import Repository


def settings_for(db: str | None) -> Settings:
    base = Settings.from_env()
    if db is None:
        return base
    path = Path(db).expanduser()
    if not path.is_absolute():
        path = Path.cwd() / path
    active = replace(base, db_path=path)
    active.validate()
    return active


@contextmanager
def workflow_for(database: Database, settings: Settings) -> Iterator[Workflow]:
    provider = build_provider(settings)
    engine_runtime = build_engine(settings, DatabaseReader(database), provider)
    connection = database.connect()
    try:
        yield Workflow(
            Repository(connection),
            engine_runtime=engine_runtime,
            provider_runtime=provider,
            settings=settings,
        )
    finally:
        connection.close()


def _aware(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        raise SystemExit("timestamp must include an offset, e.g. 2026-12-18T20:00:00-05:00")
    return parsed


def _print(value) -> None:
    if hasattr(value, "model_dump"):
        value = value.model_dump(mode="json")
    print(json.dumps(value, indent=2, sort_keys=True))


def cmd_init(args, database: Database) -> None:
    database.initialize()
    with database.transaction() as connection:
        repository = Repository(connection)
        summary = SeedSummary()
        for name in CORE_FIXTURES:
            summary = summary.merge(seed_fixture_file(repository, Path(name)))
    database.mark_as_demo()
    print(summary.describe())
    print(f"demo database ready: {database.path}")


def cmd_analyze(args, database: Database, settings: Settings) -> None:
    with workflow_for(database, settings) as workflow:
        payload, headers = workflow.create_decision(
            args.deal_id, CreateDecisionRequest(use_llm=False)
        )
        decision = payload.decision
        diff = workflow.repository.get_decision_diff(decision.id)
    print(f"decision: {decision.id}")
    print(f"engine_mode: {decision.engine_mode.value}")
    print(f"recommended: {decision.ranking.recommended_candidate_id}")
    print(f"weights_version: {decision.weights_version}")
    if diff:
        print(f"diff: {diff.change_kind.value if diff.change_kind else 'none'} - {diff.summary}")
    print(f"headers: {headers}")


def cmd_replay(args, database: Database, settings: Settings) -> None:
    text = args.text
    if args.text_file:
        text = Path(args.text_file).read_text(encoding="utf-8")
    if not text:
        raise SystemExit("provide --text or --text-file")
    request = CreateEventRequest(
        occurred_at=_aware(args.occurred_at),
        kind=EventKind(args.kind),
        source=args.source,
        actor=PartyRole(args.actor) if args.actor else None,
        raw_text=text,
        metadata={},
    )
    with workflow_for(database, settings) as workflow:
        payload, headers = workflow.create_event(args.deal_id, request)
    print(f"event: {payload.event.id}")
    print(f"state_hash: {payload.state.state_hash}")
    if payload.diff:
        print(
            f"diff: {payload.diff.change_kind.value if payload.diff.change_kind else 'none'}"
            f" - {payload.diff.summary}"
        )
        print(f"new_decision: {payload.diff.new_decision_id}")
    else:
        print("diff: none (no previous decision)")
    print(f"headers: {headers}")


def cmd_feedback(args, database: Database, settings: Settings) -> None:
    request = FeedbackRequest(
        verdict=FeedbackVerdict(args.verdict),
        reason_code=FeedbackReason(args.reason),
        note=args.note,
    )
    with workflow_for(database, settings) as workflow:
        payload, headers = workflow.submit_feedback(args.decision_id, request)
    print(f"feedback: {payload.feedback.id}")
    print(f"preferences: {payload.preferences.version}")
    print(f"next_decision: {payload.next_decision.id if payload.next_decision else 'none'}")
    if payload.diff:
        print(
            f"diff: {payload.diff.change_kind.value if payload.diff.change_kind else 'none'}"
            f" - {payload.diff.summary}"
        )
    print(f"headers: {headers}")


def cmd_show(args, database: Database) -> None:
    with database.connection() as connection:
        repository = Repository(connection)
        parties = repository.get_deal_with_parties(args.deal_id)
        if parties is None:
            raise SystemExit(f"deal {args.deal_id} not found")
        deal, creator, brand = parties
        print(f"deal: {deal.id} - {deal.title}")
        print(f"parties: {creator.name} x {brand.name}")
        print(f"stage/status: {deal.stage.value}/{deal.status.value}")
        revision = repository.latest_state_revision(deal.id)
        print(
            f"latest_state: revision={revision.revision_no if revision else 'none'} "
            f"hash={revision.state_hash if revision else 'none'}"
        )
        decisions = repository.list_decisions(deal.id, newest_first=True)
        print(f"decisions: {len(decisions)}")
        for decision in decisions[:5]:
            print(
                f"  - {decision.id} {decision.created_at.isoformat()} "
                f"mode={decision.engine_mode.value} "
                f"primary={decision.diagnosis.primary_code.value if decision.diagnosis.primary_code else 'none'} "
                f"recommended={decision.ranking.recommended_candidate_id}"
            )
        if args.decision_id:
            decision = repository.get_decision(args.decision_id)
            if decision is None:
                raise SystemExit(f"decision {args.decision_id} not found")
            _print(decision)
            diff = repository.get_decision_diff(decision.id)
            if diff:
                print("diff:")
                _print(diff)
        actions = repository.list_actions(deal.id)
        if actions:
            print("simulated action dispositions:")
            for action in actions:
                print(f"  - {action.id} {action.type} status={action.status}")


def cmd_reset(args, database: Database) -> None:
    database.reset_demo_database(confirmed=args.yes)
    print(f"demo database reset: {database.path}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--db", help="database path (default: ADI_DB_PATH or backend/adi.db)")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init", help="initialize a demo database with the core W0 fixtures")

    analyze = sub.add_parser("analyze", help="run the decision cycle")
    analyze.add_argument("--deal-id", required=True)

    replay = sub.add_parser("replay", help="ingest a simulated event and re-analyze")
    replay.add_argument("--deal-id", required=True)
    replay.add_argument("--occurred-at", required=True)
    replay.add_argument(
        "--kind", default=EventKind.EMAIL_INBOUND.value, choices=[item.value for item in EventKind]
    )
    replay.add_argument("--source", required=True)
    replay.add_argument("--actor", choices=[item.value for item in PartyRole])
    replay.add_argument("--text")
    replay.add_argument("--text-file")

    feedback = sub.add_parser("feedback", help="record manager feedback and re-rank")
    feedback.add_argument("--decision-id", required=True)
    feedback.add_argument(
        "--verdict", required=True, choices=[item.value for item in FeedbackVerdict]
    )
    feedback.add_argument(
        "--reason", required=True, choices=[item.value for item in FeedbackReason]
    )
    feedback.add_argument("--note")

    show = sub.add_parser("show", help="inspect a deal, its decisions and dispositions")
    show.add_argument("--deal-id", required=True)
    show.add_argument("--decision-id")

    reset = sub.add_parser("reset", help="delete a database marked as demo data")
    reset.add_argument("--yes", action="store_true")

    args = parser.parse_args(argv)
    settings = settings_for(args.db)
    database = Database(settings.db_path, busy_timeout_ms=settings.busy_timeout_ms)

    if args.command == "init":
        cmd_init(args, database)
    elif args.command == "analyze":
        cmd_analyze(args, database, settings)
    elif args.command == "replay":
        cmd_replay(args, database, settings)
    elif args.command == "feedback":
        cmd_feedback(args, database, settings)
    elif args.command == "show":
        cmd_show(args, database)
    elif args.command == "reset":
        cmd_reset(args, database)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
