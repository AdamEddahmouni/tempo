"""The coordination manifest must stay valid and enforce held-out custody."""

from __future__ import annotations

import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
MANIFEST = REPO_ROOT / "docs" / "workstreams.json"


def load_manifest() -> dict:
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def test_workstream_ids_are_unique_and_complete() -> None:
    manifest = load_manifest()
    ids = [workstream["id"] for workstream in manifest["workstreams"]]
    assert ids == [f"W{i}" for i in range(11)]


def test_heldout_corpus_is_owned_exclusively_by_w4() -> None:
    custody = load_manifest()["heldout_custody"]
    assert custody["owner"] == "W4"
    assert custody["development_data_owner"] == "W3"
    assert "never" in custody["rule"].lower()
    assert "W1" in custody["access"]
