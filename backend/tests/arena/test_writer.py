"""Writer: atomic replacement, no clobbering, no temp leftovers."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.arena.writer import (
    ArenaWriteError,
    atomic_write_json,
    ensure_safe_target,
    serialize,
)

ARTIFACT = {
    "schema_kind": "participant_defined_not_official_ovo_schema",
    "schema_version": "tempo.arena.participant.v1",
    "entries": [],
}


def test_serialization_is_deterministic_and_utf8() -> None:
    first = serialize({"b": 1, "a": "caf\u00e9"})
    second = serialize({"b": 1, "a": "caf\u00e9"})
    assert first == second
    assert json.loads(first.decode("utf-8")) == {"b": 1, "a": "caf\u00e9"}
    assert first.endswith(b"\n")


def test_absent_target_is_writable(tmp_path: Path) -> None:
    ensure_safe_target(tmp_path / "answers.json")


def test_unrelated_file_is_not_overwritten(tmp_path: Path) -> None:
    target = tmp_path / "notes.json"
    target.write_text('{"todo": "something else"}', encoding="utf-8")
    with pytest.raises(ArenaWriteError, match="refusing to overwrite"):
        ensure_safe_target(target)
    assert json.loads(target.read_text(encoding="utf-8")) == {"todo": "something else"}


def test_invalid_json_target_is_not_overwritten(tmp_path: Path) -> None:
    target = tmp_path / "notes.json"
    target.write_text("not json", encoding="utf-8")
    with pytest.raises(ArenaWriteError, match="refusing to overwrite"):
        ensure_safe_target(target)


def test_previous_artifact_may_be_regenerated(tmp_path: Path) -> None:
    target = tmp_path / "answers.json"
    target.write_text(json.dumps(ARTIFACT), encoding="utf-8")
    ensure_safe_target(target)


def test_force_allows_any_file(tmp_path: Path) -> None:
    target = tmp_path / "notes.json"
    target.write_text("{}", encoding="utf-8")
    ensure_safe_target(target, force=True)


def test_directory_target_is_refused(tmp_path: Path) -> None:
    with pytest.raises(ArenaWriteError, match="not a file"):
        ensure_safe_target(tmp_path)


def test_atomic_write_creates_parents_and_returns_size(tmp_path: Path) -> None:
    target = tmp_path / "nested" / "answers.json"
    size = atomic_write_json(target, ARTIFACT)
    assert target.exists()
    assert size == target.stat().st_size
    assert json.loads(target.read_text(encoding="utf-8")) == ARTIFACT
    assert list(target.parent.glob("*.tmp")) == []


def test_failed_replace_keeps_the_previous_artifact(tmp_path: Path, monkeypatch) -> None:
    target = tmp_path / "answers.json"
    atomic_write_json(target, ARTIFACT)
    before = target.read_bytes()

    def broken_replace(source, destination):
        raise OSError("disk full")

    monkeypatch.setattr("app.arena.writer.os.replace", broken_replace)
    with pytest.raises(OSError, match="disk full"):
        atomic_write_json(target, {"schema_kind": "other"})
    assert target.read_bytes() == before
    assert list(tmp_path.glob("*.tmp")) == []
