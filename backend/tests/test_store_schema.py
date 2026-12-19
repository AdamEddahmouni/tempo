"""The canonical SQLite schema must apply cleanly and expose the agreed tables."""

from __future__ import annotations

import sqlite3

from app.store import SCHEMA_PATH

EXPECTED_TABLES = {
    "schema_meta",
    "creators",
    "brands",
    "deals",
    "events",
    "claims",
    "evidence_refs",
    "dependencies",
    "commitments",
    "decisions",
    "actions",
    "feedback",
    "preferences",
    "preference_snapshots",
    "policies",
    "eval_runs",
}


def test_schema_applies_with_foreign_keys() -> None:
    connection = sqlite3.connect(":memory:")
    try:
        connection.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
            )
        }
        assert tables == EXPECTED_TABLES
        version = connection.execute(
            "SELECT value FROM schema_meta WHERE key = 'schema_version'"
        ).fetchone()[0]
        assert version == "1"
        assert connection.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    finally:
        connection.close()
