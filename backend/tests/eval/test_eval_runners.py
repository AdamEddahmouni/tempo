"""Runner behavior: determinism, normalization, failure paths, adapter mapping."""

from __future__ import annotations

import json
import time
from pathlib import Path

import pytest

from app.domain.eval import SystemName
from app.domain.intelligence import ActionType, BlockerCode, Decision, DiagnosisStatus
from app.eval.dataset import load_w3_split
from app.eval.engine_adapter import (
    EngineCaseOutcome,
    EngineStageOutcome,
    TempoEngineMethod,
)
from app.eval.llm_baseline import SinglePromptLLM, build_request
from app.eval.methods import EvaluationMethod
from app.eval.records import (
    EvalSplit,
    MethodCaseInput,
    MethodCaseOutput,
    MethodDescriptor,
    MethodPrediction,
    StageKind,
)
from app.eval.rules import RulesOnlyBaseline
from app.eval.runners import (
    evidence_ref_valid,
    load_rich_predictions,
    load_run_config,
    load_stage_plans,
    run_dataset,
    to_prediction_record,
)
from app.eval.stages import assert_no_future_events, plan_case_stages
from app.interfaces.llm import LLMError, LLMResponse, LLMUsage
from app.providers.mock import MockLLMClient

REPO_ROOT = Path(__file__).resolve().parents[3]


# ---------------------------------------------------------------------------
# Rules baseline
# ---------------------------------------------------------------------------


def test_rules_baseline_is_deterministic_and_grounded(make_case, make_truth, make_plan):
    case = make_case()
    truth = make_truth()
    plan = make_plan(case, truth)
    method = RulesOnlyBaseline()

    first = method.predict(plan)
    second = method.predict(plan)
    assert first.model_dump() == second.model_dump()
    for prediction in first.predictions:
        assert prediction.system is SystemName.RULES_ONLY
        for claim in prediction.claims:
            for ref in claim.evidence:
                assert evidence_ref_valid(ref, plan.stages[0].deal_bundle)


def test_rules_baseline_does_not_read_truth(make_case, make_truth, make_plan):
    """Two cases with identical public input but different truth must agree."""

    case = make_case()
    plan_a = make_plan(case, make_truth(root_causes=[BlockerCode.TERMS_USAGE_RIGHTS]))
    plan_b = plan_case_stages(
        case,
        make_truth(
            root_causes=[BlockerCode.BUDGET_MISMATCH],
            acceptable_actions=[ActionType.ACCEPT_TERMS],
        ),
    )
    method = RulesOnlyBaseline()
    assert method.predict(plan_a).model_dump() == method.predict(plan_b).model_dump()


# ---------------------------------------------------------------------------
# Stage planning and leakage
# ---------------------------------------------------------------------------


def test_revision_stage_one_hides_future_events(make_bundle, make_case, make_truth, make_plan):
    case = make_case(bundle=make_bundle(texts=("first", "second", "third")))
    truth = make_truth(
        revision={
            "revision_event_index": 2,
            "kind": "factual",
            "is_noop": False,
            "root_causes_after": ["internal_approval"],
            "acceptable_actions_after": ["accept_terms"],
        }
    )
    plan = make_plan(case, truth)

    assert [stage.stage for stage in plan.stages] == [
        StageKind.INITIAL,
        StageKind.REVISION,
    ]
    assert len(plan.stages[0].deal_bundle.events) == 2
    assert len(plan.stages[1].deal_bundle.events) == 3
    assert_no_future_events(plan.stages[0], truth)
    dumped = plan.model_dump(mode="json")
    for forbidden in (
        "revision_event_index",
        "hidden_blockers",
        "expected_after",
        "acceptable_actions_after",
        "root_causes",
    ):
        assert forbidden not in json.dumps(dumped)


def test_feedback_stage_delivers_feedback_but_not_expectations(
    make_case, make_truth, make_plan, feedback_view
):
    from app.eval.records import FeedbackTruth

    case = make_case()
    truth = make_truth(
        feedback=FeedbackTruth(
            feedback=feedback_view,
            acceptable_actions_after=[ActionType.COUNTER_OFFER],
        )
    )
    plan = make_plan(case, truth)
    feedback_stage = plan.stages[1]

    assert feedback_stage.stage is StageKind.FEEDBACK
    assert feedback_stage.feedback is not None
    assert feedback_stage.feedback.reason_code.value == "too_passive"
    dumped = json.dumps(feedback_stage.model_dump(mode="json"))
    assert "acceptable_actions_after" not in dumped
    assert "expected_weights_change" not in dumped


# ---------------------------------------------------------------------------
# LLM baseline normalization
# ---------------------------------------------------------------------------


def _llm_method(responses: dict) -> SinglePromptLLM:
    return SinglePromptLLM(MockLLMClient(responses), model="mock-structured-1")


def test_llm_baseline_normalizes_valid_payload(make_case, make_truth, make_plan):
    from app.interfaces.llm import LLMRole

    case = make_case()
    plan = make_plan(case, make_truth())
    payload = {
        "status": "diagnosed",
        "primary_blocker": "terms_usage_rights",
        "predicted_blockers": ["terms_usage_rights", "not_a_blocker"],
        "recommended_action": "propose_usage_terms",
        "alternative_actions": ["counter_offer", "also_bogus"],
        "evidence": [
            {
                "event_id": case.deal_bundle.events[0].id,
                "quote": "perpetual paid usage",
            }
        ],
        "explanation": "usage rights are unpriced",
    }
    prediction = _llm_method({LLMRole.DIAGNOSE: [payload]}).predict(plan).predictions[0]

    assert prediction.status is DiagnosisStatus.DIAGNOSED
    assert prediction.primary_blocker is BlockerCode.TERMS_USAGE_RIGHTS
    assert prediction.predicted_blockers == [BlockerCode.TERMS_USAGE_RIGHTS]
    assert prediction.ranked_actions == [
        ActionType.PROPOSE_USAGE_TERMS,
        ActionType.COUNTER_OFFER,
    ]
    assert prediction.recommended_action is ActionType.PROPOSE_USAGE_TERMS
    assert any(issue.startswith("unknown_blocker") for issue in prediction.normalization_issues)
    assert any("unknown_alternative_action" in issue for issue in prediction.normalization_issues)
    assert prediction.error is None


def test_llm_baseline_rejects_payload_missing_required_fields(make_case, make_truth, make_plan):
    from app.interfaces.llm import LLMRole

    case = make_case()
    plan = make_plan(case, make_truth())
    payload = {"hypotheses": [], "insufficient_evidence": True}
    prediction = _llm_method({LLMRole.DIAGNOSE: [payload]}).predict(plan).predictions[0]

    assert prediction.error == "invalid_payload:missing_required_fields"
    assert prediction.abstained is True


def test_llm_baseline_rejects_null_status(make_case, make_truth, make_plan):
    from app.interfaces.llm import LLMRole

    plan = make_plan(make_case(), make_truth())
    payload = {
        "status": None,
        "predicted_blockers": [],
        "recommended_action": None,
        "evidence": [],
    }
    prediction = _llm_method({LLMRole.DIAGNOSE: [payload]}).predict(plan).predictions[0]

    assert prediction.error == "invalid_status:missing"
    assert prediction.abstained is True


class _ScriptedClient:
    """Small offline test double with a fixed response or failure."""

    def __init__(self, *, response=None, error=None, available=True):
        self.response = response
        self.error = error
        self._available = available

    @property
    def available(self) -> bool:
        return self._available

    @property
    def provider(self) -> str:
        return "scripted"

    def complete(self, request):
        if self.error is not None:
            raise self.error
        return self.response


def _response(text="", parsed=None, *, cost=0.002, latency=12) -> LLMResponse:
    return LLMResponse(
        text=text,
        parsed=parsed,
        model="scripted-1",
        provider="scripted",
        latency_ms=latency,
        usage=LLMUsage(prompt_tokens=10, completion_tokens=5, cost_usd=cost),
    )


def test_llm_baseline_handles_malformed_json(make_case, make_truth, make_plan):
    case = make_case()
    plan = make_plan(case, make_truth())
    method = SinglePromptLLM(_ScriptedClient(response=_response("not json at all")))
    prediction = method.predict(plan).predictions[0]

    assert prediction.error == "invalid_json"
    assert prediction.abstained is True
    assert prediction.cost_usd == pytest.approx(0.002)
    assert prediction.prompt_tokens == 10


def test_llm_baseline_handles_empty_response(make_case, make_truth, make_plan):
    plan = make_plan(make_case(), make_truth())
    method = SinglePromptLLM(_ScriptedClient(response=_response("")))
    prediction = method.predict(plan).predictions[0]

    assert prediction.error == "empty_response"


def test_llm_baseline_handles_provider_unavailable(make_case, make_truth, make_plan):
    plan = make_plan(make_case(), make_truth())
    method = SinglePromptLLM(_ScriptedClient(available=False))
    prediction = method.predict(plan).predictions[0]

    assert prediction.error == "provider_unavailable"
    assert prediction.cost_usd is None


def test_llm_baseline_handles_provider_error(make_case, make_truth, make_plan):
    plan = make_plan(make_case(), make_truth())
    method = SinglePromptLLM(_ScriptedClient(error=LLMError("upstream 500")))
    prediction = method.predict(plan).predictions[0]

    assert prediction.error is not None
    assert prediction.error.startswith("llm_error")
    assert prediction.cost_usd is None


def test_llm_baseline_retries_are_counted(make_case, make_truth, make_plan):
    class _Flaky:
        provider = "scripted"
        available = True

        def __init__(self):
            self.calls = 0

        def complete(self, request):
            self.calls += 1
            if self.calls == 1:
                raise LLMError("transient")
            return _response(
                parsed={
                    "status": "diagnosed",
                    "predicted_blockers": [],
                    "recommended_action": None,
                    "evidence": [],
                }
            )

    client = _Flaky()
    method = SinglePromptLLM(client, max_retries=1)
    plan = make_plan(make_case(), make_truth())
    prediction = method.predict(plan).predictions[0]

    assert client.calls == 2
    assert prediction.retries == 1
    assert prediction.error is None


def test_prompt_contains_no_truth(make_case, make_truth, make_plan):
    case = make_case()
    truth = make_truth(root_causes=[BlockerCode.TERMS_USAGE_RIGHTS])
    plan = make_plan(case, truth)
    request = build_request(plan.stages[0])
    user_content = request.messages[-1].content

    for forbidden in ("hidden_blockers", "acceptable_actions", "expected_status", "root_causes"):
        assert forbidden not in user_content


# ---------------------------------------------------------------------------
# Timeout / exception isolation
# ---------------------------------------------------------------------------


class _SlowMethod(EvaluationMethod):
    def descriptor(self) -> MethodDescriptor:
        return MethodDescriptor(name="slow", system=SystemName.ADAPTIVE_ENGINE, provider="test")

    def predict(self, case: MethodCaseInput) -> MethodCaseOutput:
        time.sleep(0.5)
        return MethodCaseOutput(case_id=case.case_id, predictions=[])


class _CrashingMethod(EvaluationMethod):
    def descriptor(self) -> MethodDescriptor:
        return MethodDescriptor(name="crash", system=SystemName.ADAPTIVE_ENGINE, provider="test")

    def predict(self, case: MethodCaseInput) -> MethodCaseOutput:
        raise RuntimeError("boom")


def test_timeout_is_recorded_not_raised(mini_seeds, tmp_path):
    dataset = load_w3_split(mini_seeds, EvalSplit.DEV)
    artifacts = run_dataset(
        dataset,
        [_SlowMethod()],
        tmp_path / "runs",
        run_id="timeout_run",
        timeout_seconds=0.05,
    )
    predictions = artifacts.predictions["adaptive_engine"]
    assert predictions
    assert all(item.timed_out for item in predictions)
    assert all(item.error == "timeout" for item in predictions)


def test_method_crash_is_recorded_not_raised(mini_seeds, tmp_path):
    dataset = load_w3_split(mini_seeds, EvalSplit.DEV)
    artifacts = run_dataset(dataset, [_CrashingMethod()], tmp_path / "runs", run_id="crash_run")
    predictions = artifacts.predictions["adaptive_engine"]
    assert all(
        item.error and item.error.startswith("method_error:RuntimeError") for item in predictions
    )


# ---------------------------------------------------------------------------
# Engine adapter
# ---------------------------------------------------------------------------


class _FakeDriver:
    """W8-shaped driver backed by the W0 decision fixture."""

    def __init__(self, decision: Decision, *, omit_last: bool = False):
        self.decision = decision
        self.omit_last = omit_last

    def descriptor(self) -> MethodDescriptor:
        return MethodDescriptor(
            name="tempo_adaptive",
            system=SystemName.ADAPTIVE_ENGINE,
            provider="fake-integrated-engine",
            model="tempo-test",
            prompt_version="engine_v1",
        )

    def decide_case(self, case: MethodCaseInput) -> EngineCaseOutcome:
        outcomes = [
            EngineStageOutcome(
                stage=stage.stage,
                decision=self.decision,
                latency_ms=7,
                cost_usd=0.01,
            )
            for stage in case.stages
        ]
        if self.omit_last:
            outcomes = outcomes[:-1]
        return EngineCaseOutcome(case_id=case.case_id, outcomes=outcomes)


def test_tempo_adapter_maps_decision_contract(make_case, make_truth, make_plan):
    fixture = json.loads(
        (REPO_ROOT / "contracts" / "fixtures" / "decision_usage_rights.json").read_text(
            encoding="utf-8"
        )
    )
    decision = Decision.model_validate(fixture)
    case = make_case()
    plan = make_plan(case, make_truth())

    output = TempoEngineMethod(_FakeDriver(decision)).predict(plan)
    prediction = output.predictions[0]

    assert prediction.system is SystemName.ADAPTIVE_ENGINE
    assert prediction.primary_blocker == decision.diagnosis.primary_code
    assert prediction.predicted_blockers == [
        hypothesis.code for hypothesis in decision.diagnosis.hypotheses
    ]
    assert prediction.recommended_action is not None
    assert len(prediction.proposed_checks) == len(decision.checks)
    assert prediction.cost_usd == pytest.approx(0.01)
    assert prediction.latency_ms == 7


def test_tempo_adapter_reports_missing_stage(make_case, make_truth, make_plan):
    fixture = json.loads(
        (REPO_ROOT / "contracts" / "fixtures" / "decision_usage_rights.json").read_text(
            encoding="utf-8"
        )
    )
    decision = Decision.model_validate(fixture)
    case = make_case()
    truth = make_truth(
        revision={
            "revision_event_index": 0,
            "kind": "factual",
            "is_noop": False,
            "root_causes_after": ["internal_approval"],
            "acceptable_actions_after": ["accept_terms"],
        }
    )
    plan = make_plan(case, truth)
    output = TempoEngineMethod(_FakeDriver(decision, omit_last=True)).predict(plan)

    assert output.predictions[-1].error == "engine_missing_stage_output"


# ---------------------------------------------------------------------------
# Persistence and stored records
# ---------------------------------------------------------------------------


def test_all_methods_receive_the_same_public_input(mini_seeds, tmp_path):
    """Fairness guard: no method gets extra context or a different stage slice."""

    class _Recording(EvaluationMethod):
        def __init__(self, name: str):
            self.name = name
            self.seen: list[MethodCaseInput] = []

        def descriptor(self) -> MethodDescriptor:
            return MethodDescriptor(name=self.name, system="llm_single_prompt", provider="test")

        def predict(self, case: MethodCaseInput) -> MethodCaseOutput:
            self.seen.append(case)
            return MethodCaseOutput(
                case_id=case.case_id,
                predictions=[
                    MethodPrediction(
                        case_id=case.case_id,
                        system="llm_single_prompt",
                        stage=stage.stage,
                        abstained=True,
                    )
                    for stage in case.stages
                ],
            )

    first, second = _Recording("first"), _Recording("second")
    dataset = load_w3_split(mini_seeds, EvalSplit.DEV)
    run_dataset(dataset, [first, second], tmp_path / "runs", run_id="fairness")

    assert [item.model_dump() for item in first.seen] == [item.model_dump() for item in second.seen]
    # Every method sees exactly the stage plan, including the pre-revision slice.
    for case_id, plan in load_stage_plans(tmp_path / "runs" / "fairness").items():
        seen = next(item for item in first.seen if item.case_id == case_id)
        assert seen.model_dump() == plan.model_dump()


def test_run_artifacts_round_trip(mini_seeds, tmp_path):
    dataset = load_w3_split(mini_seeds, EvalSplit.DEV)
    artifacts = run_dataset(
        dataset,
        [RulesOnlyBaseline()],
        tmp_path / "runs",
        run_id="round_trip",
    )

    assert (artifacts.run_dir / "predictions.jsonl").exists()
    assert (artifacts.run_dir / "rich_predictions.jsonl").exists()
    assert (artifacts.run_dir / "stage_plans.jsonl").exists()
    raw_files = list((artifacts.run_dir / "raw").rglob("*.json"))
    assert len(raw_files) == len(artifacts.predictions["rules_only"])

    loaded = load_rich_predictions(artifacts.run_dir)
    assert len(loaded) == len(artifacts.predictions["rules_only"])
    assert all(item.raw_output_ref for item in loaded)
    assert load_run_config(artifacts.run_dir).run_id == "round_trip"
    assert set(load_stage_plans(artifacts.run_dir)) == set(dataset.case_ids())


def test_prediction_record_counts_invalid_claims(make_case, make_truth, make_plan, make_prediction):
    from app.domain.context import EvidenceRef
    from app.domain.intelligence import ConstraintCheck, ConstraintSeverity
    from app.eval.candidates import candidate_for_action
    from app.eval.records import ClaimAssertion, ClaimKind

    case = make_case()
    plan = make_plan(case, make_truth())
    bundle = plan.stages[0].deal_bundle
    event_id = bundle.events[0].id
    candidate = candidate_for_action(ActionType.PROPOSE_USAGE_TERMS)
    failed = ConstraintCheck(
        candidate_id=candidate.id,
        policy_id="policy_rate_floor",
        severity=ConstraintSeverity.BLOCK,
        passed=False,
        reason="below floor",
    )
    prediction = make_prediction(
        claims=[
            ClaimAssertion(
                kind=ClaimKind.BLOCKER,
                label="terms_usage_rights",
                evidence=[EvidenceRef(event_id=event_id, quote="perpetual paid usage")],
            ),
            ClaimAssertion(
                kind=ClaimKind.EXPLANATION,
                label="unsupported",
                evidence=[EvidenceRef(event_id=event_id, quote="fabricated quote")],
            ),
        ],
        proposed_candidates=[candidate],
        proposed_checks=[failed],
        final_checks=[failed],
        cost_usd=None,
    )
    record = to_prediction_record(prediction, bundle)

    assert record.total_claims == 2
    assert record.unsupported_claims == 1
    assert record.proposed_constraint_violations == 1
    assert record.final_constraint_violations == 1
    # Unknown cost cannot be represented by the W0 contract; the rich record
    # keeps None and the report counts it separately.
    assert record.cost_usd == 0.0
    assert prediction.cost_usd is None
