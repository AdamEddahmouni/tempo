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
| `schemas/` | Generated JSON Schemas (40 contracts) + `index.json` |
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
| `operations_queue_response.json` | `OperationsQueueResponse` | Frontend queue fixture |

Fixtures are structural examples, **not benchmark results**. The evaluation report fixture is explicitly labeled illustrative and must never be cited as performance.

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
