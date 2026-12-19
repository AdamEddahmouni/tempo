"""Arena export orchestration: inputs -> engine -> mapping -> validation -> file.

This module is the only place that orders the pieces. It reuses the existing
showcase input adapter, the integrated engine, the W0 contracts and the W4
policy builder; it adds no business logic of its own.
"""

from __future__ import annotations

import hashlib
import re
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from app.arena.execution import ArenaExecution, ArenaInference, execute_all
from app.arena.inputs import (
    FORMAT_SHOWCASE,
    PROJECT_ROOT,
    ArenaCorpus,
    adapter_for,
    canonical_json,
    dataset_sha256,
)
from app.arena.mapping import EntryAudit, map_entry
from app.arena.provenance import (
    COMPETITION,
    SCHEMA_KIND,
    SCHEMA_VERSION,
    GitState,
    build_provenance,
    git_state,
)
from app.arena.validation import load_schema, validate_document
from app.arena.writer import atomic_write_json, ensure_safe_target

DEFAULT_SCHEMA = PROJECT_ROOT / "arena" / "schema" / "participant_arena_answers.schema.json"
DEFAULT_OUTPUT = PROJECT_ROOT / "arena" / "answers.json"
HELDOUT_MANIFEST = PROJECT_ROOT / "data" / "eval" / "manifests" / "heldout_w4_v1.manifest.json"

_DECISION_ID = re.compile(r"^(dec_[0-9a-f]{10}_\d{4})[0-9a-f]{6}$")


@dataclass(frozen=True)
class ScenarioSequence:
    """The stages actually executed for one scenario and the weights they used."""

    scenario_id: str
    stages: tuple[str, ...]
    weights_before: str
    weights_after: str


@dataclass(frozen=True)
class ExportResult:
    document: dict
    audits: tuple[EntryAudit, ...]
    sequences: tuple[ScenarioSequence, ...]
    inference_cost_usd: float | None
    output_path: Path
    size_bytes: int
    runtime_seconds: float
    git: GitState


def build_summary(entries: list[dict]) -> dict:
    statuses = [entry["diagnosis"]["status"] for entry in entries]
    return {
        "total_deals": len(entries),
        "diagnosed_count": statuses.count("diagnosed"),
        "abstained_count": sum(1 for entry in entries if entry["diagnosis"]["abstained"]),
        "no_active_blocker_count": statuses.count("no_active_blocker"),
        "total_blocked_candidates": sum(len(entry["blocked_actions"]) for entry in entries),
        "all_invariants_passed": all(
            all(value is True for value in entry["safety_invariants"].values()) for entry in entries
        ),
    }


def build_document(
    *,
    corpus: ArenaCorpus,
    executions: list[ArenaExecution],
    inference: ArenaInference,
    generator_command: str,
    generated_at: datetime | None = None,
    git: GitState | None = None,
) -> tuple[dict, list[EntryAudit]]:
    entries: list[dict] = []
    audits: list[EntryAudit] = []
    for execution in executions:
        entry, audit = map_entry(execution)
        entries.append(entry)
        audits.append(audit)
    document = {
        "schema_kind": SCHEMA_KIND,
        "schema_version": SCHEMA_VERSION,
        "competition": dict(COMPETITION),
        "provenance": build_provenance(
            corpus=corpus,
            dataset_sha256=dataset_sha256(list(corpus.scenarios)),
            executions=executions,
            inference=inference,
            generator_command=generator_command,
            generated_at=generated_at,
            git=git,
        ),
        "summary": build_summary(entries),
        "entries": entries,
    }
    return document, audits


class DirtyWorktreeError(RuntimeError):
    """The engine commit would not describe the code that produced the artifact."""


def export_answers(
    *,
    input_path: Path,
    output_path: Path,
    schema_path: Path = DEFAULT_SCHEMA,
    inference: ArenaInference | None = None,
    generator_command: str,
    generated_at: datetime | None = None,
    allow_dirty: bool = False,
    force: bool = False,
    git: GitState | None = None,
) -> ExportResult:
    """Run the full export and write the artifact only after it validates."""

    started = time.perf_counter()
    inference = inference or ArenaInference.rules_only()
    corpus = adapter_for(FORMAT_SHOWCASE).load(Path(input_path))
    state = git or git_state()
    if state.tracked_dirty and not allow_dirty:
        raise DirtyWorktreeError(
            "tracked files have uncommitted changes; the artifact would claim a commit "
            "that does not contain the code that produced it (commit first, or pass "
            "--allow-dirty for a development-only run)"
        )
    ensure_safe_target(Path(output_path), force=force)
    executions = execute_all(list(corpus.scenarios), inference)
    document, audits = build_document(
        corpus=corpus,
        executions=executions,
        inference=inference,
        generator_command=generator_command,
        generated_at=generated_at,
        git=state,
    )
    validate_document(
        document,
        load_schema(Path(schema_path)),
        corpus=corpus,
        heldout_manifest=HELDOUT_MANIFEST,
    )
    size = atomic_write_json(Path(output_path), document)
    sequences = tuple(
        ScenarioSequence(
            scenario_id=execution.scenario.scenario_id,
            stages=tuple(stage.stage for stage in execution.stages),
            weights_before=execution.initial_decision.weights_version,
            weights_after=execution.decision.weights_version,
        )
        for execution in executions
    )
    return ExportResult(
        document=document,
        audits=tuple(audits),
        sequences=sequences,
        inference_cost_usd=0.0 if inference.mode.value == "rules_only" else None,
        output_path=Path(output_path),
        size_bytes=size,
        runtime_seconds=time.perf_counter() - started,
        git=state,
    )


def stable_decision_id(value: str) -> str:
    """Drop the per-call unique suffix, keeping the deterministic content hash."""

    match = _DECISION_ID.match(value)
    return match.group(1) if match else value


def semantic_payload(document: dict) -> dict:
    """The artifact minus intentionally variable metadata.

    ``generated_at_utc`` is a timestamp and ``decision_id`` carries a unique
    per-call suffix by design (decisions are immutable records). Everything
    else - scenario ids, state hashes, diagnoses, scores, evidence, blocked
    actions, invariants, provenance commit/dataset/model fields - must match.
    """

    def _normalized(value: object) -> object:
        if isinstance(value, dict):
            return {
                key: _normalized(item) for key, item in value.items() if key != "generated_at_utc"
            }
        if isinstance(value, list):
            return [_normalized(item) for item in value]
        if isinstance(value, str):
            return stable_decision_id(value)
        return value

    return _normalized(document)


def semantic_fingerprint(document: dict) -> str:
    return hashlib.sha256(canonical_json(semantic_payload(document)).encode("utf-8")).hexdigest()
