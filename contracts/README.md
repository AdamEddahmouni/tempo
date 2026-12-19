# Contracts Registry

Cross-workstream contracts for Adaptive Deal Intelligence. Everything here is versioned and owned by W0 unless a later assignment says otherwise.

## Source of truth

The Pydantic models are the source of truth:

- `backend/app/domain/base.py` - shared primitives (`ContractModel`, `JsonValue`, `SCHEMA_VERSION`)
- `backend/app/domain/context.py` - living business context
- `backend/app/domain/intelligence.py` - decision layer
- `backend/app/domain/eval.py` - evaluation layer
- `backend/app/api/contracts.py` - HTTP payloads
- `backend/app/interfaces/` - engine and model-provider protocols

`schemas/` is generated. Never edit it by hand. Regenerate from `backend/`:

```powershell
python scripts/export_schemas.py
```

## Versioning rules

- Every top-level contract carries `schema_version` (currently `1`).
- Additive, optional fields may ship within a version.
- Removing/renaming a field, changing a type or tightening validation is a breaking change: bump `schema_version`, note it in the PR/commit, and notify dependent workstreams before merging.
- Unknown fields are rejected (`extra="forbid"`) so unannounced changes fail loudly.

## Directory map

| Path | Contents |
|---|---|
| `schemas/` | Generated JSON Schemas (41 contracts) + `index.json` |
| `fixtures/` | Versioned example payloads used by every workstream |

## Fixture registry

| Fixture | Contract | Purpose |
|---|---|---|
| `deal_usage_rights_stall.json` | `DealBundle` | Seed deal: perpetual usage-rights and exclusivity stall |
| `deal_state_usage_rights.json` | `DealState` | Reconstructed state with conflicting claims and open dependencies |
| `decision_usage_rights.json` | `Decision` | Full decision card: diagnosis, candidates, checks, ranking, explanation |
| `feedback_usage_rights.json` | `DecisionFeedback` | Manager rejection with an explicit reason |
| `preference_snapshot_v2.json` | `PreferenceSnapshot` | Bounded weight updates after feedback |
| `scenario_spec_usage_rights.json` | `ScenarioSpec` | Ground-truth synthetic scenario |
| `dataset_manifest_example.json` | `DatasetManifest` | Frozen-dataset metadata for leakage control |
| `prediction_record_example.json` | `PredictionRecord` | One system's stored output |
| `eval_report_example.json` | `EvalReport` | Internal benchmark report shape (illustrative values only) |
| `decision_diff_example.json` | `DecisionDiff` | Preference-only diff: same state hash, new weights version, rank flip |
| `scenario_spec_insufficient_evidence.json` | `ScenarioSpec` | Abstention with zero hidden blockers |
| `scenario_spec_healthy_wait.json` | `ScenarioSpec` | Healthy wait with no active blocker |
| `scenario_spec_adaptation.json` | `ScenarioSpec` | Revision-driven and feedback-driven adaptation |
| `operations_queue_response.json` | `OperationsQueueResponse` | Frontend queue fixture |

Fixtures are structural examples, **not benchmark results**. The evaluation report fixture is explicitly labeled illustrative and must never be cited as performance.

## Refinement 1 compatibility notes (2026-12-18)

All changes are additive or relaxations within `schema_version = 1`; nothing was renamed, removed or retyped.

- **`relationship_risk` polarity:** the normalized value is relationship *safety* (`1 - risk`); higher is safer. The field name is kept for v1 compatibility, and the UI must label it "Relationship safety (higher = safer)". Do not mix raw risk and safety in one additive score.
- **`Claim.party` and `Claim.modality`:** optional, but producers should populate them. Represent competing stakeholder positions as one claim per party (proposed / agreed / rejected / hearsay_relay / stated_fact / retracted) instead of blending values. Authority remains fact-specific.
- **`ScenarioSpec.hidden_blockers` may be empty.** `expected_status` carries the ground truth: `diagnosed`, `insufficient_evidence` (abstain) or `no_active_blocker` (healthy wait). Never insert a placeholder blocker to satisfy validation.
- **Post-revision / post-feedback action sets** are required whenever `revision_event_index` or `feedback_event` is present, so factual and preference adaptation are measured separately.
- **`BlockerHypothesis.causal_role` and `sub_code`:** optional. Use `symptom` for silence/delay that is explained by a substantive blocker, and `root_cause` / `interacting_root` for what actually must be resolved.
- **`Decision.engine_mode`:** `full`, `rules_only` or `partial`; any degraded mode must list `degraded_reasons`. Never present a degraded decision as a full one.
- **`ActionCandidate.approval_tier` / `requires_creator_consent`:** optional badges for the human-approval workflow. No action is ever sent.
- **`DealDetailResponse.latest_decision_id`** enables read-only retrieval of the current decision; `FeedbackResponse.diff` and `DecisionDiffResponse` expose diffs after feedback.
- **Enum values are additive.** New `BlockerCode`, `ActionType` and `DiagnosisStatus` members may appear in later refinements; consumers should handle unknown-but-valid values gracefully rather than assuming the set is frozen.
- **Draft message convention:** `ActionCandidate.params.draft_message` holds any prepared outbound text. It is simulated only.
- **Held-out corpus:** not stored here. W4 owns and freezes it outside shared checkouts; only its manifest may be shared.

## Consumers

| Consumer | Reads |
|---|---|
| W1/W2 engine | context, intelligence contracts |
| W3/W4 evaluation | eval contracts, `scenario_spec`, `prediction_record`, `eval_report` |
| W5 API/store | API contracts, `schema.sql` |
| W6 frontend | generated schemas + `fixtures/` while the backend is in progress |
| W7 Adaption | `LLMClient` interface |
| W8 QA | every contract and fixture |
| W9 submission | eval report, disclosures |
| W10 demo | fixtures for scripted UI states |

## Rules

- No secrets, private communications or personal contact data in any contract or fixture. Example emails use `.example` domains.
- Fixtures must validate in CI (`backend/tests/test_contracts.py`).
- Evidence references must quote text that actually exists in the referenced event.
- Heuristic confidence fields are never described as calibrated probabilities.
