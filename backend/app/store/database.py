"""SQLite lifecycle for W5: connections, initialization, migrations, integrity.

The canonical DDL is W0-owned (``schema.sql``).  W5 applies it, then applies its
own additive migrations from ``migrations/`` and records each applied migration
in ``schema_meta``.  Nothing here drops or rewrites user data: an incompatible
database is refused with an explicit error instead of being migrated
destructively.
"""

from __future__ import annotations

import hashlib
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from app.store import SCHEMA_PATH

SUPPORTED_SCHEMA_VERSION = 1
MIGRATIONS_DIR = Path(__file__).resolve().with_name("migrations")
DEMO_MARKER_KEY = "adi_demo_db"
MIGRATION_KEY_PREFIX = "migration:"


class DatabaseError(RuntimeError):
    """Base class for persistence lifecycle errors."""


class IncompatibleSchemaError(DatabaseError):
    """The database was created by an incompatible build."""


class UnsafeOperationError(DatabaseError):
    """A destructive operation was requested on a database that is not a demo DB."""


def _checksum(path: Path) -> str:
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


class Database:
    """A file-backed SQLite database with explicit connection ownership."""

    def __init__(self, path: Path | str, *, busy_timeout_ms: int = 5_000) -> None:
        self.path = Path(path)
        if str(self.path) == ":memory:":
            raise DatabaseError(
                "in-memory databases are not supported: each request owns its connection; "
                "use a temporary file instead"
            )
        self.busy_timeout_ms = busy_timeout_ms

    # -- connections -----------------------------------------------------

    def connect(self) -> sqlite3.Connection:
        if not self.path.parent.exists():
            self.path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(
            self.path,
            timeout=self.busy_timeout_ms / 1000,
            isolation_level=None,  # explicit transactions only
            # Each connection is owned by one request, but FastAPI runs a sync
            # dependency's setup and teardown on different worker threads, so the
            # close happens off the creating thread (W8: 500s under uvicorn).
            check_same_thread=False,
        )
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute(f"PRAGMA busy_timeout = {int(self.busy_timeout_ms)}")
        connection.execute("PRAGMA journal_mode = WAL")
        connection.execute("PRAGMA synchronous = NORMAL")
        return connection

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        connection = self.connect()
        try:
            yield connection
        finally:
            connection.close()

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """An immediate write transaction: commit on success, rollback on error."""
        connection = self.connect()
        try:
            connection.execute("BEGIN IMMEDIATE")
            try:
                yield connection
            except BaseException:
                connection.execute("ROLLBACK")
                raise
            connection.execute("COMMIT")
        finally:
            connection.close()

    # -- lifecycle -------------------------------------------------------

    def initialize(self) -> None:
        """Apply the canonical schema and W5 migrations idempotently."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as connection:
            self._verify_existing_version(connection)
            connection.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
            self._verify_existing_version(connection)
            self._apply_migrations(connection)
            missing = self._missing_core_tables(connection)
            if missing:
                raise IncompatibleSchemaError(
                    "canonical schema did not create expected tables: " + ", ".join(sorted(missing))
                )

    def _verify_existing_version(self, connection: sqlite3.Connection) -> None:
        exists = connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'schema_meta'"
        ).fetchone()
        if not exists:
            return
        row = connection.execute(
            "SELECT value FROM schema_meta WHERE key = 'schema_version'"
        ).fetchone()
        if row is None:
            return
        try:
            version = int(row[0])
        except (TypeError, ValueError) as exc:
            raise IncompatibleSchemaError(
                f"database schema_version {row[0]!r} is not an integer"
            ) from exc
        if version != SUPPORTED_SCHEMA_VERSION:
            raise IncompatibleSchemaError(
                f"database schema version {version} is not supported by this build "
                f"(expects {SUPPORTED_SCHEMA_VERSION}). Refusing to migrate destructively; "
                "use a compatible build or a fresh database."
            )

    @staticmethod
    def _missing_core_tables(connection: sqlite3.Connection) -> set[str]:
        expected = {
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
        present = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
            )
        }
        return expected - present

    def _apply_migrations(self, connection: sqlite3.Connection) -> None:
        if not MIGRATIONS_DIR.exists():
            return
        for migration in sorted(MIGRATIONS_DIR.glob("*.sql")):
            key = MIGRATION_KEY_PREFIX + migration.name
            checksum = _checksum(migration)
            row = connection.execute(
                "SELECT value FROM schema_meta WHERE key = ?", (key,)
            ).fetchone()
            if row is not None:
                if row[0] != checksum:
                    raise IncompatibleSchemaError(
                        f"migration {migration.name} was already applied with a different "
                        "checksum; refusing to continue with a modified migration"
                    )
                continue
            connection.executescript(migration.read_text(encoding="utf-8"))
            connection.execute(
                "INSERT INTO schema_meta (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (key, checksum),
            )

    # -- inspection ------------------------------------------------------

    def schema_version(self) -> int:
        with self.connection() as connection:
            row = connection.execute(
                "SELECT value FROM schema_meta WHERE key = 'schema_version'"
            ).fetchone()
            return int(row[0]) if row else 0

    def integrity_check(self) -> dict[str, object]:
        with self.connection() as connection:
            integrity = [row[0] for row in connection.execute("PRAGMA integrity_check")]
            foreign_keys = [tuple(row) for row in connection.execute("PRAGMA foreign_key_check")]
            tables = [
                row[0]
                for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table' "
                    "AND name NOT LIKE 'sqlite_%' ORDER BY name"
                )
            ]
        return {
            "ok": integrity == ["ok"] and not foreign_keys,
            "integrity": integrity,
            "foreign_key_violations": foreign_keys,
            "tables": tables,
        }

    # -- demo database safety -------------------------------------------

    def mark_as_demo(self) -> None:
        with self.transaction() as connection:
            connection.execute(
                "INSERT INTO schema_meta (key, value) VALUES (?, '1') "
                "ON CONFLICT(key) DO UPDATE SET value = '1'",
                (DEMO_MARKER_KEY,),
            )

    def is_demo_database(self) -> bool:
        if not self.path.exists():
            return False
        with self.connection() as connection:
            exists = connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'schema_meta'"
            ).fetchone()
            if not exists:
                return False
            row = connection.execute(
                "SELECT value FROM schema_meta WHERE key = ?", (DEMO_MARKER_KEY,)
            ).fetchone()
            return bool(row and row[0] == "1")

    def reset_demo_database(self, *, confirmed: bool) -> None:
        """Delete a *marked* demo database after explicit confirmation.

        A database that was not created through the demo tooling is refused, so
        this can never silently delete an arbitrary user database.
        """
        if not confirmed:
            raise UnsafeOperationError(
                "refusing to reset without explicit confirmation (pass --yes)"
            )
        if not self.is_demo_database():
            raise UnsafeOperationError(
                "refusing to reset: this database is not marked as a demo database. "
                "Use the demo tooling to create a dedicated demo database."
            )
        for suffix in ("", "-wal", "-shm"):
            Path(str(self.path) + suffix).unlink(missing_ok=True)
