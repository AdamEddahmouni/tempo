"""Canonical serialization and content hashing (W5-owned utility).

Deterministic JSON is required for stable storage, idempotency fingerprints and
state hashes.  The same bytes must be produced on every machine and run.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

from app.domain.context import DealState


def canonical_json(value: Any) -> str:
    """Stable JSON: sorted keys, compact separators, UTF-8 preserved."""
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        default=str,
    )


def canonical_sha256(value: Any) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def state_content_hash(state: DealState) -> str:
    """Content hash of a state, excluding volatile fields.

    ``reconstructed_at`` and ``state_hash`` are excluded so the same facts
    always yield the same hash.  This is a persistence identity fallback used
    when an engine does not provide its own hash; the engine's hash wins.
    """
    payload = state.model_dump(mode="json", exclude={"reconstructed_at", "state_hash"})
    return "state_" + canonical_sha256(payload)[:24]


def resolved_state_hash(state: DealState) -> str:
    return state.state_hash or state_content_hash(state)
