"""Export JSON Schemas from the Pydantic contracts into ``contracts/schemas``.

Run from the repository root or the backend directory:

    python backend/scripts/export_schemas.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.api import contracts as api  # noqa: E402
from app.domain import context, eval as eval_contracts, intelligence  # noqa: E402
from app.domain.base import SCHEMA_VERSION  # noqa: E402

EXPORTS = {
    # Living context
    "creator": context.Creator,
    "brand": context.Brand,
    "deal": context.Deal,
    "event": context.Event,
    "deal_bundle": context.DealBundle,
    "evidence_ref": context.EvidenceRef,
    "claim": context.Claim,
    "dependency": context.Dependency,
    "commitment": context.Commitment,
    "deal_state": context.DealState,
    # Decision layer
    "blocker_hypothesis": intelligence.BlockerHypothesis,
    "diagnosis_result": intelligence.DiagnosisResult,
    "action_candidate": intelligence.ActionCandidate,
    "constraint_check": intelligence.ConstraintCheck,
    "objective_weights": intelligence.ObjectiveWeights,
    "ranking_result": intelligence.RankingResult,
    "decision": intelligence.Decision,
    "decision_feedback": intelligence.DecisionFeedback,
    "preference_snapshot": intelligence.PreferenceSnapshot,
    "decision_diff": intelligence.DecisionDiff,
    "policy": intelligence.Policy,
    # Evaluation
    "scenario_spec": eval_contracts.ScenarioSpec,
    "dataset_manifest": eval_contracts.DatasetManifest,
    "prediction_record": eval_contracts.PredictionRecord,
    "metric_result": eval_contracts.MetricResult,
    "eval_report": eval_contracts.EvalReport,
    # API
    "deal_summary": api.DealSummary,
    "operations_queue_response": api.OperationsQueueResponse,
    "deal_detail_response": api.DealDetailResponse,
    "timeline_response": api.TimelineResponse,
    "create_event_request": api.CreateEventRequest,
    "create_event_response": api.CreateEventResponse,
    "create_decision_request": api.CreateDecisionRequest,
    "decision_response": api.DecisionResponse,
    "decision_diff_response": api.DecisionDiffResponse,
    "feedback_request": api.FeedbackRequest,
    "feedback_response": api.FeedbackResponse,
    "policy_list_response": api.PolicyListResponse,
    "preference_response": api.PreferenceResponse,
    "eval_summary_response": api.EvalSummaryResponse,
    "error_response": api.ErrorResponse,
}


def main() -> int:
    out_dir = BACKEND_DIR.parent / "contracts" / "schemas"
    out_dir.mkdir(parents=True, exist_ok=True)
    index = {"schema_version": SCHEMA_VERSION, "schemas": {}}
    for name, model in EXPORTS.items():
        schema = model.model_json_schema()
        file_name = f"{name}.json"
        (out_dir / file_name).write_text(
            json.dumps(schema, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        index["schemas"][name] = file_name
    (out_dir / "index.json").write_text(
        json.dumps(index, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(f"Exported {len(EXPORTS)} schemas to {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
