"""Isolation: no held-out access, no label leakage, no secrets in the artifact."""

from __future__ import annotations

import ast
import json
from pathlib import Path

from app.arena.validation import FORBIDDEN_MARKERS, _content_errors

BACKEND = Path(__file__).resolve().parents[2]
ARENA_PACKAGE = BACKEND / "app" / "arena"


def _arena_modules() -> list[Path]:
    return sorted(ARENA_PACKAGE.glob("*.py"))


def test_arena_code_never_imports_heldout_custody() -> None:
    for path in _arena_modules():
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            else:
                continue
            for name in names:
                assert "heldout" not in name.lower(), f"{path} imports {name}"


def test_arena_code_reads_no_environment() -> None:
    """No env var (including W4_QUALIFICATION_RUN) can change an Arena export."""

    for path in _arena_modules():
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute) and node.attr == "environ":
                raise AssertionError(f"{path} reads os.environ")
            if isinstance(node, ast.Call):
                target = node.func
                if isinstance(target, ast.Attribute) and target.attr in {
                    "getenv",
                    "getenvb",
                }:
                    raise AssertionError(f"{path} reads the environment")


def test_artifact_has_no_forbidden_markers(document) -> None:
    text = json.dumps(document, ensure_ascii=False)
    for marker in FORBIDDEN_MARKERS:
        assert marker not in text, marker


def test_artifact_has_no_secret_or_real_contact(document) -> None:
    assert _content_errors(document) == []


def test_artifact_provenance_is_explicitly_non_official(document) -> None:
    assert document["schema_kind"] == "participant_defined_not_official_ovo_schema"
    assert document["competition"]["official_arena_schema_available"] is False
    assert document["provenance"]["not_official_arena"] is True
    assert document["provenance"]["is_internal_synthetic"] is True


def test_showcase_corpus_contains_no_heldout_material(corpus) -> None:
    for scenario in corpus.scenarios:
        assert scenario.scenario_id.startswith("scn_show_")
        assert scenario.deal_id.startswith("deal_show_")
        payload = json.dumps(scenario.public_payload())
        assert "heldout" not in payload
        assert "held-out" not in payload
