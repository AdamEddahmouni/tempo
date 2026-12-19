"""Shared fixtures for the Arena exporter tests.

All tests use the public W3 showcase corpus only. Nothing here reads, copies or
references the private W4 held-out custody.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.arena.execution import ArenaInference
from app.arena.export import export_answers
from app.arena.inputs import ShowcaseInputAdapter

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_DIR.parent
SHOWCASE = PROJECT_ROOT / "data" / "eval" / "seeds" / "showcase"
SCHEMA_PATH = PROJECT_ROOT / "arena" / "schema" / "participant_arena_answers.schema.json"
HELDOUT_MANIFEST = PROJECT_ROOT / "data" / "eval" / "manifests" / "heldout_w4_v1.manifest.json"


@pytest.fixture(scope="session")
def showcase_dir() -> Path:
    return SHOWCASE


@pytest.fixture(scope="session")
def schema_path() -> Path:
    return SCHEMA_PATH


@pytest.fixture(scope="session")
def corpus(showcase_dir: Path):
    return ShowcaseInputAdapter().load(showcase_dir)


@pytest.fixture(scope="session")
def schema(schema_path: Path) -> dict:
    return json.loads(schema_path.read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def real_export(tmp_path_factory, showcase_dir: Path, schema_path: Path):
    output = tmp_path_factory.mktemp("arena") / "answers.json"
    return export_answers(
        input_path=showcase_dir,
        output_path=output,
        schema_path=schema_path,
        inference=ArenaInference.rules_only(),
        generator_command=("python -m app.cli arena --input data/eval/seeds/showcase --out <tmp>"),
        allow_dirty=True,
    )


@pytest.fixture(scope="session")
def document(real_export) -> dict:
    return real_export.document


@pytest.fixture()
def rules_only() -> ArenaInference:
    return ArenaInference.rules_only()
