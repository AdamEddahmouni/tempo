"""W8 reproducible showcase demo: real engine, real persistence, public W3 data.

Examples (from ``backend/``):

    python scripts/w8_showcase.py seed --db demo.db            # 6 showcase deals, revisions held back
    python scripts/w8_showcase.py held                     # list the held-back events
    python scripts/w8_showcase.py post-held --db demo.db --deal-id deal_show_003

``seed`` marks the database as demo data, so ``python scripts/seed_db.py --db demo.db
--reset-demo --yes`` (W5) can delete it. ``post-held`` replays held-back events through
the same Workflow the API uses (factual re-evaluation, scenario B). Equivalently, start
the API on the same database and POST the bodies ``held`` prints to
``/api/deals/{deal_id}/events``, or paste the text into the UI.

Nothing is sent anywhere: every action stays a simulated proposal. With no
ADAPTION_API_KEY the engine runs rules-only and says so on every decision.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import replace
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.api.contracts import CreateEventRequest
from app.integration.showcase import event_request_payload, load_showcase, seed_showcase
from app.services.engine import build_engine, build_provider
from app.services.reader import DatabaseReader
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


def cmd_seed(database: Database) -> None:
    database.initialize()
    with database.transaction() as connection:
        seeded = seed_showcase(Repository(connection))
    database.mark_as_demo()
    print(f"seeded {len(seeded.deals)} showcase deals, {seeded.events_seeded} new events")
    for deal_id, events in seeded.held_back.items():
        print(f"  held back for {deal_id}: {', '.join(e.id for e in events)}")
    print(f"demo database ready: {database.path}")


def held_events() -> dict[str, list]:
    held: dict[str, list] = {}
    for bundle, index in load_showcase():
        if index is not None and 0 < index < len(bundle.events):
            held[bundle.deal.id] = bundle.events[index:]
    return held


def cmd_held() -> None:
    payload = {
        deal_id: [event_request_payload(e) for e in events]
        for deal_id, events in held_events().items()
    }
    print(json.dumps(payload, indent=2))


def cmd_post_held(database: Database, settings: Settings, deal_id: str) -> None:
    events = held_events().get(deal_id)
    if not events:
        raise SystemExit(f"no held-back events for {deal_id}")
    provider = build_provider(settings)
    runtime = build_engine(settings, DatabaseReader(database), provider)
    connection = database.connect()
    try:
        workflow = Workflow(
            Repository(connection),
            engine_runtime=runtime,
            provider_runtime=provider,
            settings=settings,
        )
        for event in events:
            request = CreateEventRequest.model_validate(event_request_payload(event))
            payload, headers = workflow.create_event(deal_id, request)
            print(f"event {payload.event.id}: reanalysis={headers.get('X-ADI-Reanalysis')}")
            if payload.diff is None:
                print("  no previous decision: analyze the deal first to see a diff")
                continue
            diff = payload.diff
            print(f"  change_kind: {diff.change_kind.value if diff.change_kind else 'none'}")
            print(f"  weights: {diff.weights_version_before} -> {diff.weights_version_after}")
            print(f"  {diff.summary}")
    finally:
        connection.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("seed", "post-held"):
        command = sub.add_parser(name)
        command.add_argument("--db", help="database path (default: ADI_DB_PATH or backend/adi.db)")
        if name == "post-held":
            command.add_argument("--deal-id", required=True)
    sub.add_parser("held")
    args = parser.parse_args(argv)

    if args.command == "held":
        cmd_held()
        return 0
    settings = settings_for(args.db)
    database = Database(settings.db_path, busy_timeout_ms=settings.busy_timeout_ms)
    if args.command == "seed":
        cmd_seed(database)
    else:
        database.initialize()
        cmd_post_held(database, settings, args.deal_id)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
