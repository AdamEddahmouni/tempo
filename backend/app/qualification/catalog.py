"""Qualification stages, call counts and cost estimates.

All costs are **estimates** built from measured W7 Phase A/B2 token profiles and
the published price table. They are not quotes. The authoritative spend record
is the Adaption usage ledger, cross-checked after each run.

Call model of the integrated engine (verified against the pinned W8 code):

* one model-assisted decision cycle makes 3 consecutive calls:
  ``EXTRACT_CLAIMS`` -> ``DIAGNOSE`` -> ``PROPOSE_ACTIONS``;
* a revision stage reruns the cycle (3 more calls);
* a feedback stage re-ranks the existing candidates (no model call);
* ``EXPLAIN`` is configured but never called by the integrated engine.

Corpus counts are read from the public W3 dev/showcase manifests in the pinned
W8 checkout (dev 64 scenarios / 79 stages / 74 decision cycles; showcase
6 scenarios / 8 stages / 7 decision cycles).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.qualification.pricing import (
    cost_usd,
    role_models_for_stage,
)

CATALOG_VERSION = "w7_integrated_catalog_v1"
CONSERVATIVE_MULTIPLIER = 1.5  # +50% for one repair attempt / normal retry noise
WORST_CASE_MULTIPLIER = 4.0  # repair + one transport retry, every call at its ceiling

DEV_SCENARIOS = 64
DEV_STAGES = 79
DEV_LLM_CYCLES = 74  # 64 initial + 10 revision stages; feedback stages reuse candidates
DEV_REVISION_SCENARIOS = 10
DEV_FEEDBACK_SCENARIOS = 5

SHOWCASE_SCENARIOS = 6
SHOWCASE_STAGES = 8
SHOWCASE_LLM_CYCLES = 7  # 6 initial + 1 revision; feedback stage reuses candidates
SHOWCASE_REVISION_SCENARIOS = 1
SHOWCASE_FEEDBACK_SCENARIOS = 1

# W4 owns the held-out split. These are planning estimates only, from the
# public protocol (29 scenarios); W7 never reads held-out data.
HELDOUT_SCENARIOS = 29
HELDOUT_STAGES_EST = 36
HELDOUT_LLM_CYCLES_EST = 34

# (input_tokens, output_tokens, max_output_tokens) per call, ESTIMATES.
# Extraction/diagnosis/proposal figures are conservative uplifts of the W7
# Phase B2 dev means (diagnose 431/167, propose 321/61) and Phase A/B fixture
# runs; single-prompt figures cover the full JSON stage payload.
CALL_TOKEN_PROFILES: dict[tuple[str, str], tuple[int, int, int]] = {
    # Phase 4B: extraction uses a bounded context-sensitive output budget
    # (1000..2000 tokens, min(2000, max(1000, 700 + 180 * events))); the
    # profile uses the upper bound as its ceiling. Diagnosis and proposals have
    # tighter prompts/schemas; means are from Phase 4B dev runs.
    ("extract_claims", "gemma-4-31b-it"): (1400, 450, 2000),
    ("diagnose", "gemma-4-31b-it"): (1600, 200, 900),
    # DeepSeek reasoning floors are role-specific in the provider
    # (extract 4500, diagnose 4000, propose 5000). Stage D/single-prompt use the
    # diagnose floor; Stage D remains conditional and was not run in Phase 4B.
    ("diagnose", "deepseek-v4.1-flash-1017"): (1600, 1800, 4000),
    ("propose_actions", "gemma-4-31b-it"): (2200, 500, 900),
    ("diagnose_single_prompt", "gemma-4-31b-it"): (2500, 600, 1200),
    ("diagnose_single_prompt", "deepseek-v4.1-flash-1017"): (2500, 1800, 4000),
}


@dataclass(frozen=True)
class TokenLine:
    role: str
    model: str
    calls: int
    input_tokens: int
    output_tokens: int
    max_output_tokens: int

    @property
    def total_input_tokens(self) -> int:
        return self.calls * self.input_tokens

    @property
    def total_output_tokens(self) -> int:
        return self.calls * self.output_tokens

    @property
    def total_output_ceiling_tokens(self) -> int:
        return self.calls * self.max_output_tokens

    def estimated_cost_usd(self) -> float:
        return cost_usd(self.model, self.total_input_tokens, self.total_output_tokens)

    def worst_case_cost_usd(self) -> float:
        ceiling = cost_usd(self.model, self.total_input_tokens, self.total_output_ceiling_tokens)
        return ceiling * WORST_CASE_MULTIPLIER

    def to_dict(self) -> dict[str, Any]:
        return {
            "role": self.role,
            "model": self.model,
            "calls": self.calls,
            "input_tokens_per_call": self.input_tokens,
            "output_tokens_per_call": self.output_tokens,
            "max_output_tokens": self.max_output_tokens,
            "total_input_tokens": self.total_input_tokens,
            "total_output_tokens": self.total_output_tokens,
            "total_output_ceiling_tokens": self.total_output_ceiling_tokens,
            "estimated_cost_usd": round(self.estimated_cost_usd(), 6),
            "worst_case_cost_usd": round(self.worst_case_cost_usd(), 6),
        }


@dataclass(frozen=True)
class ConditionSpec:
    key: str
    label: str
    kind: str  # rules | mock | tempo_model_assisted | single_prompt
    live: bool
    method: str  # dev_runner / gate method key


@dataclass(frozen=True)
class StageSpec:
    id: str
    title: str
    corpus: str
    dataset_id: str
    scenarios: int
    stages: int
    llm_cycles: int
    cap_credits: float
    w7_executes: bool
    conditions: tuple[ConditionSpec, ...]
    selection: tuple[str, ...] = ()
    notes: str = ""
    retry_allowance: float = 0.5


_TEMPO_MODEL_ASSISTED = ConditionSpec(
    key="tempo_model_assisted",
    label="Integrated Tempo, model-assisted",
    kind="tempo_model_assisted",
    live=True,
    method="tempo_model_assisted",
)
_TEMPO_RULES = ConditionSpec(
    key="tempo_rules",
    label="Integrated Tempo, deterministic rules-only",
    kind="rules",
    live=False,
    method="tempo_rules",
)
_TEMPO_MOCK = ConditionSpec(
    key="tempo_mock",
    label="Integrated Tempo, deterministic mock (test double, offline)",
    kind="mock",
    live=False,
    method="tempo_mock",
)
_W4_RULES = ConditionSpec(
    key="rules_only",
    label="W4 rules-only baseline",
    kind="rules",
    live=False,
    method="rules_only",
)
_SINGLE_PROMPT_MOCK = ConditionSpec(
    key="llm_single_prompt_mock",
    label="W4 single-prompt baseline, mock (infrastructure only)",
    kind="mock",
    live=False,
    method="llm_single_prompt_mock",
)
_SINGLE_PROMPT_LIVE = ConditionSpec(
    key="llm_single_prompt_live",
    label="W4 single-prompt baseline, live (matched model)",
    kind="single_prompt",
    live=True,
    method="llm_single_prompt_live",
)

STAGES: dict[str, StageSpec] = {
    "A": StageSpec(
        id="A",
        title="Minimal integrated model-assisted smoke test",
        corpus="showcase",
        dataset_id="w3_showcase_v1",
        scenarios=SHOWCASE_SCENARIOS,
        stages=SHOWCASE_STAGES,
        llm_cycles=SHOWCASE_LLM_CYCLES,
        cap_credits=2.0,
        w7_executes=True,
        conditions=(_TEMPO_RULES, _TEMPO_MODEL_ASSISTED),
        selection=(
            "Full W3 showcase split: scn_show_001..006",
            "Includes revision (003), feedback (004), abstention (005), injection (006)",
        ),
        notes="Runs the whole showcase split so W4's no-exclusion rule holds; reported separately from dev.",
    ),
    "B": StageSpec(
        id="B",
        title="Representative development-case qualification",
        corpus="dev",
        dataset_id="w3_dev_corpus_v1",
        scenarios=DEV_SCENARIOS,
        stages=DEV_STAGES,
        llm_cycles=DEV_LLM_CYCLES,
        cap_credits=10.0,
        w7_executes=True,
        conditions=(_TEMPO_RULES, _TEMPO_MODEL_ASSISTED),
        selection=("Full W3 dev split: all 64 scenarios, 29 template families",),
        notes="Covers every dev family, 10 revision and 5 feedback scenarios; no post-hoc exclusions.",
    ),
    "C": StageSpec(
        id="C",
        title="Controlled comparison vs single-prompt baseline and deterministic Tempo",
        corpus="dev",
        dataset_id="w3_dev_corpus_v1",
        scenarios=DEV_SCENARIOS,
        stages=DEV_STAGES,
        llm_cycles=DEV_LLM_CYCLES,
        cap_credits=25.0,
        w7_executes=True,
        conditions=(
            _W4_RULES,
            _TEMPO_RULES,
            _TEMPO_MOCK,
            _SINGLE_PROMPT_MOCK,
            _TEMPO_MODEL_ASSISTED,
            _SINGLE_PROMPT_LIVE,
        ),
        selection=("Full W3 dev split, one method per run (systems collide otherwise)",),
        notes="Model-matched: Gemma 4 31B for Tempo's three called roles and the single prompt.",
    ),
    "D": StageSpec(
        id="D",
        title="Conditional diagnosis model-tier comparison (DeepSeek V4.1 Flash)",
        corpus="dev",
        dataset_id="w3_dev_corpus_v1",
        scenarios=DEV_SCENARIOS,
        stages=DEV_STAGES,
        llm_cycles=DEV_LLM_CYCLES,
        cap_credits=10.0,
        w7_executes=True,
        conditions=(_TEMPO_RULES, _TEMPO_MODEL_ASSISTED, _SINGLE_PROMPT_LIVE),
        selection=("Full W3 dev split if the Stage C trigger fires; otherwise not run",),
        notes=(
            "Requires role-specific provider output floors (DeepSeek extract 4500, diagnose 4000, "
            "propose 5000). Phase 4B role experiments still observed DeepSeek truncation; Stage D "
            "was not run and remains conditional."
        ),
    ),
    "E": StageSpec(
        id="E",
        title="Recommended defaults and go/no-go for independent W4 evaluation",
        corpus="heldout (W4 custody; estimate only)",
        dataset_id="w4_v1",
        scenarios=HELDOUT_SCENARIOS,
        stages=HELDOUT_STAGES_EST,
        llm_cycles=HELDOUT_LLM_CYCLES_EST,
        cap_credits=10.0,
        w7_executes=False,
        conditions=(_TEMPO_MODEL_ASSISTED, _SINGLE_PROMPT_LIVE),
        selection=("W4-owned frozen w4_v1 held-out split; W7 never loads it",),
        notes="Planning estimate only; stages/cycles are scaled from dev. W4 runs it with separate authorization.",
    ),
}


@dataclass
class ConditionEstimate:
    stage_id: str
    condition: ConditionSpec
    lines: list[TokenLine] = field(default_factory=list)

    @property
    def calls(self) -> int:
        return sum(line.calls for line in self.lines)

    @property
    def estimated_cost_usd(self) -> float:
        return sum(line.estimated_cost_usd() for line in self.lines)

    @property
    def conservative_cost_usd(self) -> float:
        return self.estimated_cost_usd * CONSERVATIVE_MULTIPLIER

    @property
    def worst_case_cost_usd(self) -> float:
        return sum(line.worst_case_cost_usd() for line in self.lines)

    def to_dict(self) -> dict[str, Any]:
        return {
            "stage": self.stage_id,
            "condition": self.condition.key,
            "label": self.condition.label,
            "kind": self.condition.kind,
            "live": self.condition.live,
            "method": self.condition.method,
            "calls": self.calls,
            "lines": [line.to_dict() for line in self.lines],
            "estimated_cost_usd": round(self.estimated_cost_usd, 6),
            "conservative_cost_usd": round(self.conservative_cost_usd, 6),
            "worst_case_cost_usd": round(self.worst_case_cost_usd, 6),
        }


def _line(role: str, model: str, calls: int) -> TokenLine:
    key = (role, model)
    if key not in CALL_TOKEN_PROFILES:
        raise ValueError(f"no token profile for {key!r}")
    input_tokens, output_tokens, max_output_tokens = CALL_TOKEN_PROFILES[key]
    return TokenLine(role, model, calls, input_tokens, output_tokens, max_output_tokens)


def estimate_condition(stage_id: str, condition: ConditionSpec) -> ConditionEstimate:
    spec = STAGES[stage_id]
    roles = role_models_for_stage(stage_id)
    estimate = ConditionEstimate(stage_id=stage_id, condition=condition)
    if condition.kind == "tempo_model_assisted":
        cycles = spec.llm_cycles
        estimate.lines = [
            _line("extract_claims", roles["extract_claims"], cycles),
            _line("diagnose", roles["diagnose"], cycles),
            _line("propose_actions", roles["propose_actions"], cycles),
        ]
    elif condition.kind == "single_prompt":
        estimate.lines = [_line("diagnose_single_prompt", roles["diagnose"], spec.stages)]
    else:
        estimate.lines = []
    return estimate


def stage_estimate(stage_id: str) -> dict[str, Any]:
    spec = STAGES[stage_id]
    conditions = [estimate_condition(stage_id, condition) for condition in spec.conditions]
    live = [item for item in conditions if item.condition.live]
    return {
        "catalog_version": CATALOG_VERSION,
        "stage": spec.id,
        "title": spec.title,
        "corpus": spec.corpus,
        "dataset_id": spec.dataset_id,
        "scenarios": spec.scenarios,
        "stages": spec.stages,
        "llm_cycles": spec.llm_cycles,
        "cap_credits": spec.cap_credits,
        "w7_executes": spec.w7_executes,
        "role_models": role_models_for_stage(stage_id),
        "conditions": [item.to_dict() for item in conditions],
        "live_calls": sum(item.calls for item in live),
        "estimated_live_cost_usd": round(sum(i.estimated_cost_usd for i in live), 6),
        "conservative_live_cost_usd": round(sum(i.conservative_cost_usd for i in live), 6),
        "worst_case_live_cost_usd": round(sum(i.worst_case_cost_usd for i in live), 6),
        "estimates_only": True,
    }


def all_stage_estimates() -> list[dict[str, Any]]:
    return [stage_estimate(stage_id) for stage_id in STAGES]


def planned_w7_ceiling_credits() -> float:
    return sum(spec.cap_credits for spec in STAGES.values() if spec.w7_executes)
