"""Initialize and seed a local SQLite database.

Examples (from ``backend/``):

    python scripts/seed_db.py                       # core W0 fixtures into backend/adi.db
    python scripts/seed_db.py --db demo.db --demo   # dedicated, resettable demo database
    python scripts/seed_db.py --scenario-dir ../data/eval/generated/dev
    python scripts/seed_db.py --include-eval        # also load the illustrative eval report
    python scripts/seed_db.py --info
    python scripts/seed_db.py --reset-demo --yes    # only a database marked as demo

Seeding is idempotent.  No hidden ground truth is loaded from scenarios.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import replace
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.services.seeding import (
    CORE_FIXTURES,
    EVAL_FIXTURE,
    SeedSummary,
    classify_payload,
    scenario_files,
    seed_fixture_file,
    seed_payload,
)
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


def seed_path(database: Database, path: Path, *, include_eval: bool) -> SeedSummary:
    with database.transaction() as connection:
        return seed_fixture_file(Repository(connection), path, include_eval=include_eval)


def seed_scenario_file(database: Database, path: Path) -> SeedSummary:
    payload = json.loads(path.read_text(encoding="utf-8"))
    try:
        kind = classify_payload(payload)
    except ValueError:
        return SeedSummary(skipped=1, files=[f"{path.name}: unrecognised (skipped)"])
    if kind != "scenario_spec":
        return SeedSummary(skipped=1, files=[f"{path.name}: {kind} (not a scenario)"])
    with database.transaction() as connection:
        return seed_payload(Repository(connection), payload, source=path.name)


def print_info(database: Database) -> None:
    report = database.integrity_check()
    print(f"database: {database.path}")
    print(f"schema_version: {database.schema_version()}")
    print(f"integrity_ok: {report['ok']}")
    print(f"tables: {', '.join(report['tables'])}")
    if report["foreign_key_violations"]:
        print(f"foreign_key_violations: {report['foreign_key_violations']}")
    print(f"demo_database: {database.is_demo_database()}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--db", help="database path (default: ADI_DB_PATH or backend/adi.db)")
    parser.add_argument("--fixture", action="append", default=[], help="fixture file name or path")
    parser.add_argument("--all-fixtures", action="store_true", help="seed every core W0 fixture")
    parser.add_argument(
        "--scenario-dir", action="append", default=[], help="directory of ScenarioSpec JSON files"
    )
    parser.add_argument(
        "--include-eval", action="store_true", help="also seed the illustrative eval report fixture"
    )
    parser.add_argument(
        "--demo", action="store_true", help="mark this database as resettable demo data"
    )
    parser.add_argument(
        "--reset-demo", action="store_true", help="delete the demo database first (requires --yes)"
    )
    parser.add_argument("--yes", action="store_true", help="confirm the demo reset")
    parser.add_argument("--info", action="store_true", help="print database status and exit")
    args = parser.parse_args(argv)

    settings = settings_for(args.db)
    database = Database(settings.db_path, busy_timeout_ms=settings.busy_timeout_ms)

    if args.reset_demo:
        database.reset_demo_database(confirmed=args.yes)

    database.initialize()
    if args.info and not (args.fixture or args.all_fixtures or args.scenario_dir):
        print_info(database)
        return 0

    fixtures = list(args.fixture)
    if args.all_fixtures or (not fixtures and not args.scenario_dir):
        fixtures.extend(CORE_FIXTURES)
    if args.include_eval and EVAL_FIXTURE not in fixtures:
        fixtures.append(EVAL_FIXTURE)

    summary = SeedSummary()
    for name in fixtures:
        summary = summary.merge(seed_path(database, Path(name), include_eval=args.include_eval))
    for directory in args.scenario_dir:
        for path in scenario_files(Path(directory)):
            summary = summary.merge(seed_scenario_file(database, path))

    if args.demo:
        database.mark_as_demo()
    print(summary.describe())
    if summary.files:
        for item in summary.files:
            print(f"  - {item}")
    print_info(database)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
