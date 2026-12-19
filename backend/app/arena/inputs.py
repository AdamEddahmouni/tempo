"""Input adapters for the participant-defined Arena export.

The only adapter implemented today reads the public W3 showcase corpus
(``data/eval/seeds/showcase``). It is deliberately narrow:

* the showcase index supplies ids and order;
* each ``bundles/<id>.json`` file supplies parties, deal and events;
* each ``scenario_specs/<id>.json`` file contributes exactly three protocol
  fields - ``constraints`` (turned into W0 policies by W4's public builder),
  ``revision_event_index`` and ``feedback_event``.

Expected labels (hidden blockers, acceptable/forbidden actions, expected
status, facts) and ``ground_truth_meta`` are never read into the adapter
model. A future official Arena input format can implement
:class:`ArenaInputAdapter` without touching the engine or the output mapper.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from app.domain.context import DealBundle
from app.domain.intelligence import ActionType, FeedbackReason, FeedbackVerdict, Policy
from app.eval.policies import build_policies_from_constraints

PROJECT_ROOT = Path(__file__).resolve().parents[3]
SHOWCASE_DIR = PROJECT_ROOT / "data" / "eval" / "seeds" / "showcase"
SHOWCASE_INDEX = SHOWCASE_DIR / "showcase_index.json"

# The only scenario-spec fields the adapter may read. Everything else in that
# file is evaluator ground truth and stays out of the export.
PROTOCOL_KEYS = ("constraints", "revision_event_index", "feedback_event")
FEEDBACK_KEYS = ("verdict", "reason_code", "note", "target_action")

FORMAT_SHOWCASE = "w3-showcase"


class ArenaInputError(RuntimeError):
    """The Arena input corpus is missing, malformed or not the expected dataset."""


@dataclass(frozen=True)
class FeedbackEvent:
    """The manager feedback a feedback stage legitimately delivers."""

    verdict: FeedbackVerdict
    reason_code: FeedbackReason
    note: str | None = None
    target_action: ActionType | None = None

    def public_payload(self) -> dict:
        return {
            "verdict": self.verdict.value,
            "reason_code": self.reason_code.value,
            "note": self.note,
            "target_action": self.target_action.value if self.target_action else None,
        }


@dataclass(frozen=True)
class ArenaScenario:
    """One Arena case: public inputs plus the legitimate stage protocol."""

    scenario_id: str
    deal_id: str
    showcase_order: int
    bundle: DealBundle
    policies: tuple[Policy, ...]
    revision_event_index: int | None = None
    feedback: FeedbackEvent | None = None

    def public_payload(self) -> dict:
        """Everything the engine may see, in canonical form (used for the digest)."""

        return {
            "scenario_id": self.scenario_id,
            "deal_id": self.deal_id,
            "showcase_order": self.showcase_order,
            "bundle": self.bundle.model_dump(mode="json"),
            "policies": [policy.model_dump(mode="json") for policy in self.policies],
            "revision_event_index": self.revision_event_index,
            "feedback_event": self.feedback.public_payload() if self.feedback else None,
        }


@dataclass(frozen=True)
class ArenaCorpus:
    """A loaded Arena input set: its public identity plus the scenarios."""

    dataset_id: str
    root: Path
    scenarios: tuple[ArenaScenario, ...]

    @property
    def index_path(self) -> Path:
        return self.root / "showcase_index.json"


class ArenaInputAdapter(Protocol):
    """Boundary a future official Arena input format implements."""

    format_id: str

    def load(self, path: Path) -> ArenaCorpus: ...


def canonical_json(payload: object) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def dataset_sha256(scenarios: list[ArenaScenario]) -> str:
    """SHA-256 over the canonical public payload of every scenario.

    The digest covers only what the engine legitimately sees, so it is stable
    under changes to hidden labels and impossible to use for label recovery.
    """

    ordered = sorted(scenarios, key=lambda scenario: scenario.scenario_id)
    return hashlib.sha256(
        canonical_json([s.public_payload() for s in ordered]).encode("utf-8")
    ).hexdigest()


def repo_relative(path: Path, root: Path = PROJECT_ROOT) -> str:
    """A POSIX-style repository-relative path when possible, else the absolute one."""

    resolved = path.resolve()
    try:
        return resolved.relative_to(root.resolve()).as_posix()
    except ValueError:
        return resolved.as_posix()


def _read_json(path: Path) -> dict:
    if not path.exists():
        raise ArenaInputError(f"missing Arena input file: {path}")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ArenaInputError(f"invalid JSON in {path}: {exc}") from exc
    if not isinstance(payload, dict):
        raise ArenaInputError(f"expected a JSON object in {path}")
    return payload


def resolve_showcase_dir(path: Path) -> Path:
    """Accept the showcase directory or its ``showcase_index.json`` file."""

    if path.is_dir():
        return path
    if path.is_file() and path.name == "showcase_index.json":
        return path.parent
    raise ArenaInputError(
        f"--input must be the showcase directory or its showcase_index.json (got {path})"
    )


class ShowcaseInputAdapter:
    """Reads the six public W3 showcase deals without touching their labels."""

    format_id = FORMAT_SHOWCASE

    def load(self, path: Path) -> ArenaCorpus:
        root = resolve_showcase_dir(path)
        index = _read_json(root / "showcase_index.json")
        dataset_id = index.get("dataset_id")
        if not isinstance(dataset_id, str) or not dataset_id:
            raise ArenaInputError("showcase index has no dataset_id")
        if index.get("is_internal_synthetic") is not True:
            raise ArenaInputError("showcase index must declare is_internal_synthetic=true")
        if index.get("not_official_arena") is not True:
            raise ArenaInputError("showcase index must declare not_official_arena=true")
        raw_scenarios = index.get("scenarios")
        if not isinstance(raw_scenarios, list) or not raw_scenarios:
            raise ArenaInputError("showcase index has no scenarios")

        scenarios: list[ArenaScenario] = []
        seen_ids: set[str] = set()
        seen_deals: set[str] = set()
        for position, raw in enumerate(raw_scenarios, start=1):
            if not isinstance(raw, dict):
                raise ArenaInputError("showcase index scenario entries must be objects")
            scenario_id = raw.get("scenario_id")
            deal_id = raw.get("deal_id")
            order = raw.get("showcase_order", position)
            if not isinstance(scenario_id, str) or not scenario_id:
                raise ArenaInputError("showcase index entry without a scenario_id")
            if not isinstance(deal_id, str) or not deal_id:
                raise ArenaInputError(f"{scenario_id}: showcase index entry without a deal_id")
            if not isinstance(order, int) or order < 1:
                raise ArenaInputError(f"{scenario_id}: invalid showcase_order {order!r}")
            if scenario_id in seen_ids:
                raise ArenaInputError(f"duplicate scenario id in showcase index: {scenario_id}")
            if deal_id in seen_deals:
                raise ArenaInputError(f"duplicate deal id in showcase index: {deal_id}")
            seen_ids.add(scenario_id)
            seen_deals.add(deal_id)

            bundle_path = root / "bundles" / f"{scenario_id}.json"
            bundle = DealBundle.model_validate(_read_json(bundle_path))
            if bundle.deal.id != deal_id:
                raise ArenaInputError(
                    f"{scenario_id}: index deal_id {deal_id!r} does not match bundle "
                    f"deal {bundle.deal.id!r}"
                )

            spec = _read_json(root / "scenario_specs" / f"{scenario_id}.json")
            # Only the protocol fields are read; labels stay in the file.
            constraints = [str(item) for item in spec.get("constraints") or []]
            policies = tuple(build_policies_from_constraints(constraints))
            revision = spec.get("revision_event_index")
            if revision is not None and (not isinstance(revision, int) or revision < 0):
                raise ArenaInputError(f"{scenario_id}: invalid revision_event_index {revision!r}")
            feedback = _feedback(scenario_id, spec.get("feedback_event"))
            if revision is not None and len(bundle.events) <= revision:
                raise ArenaInputError(
                    f"{scenario_id}: revision_event_index {revision} is outside the "
                    f"{len(bundle.events)} events"
                )
            scenarios.append(
                ArenaScenario(
                    scenario_id=scenario_id,
                    deal_id=deal_id,
                    showcase_order=order,
                    bundle=bundle,
                    policies=policies,
                    revision_event_index=revision,
                    feedback=feedback,
                )
            )

        scenarios.sort(key=lambda scenario: (scenario.showcase_order, scenario.scenario_id))
        orders = [scenario.showcase_order for scenario in scenarios]
        if len(orders) != len(set(orders)):
            raise ArenaInputError("duplicate showcase_order values in the showcase index")
        return ArenaCorpus(dataset_id=dataset_id, root=root, scenarios=tuple(scenarios))


def _feedback(scenario_id: str, raw: object) -> FeedbackEvent | None:
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise ArenaInputError(f"{scenario_id}: feedback_event must be an object")
    unknown = sorted(set(raw) - set(FEEDBACK_KEYS))
    if unknown:
        # Do not silently ingest fields the format does not define.
        raise ArenaInputError(f"{scenario_id}: unsupported feedback_event keys {unknown}")
    try:
        verdict = FeedbackVerdict(raw.get("verdict"))
        reason = FeedbackReason(raw.get("reason_code"))
    except ValueError as exc:
        raise ArenaInputError(f"{scenario_id}: invalid feedback_event: {exc}") from exc
    target = raw.get("target_action")
    return FeedbackEvent(
        verdict=verdict,
        reason_code=reason,
        note=raw.get("note"),
        target_action=ActionType(target) if target else None,
    )


def adapter_for(format_id: str) -> ArenaInputAdapter:
    if format_id == FORMAT_SHOWCASE:
        return ShowcaseInputAdapter()
    raise ArenaInputError(
        f"unknown Arena input format {format_id!r}; supported: {FORMAT_SHOWCASE!r} "
        "(a future official format must implement ArenaInputAdapter)"
    )
