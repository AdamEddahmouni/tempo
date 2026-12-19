"""Atomic artifact writing: a failed run never leaves a half-written answer file.

The validated document is serialized first, written to a temporary file in the
destination directory, flushed to disk, and only then moved over the target with
``os.replace`` (atomic on the same filesystem, and on Windows). Any failure
removes the temporary file and leaves the previous artifact untouched.
"""

from __future__ import annotations

import json
import os
import tempfile
from contextlib import suppress
from pathlib import Path

from app.arena.provenance import SCHEMA_KIND


class ArenaWriteError(RuntimeError):
    """The output target is unsafe or could not be written atomically."""


def ensure_safe_target(path: Path, *, force: bool = False) -> None:
    """Refuse to clobber a file that is not a previous Arena artifact."""

    if not path.exists():
        return
    if not path.is_file():
        raise ArenaWriteError(f"output path exists and is not a file: {path}")
    if force:
        return
    try:
        existing = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        raise ArenaWriteError(
            f"{path} exists and is not a JSON Arena artifact; refusing to overwrite it "
            "(pass --force only if that is really intended)"
        ) from None
    if not isinstance(existing, dict) or existing.get("schema_kind") != SCHEMA_KIND:
        raise ArenaWriteError(
            f"{path} exists but is not a participant-defined Tempo Arena artifact; "
            "refusing to overwrite it (pass --force only if that is really intended)"
        )


def serialize(document: dict) -> bytes:
    return (json.dumps(document, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def atomic_write_json(path: Path, document: dict) -> int:
    """Write ``document`` to ``path`` atomically; return the byte count."""

    payload = serialize(document)
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temp_name = tempfile.mkstemp(
        prefix=f".{path.name}.", suffix=".tmp", dir=path.parent
    )
    temp_path = Path(temp_name)
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_path, path)
    except BaseException:
        with suppress(OSError):
            temp_path.unlink()
        raise
    return len(payload)
