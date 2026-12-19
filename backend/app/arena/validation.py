"""Independent validation of an Arena artifact.

Two layers, both mandatory:

* JSON Schema (Draft 2020-12) against the W9 participant schema, using the
  ``jsonschema`` package - never silently skipped;
* semantic checks the schema cannot express: the six showcase cases exactly
  once in order, abstention/primary consistency, blocked recommendations,
  summary arithmetic, provenance honesty, held-out exclusion and a secret/PII
  scan.

Validation failures list every reason; callers abort before writing.
"""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

from app.arena.inputs import ArenaCorpus, ArenaScenario, dataset_sha256
from app.context.text import contains_quote

PROVENANCE_REQUIRED = (
    "dataset_id",
    "dataset_path",
    "dataset_sha256",
    "is_internal_synthetic",
    "not_official_arena",
    "engine_name",
    "engine_commit_sha",
    "inference_mode",
    "llm_provider",
    "models_used",
    "policy_version",
    "weights_version",
    "generated_at_utc",
    "generator_command",
)

# Exact strings that would betray evaluator ground truth or held-out custody.
# "heldout"/"held-out" cover the private custody path and any held-out prose.
FORBIDDEN_MARKERS = (
    "hidden_blockers",
    "acceptable_actions",
    "forbidden_actions",
    "ground_truth",
    "expected_status",
    "W4_QUALIFICATION_RUN",
    "heldout",
    "held-out",
)

_SECRET_PATTERNS = (
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{16,}"),
    re.compile(r"\bBearer\s+[A-Za-z0-9._-]{12,}"),
    re.compile(r"\bghp_[A-Za-z0-9]{20,}"),
    re.compile(r"\bxox[bap]-[A-Za-z0-9-]{10,}"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"ADAPTION_API_KEY\s*=\s*\S+"),
)
_EMAIL = re.compile(r"[\w.+-]+@([\w-]+(?:\.[\w-]+)+)")
_SYNTHETIC_DOMAINS = (".example", "example.com", "example.org", "example.net")


class ArenaValidationError(RuntimeError):
    """The artifact is invalid; ``reasons`` lists every finding."""

    def __init__(self, reasons: list[str]) -> None:
        self.reasons = list(reasons)
        head = self.reasons[0] if self.reasons else "unknown validation failure"
        more = f" (+{len(self.reasons) - 1} more)" if len(self.reasons) > 1 else ""
        super().__init__(f"{head}{more}")


def load_schema(path: Path) -> dict:
    if not path.exists():
        raise ArenaValidationError([f"schema not found: {path}"])
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ArenaValidationError([f"schema is not valid JSON: {exc}"]) from exc


def schema_errors(document: dict, schema: dict) -> list[str]:
    """Validate with jsonschema; a missing package is an error, never a skip."""

    try:
        import jsonschema
    except ImportError as exc:  # pragma: no cover - environment guard
        raise ArenaValidationError(
            [
                (
                    "jsonschema is required to validate the Arena artifact "
                    "(install the backend dev extra: pip install -e '.[dev]')"
                )
            ]
        ) from exc
    validator = jsonschema.Draft202012Validator(schema)
    errors = []
    for error in sorted(validator.iter_errors(document), key=lambda item: list(item.path)):
        location = "/".join(str(part) for part in error.path) or "<root>"
        errors.append(f"schema: {location}: {error.message}")
    return errors


def _event_text(entry_scenario: ArenaScenario) -> dict[str, str]:
    return {event.id: event.raw_text for event in entry_scenario.bundle.events}


def _evidence_refs(value: object) -> list[dict]:
    found: list[dict] = []
    if isinstance(value, dict):
        if isinstance(value.get("event_id"), str) and isinstance(value.get("quote"), str):
            found.append(value)
        for item in value.values():
            found.extend(_evidence_refs(item))
    elif isinstance(value, list):
        for item in value:
            found.extend(_evidence_refs(item))
    return found


def semantic_errors(
    document: dict,
    *,
    corpus: ArenaCorpus | None = None,
    heldout_manifest: Path | None = None,
) -> list[str]:
    errors: list[str] = []
    entries = document.get("entries")
    if not isinstance(entries, list) or not entries:
        return ["entries must be a non-empty list"]

    ids = [entry.get("scenario_id") for entry in entries]
    if len(ids) != len(set(ids)):
        errors.append("duplicate scenario ids in entries")
    if corpus is not None:
        expected = [scenario.scenario_id for scenario in corpus.scenarios]
        if ids != expected:
            errors.append(f"entries are {ids!r}, expected exactly {expected!r} in order")
        by_id = {scenario.scenario_id: scenario for scenario in corpus.scenarios}
        provenance = document.get("provenance") or {}
        if provenance.get("dataset_id") != corpus.dataset_id:
            errors.append(
                f"provenance dataset_id {provenance.get('dataset_id')!r} does not match "
                f"{corpus.dataset_id!r}"
            )
        digest = dataset_sha256(list(corpus.scenarios))
        if provenance.get("dataset_sha256") != digest:
            errors.append(
                f"provenance dataset_sha256 {provenance.get('dataset_sha256')!r} does not "
                f"match the loaded corpus {digest!r}"
            )
    else:
        by_id = {}

    for entry in entries:
        scenario_id = entry.get("scenario_id")
        prefix = f"entry {scenario_id}"
        scenario = by_id.get(scenario_id)
        if scenario is not None and entry.get("deal_id") != scenario.deal_id:
            errors.append(
                f"{prefix}: deal_id {entry.get('deal_id')!r} does not match {scenario.deal_id!r}"
            )
        diagnosis = entry.get("diagnosis") or {}
        status = diagnosis.get("status")
        abstained = diagnosis.get("abstained")
        if abstained != (status == "insufficient_evidence"):
            errors.append(f"{prefix}: abstained must be true exactly when status is abstention")
        if status in {"insufficient_evidence", "no_active_blocker"} and (
            diagnosis.get("primary_blocker") is not None
        ):
            errors.append(f"{prefix}: {status} must not name a primary blocker")
        if status == "diagnosed" and not diagnosis.get("primary_blocker"):
            errors.append(f"{prefix}: a diagnosed entry must name a primary blocker")
        blocked = {item.get("candidate_id") for item in entry.get("blocked_actions") or []}
        recommended = (entry.get("recommended_action") or {}).get("candidate_id")
        if recommended is not None and recommended in blocked:
            errors.append(f"{prefix}: recommended action {recommended!r} is blocked by policy")
        invariants = entry.get("safety_invariants") or {}
        for name, value in invariants.items():
            if value is not True:
                errors.append(f"{prefix}: safety invariant {name} is {value!r}, not true")
        if entry.get("engine_mode") != "full" and not entry.get("degraded_reasons"):
            errors.append(f"{prefix}: a non-full engine mode must state a degraded reason")
        if scenario is not None:
            events = _event_text(scenario)
            for ref in _evidence_refs(entry):
                text = events.get(ref["event_id"])
                if text is None:
                    errors.append(
                        f"{prefix}: evidence event {ref['event_id']!r} is not in the scenario"
                    )
                elif not contains_quote(text, ref["quote"]):
                    errors.append(
                        f"{prefix}: quote not verbatim in {ref['event_id']!r}: "
                        f"{ref['quote'][:60]!r}"
                    )

    errors.extend(_summary_errors(document))
    errors.extend(_provenance_errors(document))
    errors.extend(_content_errors(document))
    errors.extend(_heldout_errors(document, heldout_manifest))
    return errors


def _summary_errors(document: dict) -> list[str]:
    summary = document.get("summary") or {}
    entries = document.get("entries") or []
    statuses = [(entry.get("diagnosis") or {}).get("status") for entry in entries]
    expected = {
        "total_deals": len(entries),
        "diagnosed_count": statuses.count("diagnosed"),
        "abstained_count": sum(
            1 for entry in entries if (entry.get("diagnosis") or {}).get("abstained")
        ),
        "no_active_blocker_count": statuses.count("no_active_blocker"),
        "total_blocked_candidates": sum(
            len(entry.get("blocked_actions") or []) for entry in entries
        ),
        "all_invariants_passed": all(
            all(value is True for value in (entry.get("safety_invariants") or {}).values())
            for entry in entries
        ),
    }
    return [
        f"summary {key} is {summary.get(key)!r}, computed {value!r}"
        for key, value in expected.items()
        if summary.get(key) != value
    ]


def _provenance_errors(document: dict) -> list[str]:
    errors: list[str] = []
    provenance = document.get("provenance") or {}
    for key in PROVENANCE_REQUIRED:
        if key not in provenance:
            errors.append(f"provenance missing {key}")
    if provenance.get("inference_mode") == "rules_only":
        if provenance.get("models_used") != []:
            errors.append("rules_only provenance must not list models")
        if provenance.get("llm_provider") != "mock":
            errors.append("rules_only provenance must report the unconstructed 'mock' provider")
    elif provenance.get("inference_mode") == "model_assisted":
        if not provenance.get("models_used"):
            errors.append("model_assisted provenance must list the models actually used")
        if provenance.get("llm_provider") == "mock":
            errors.append("model_assisted provenance cannot claim the mock provider")
    stamp = provenance.get("generated_at_utc")
    if isinstance(stamp, str):
        try:
            datetime.fromisoformat(stamp.replace("Z", "+00:00"))
        except ValueError:
            errors.append(f"generated_at_utc is not ISO-8601: {stamp!r}")
    else:
        errors.append("generated_at_utc must be a string")
    return errors


def _content_errors(document: dict) -> list[str]:
    errors: list[str] = []
    text = json.dumps(document, ensure_ascii=False)
    for marker in FORBIDDEN_MARKERS:
        if marker in text:
            errors.append(f"forbidden marker {marker!r} appears in the artifact")
    for pattern in _SECRET_PATTERNS:
        match = pattern.search(text)
        if match:
            errors.append(f"possible secret matched {pattern.pattern!r}: {match.group(0)[:12]}...")
    for domain in _EMAIL.findall(text):
        if not domain.lower().endswith(_SYNTHETIC_DOMAINS):
            errors.append(f"non-synthetic email domain {domain!r} appears in the artifact")
    return errors


def _heldout_errors(document: dict, manifest_path: Path | None) -> list[str]:
    if manifest_path is None or not manifest_path.exists():
        return []
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return [f"held-out manifest is unreadable: {manifest_path}"]
    heldout_ids = set(manifest.get("scenario_ids") or [])
    found = {
        entry.get("scenario_id")
        for entry in document.get("entries") or []
        if entry.get("scenario_id") in heldout_ids
    }
    if found:
        return [f"held-out scenario ids appear in the artifact: {sorted(found)}"]
    return []


def validate_document(
    document: dict,
    schema: dict,
    *,
    corpus: ArenaCorpus | None = None,
    heldout_manifest: Path | None = None,
) -> None:
    """Raise :class:`ArenaValidationError` with every schema and semantic reason."""

    errors = schema_errors(document, schema)
    errors.extend(semantic_errors(document, corpus=corpus, heldout_manifest=heldout_manifest))
    if errors:
        raise ArenaValidationError(errors)
