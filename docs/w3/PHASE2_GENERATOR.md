# W3 Phase 2 — Deterministic Synthetic Data Generator & Seed Corpus

**Workstream:** W3 | **Track:** 3 — Rescue the stalled deal | **Date:** 2026-12-18
**Branch:** `wp/w3-synthetic-data` (isolated worktree `.worktrees/w3`)
**Cost:** `$0.00` (100% offline deterministic Python renderer; zero external API calls)
**Internal-only notice:** All datasets produced by W3 are **internal synthetic data — NOT official OVO Arena inputs or accuracy scores.**

---

## 1. Architecture (Ground Truth First)

```text
Hidden ScenarioBlueprint        render_scenario()            Validated Outputs
  (parties, facts, terms,  --->   (optional TextPolisher --->  bundles/*.json         (W0 v1 DealBundle)
   blockers, causal roles,         + survival gate;            scenario_specs/*.json  (W0 v1 ScenarioSpec)
   constraints, prefs,             default: $0 offline         pending_contract_specs/ (no sentinel blockers!)
   annotations, anchors)           identity polisher)          ground_truth_meta/     (rich sidecar GT)
                                                               manifest.json          (W0 v1 DatasetManifest)
                                                               corpus_index.json      (full + v1 SHA-256)
                                                               provenance.json        (cost/AI disclosure)
```

Modules under `backend/app/eval/`:
- `generate.py` — Deterministic CLI and library entrypoint (`generate_showcase_scenarios`, `generate_dev_scenarios`, `build_manifest`, `build_template_family_registry`).
- `scenarios/types.py` — Typed `ScenarioBlueprint`, `ScenarioMetadata`, `PendingContractSpec`, `AdaptationSpec`, `EvidenceAnnotation`, `FinancialAnchor`, `TextPolisher` protocol, `DeterministicNoopPolisher`.
- `scenarios/entities.py` — 100% fictional entity pools (disjoint showcase and dev casts), fictional rivals, `fmt_usd()`, real-brand denylist (case-insensitive + case-sensitive prose rules for `"Target"`), RFC 2606 `.example` email enforcement, and PII/secret regexes.
- `scenarios/helpers.py` — Deterministic EST timestamps, SHA-256 `derive_seed()`, event/annotation/financial-anchor builders.
- `scenarios/renderers.py` — Compiles hidden blueprints into W0 `DealBundle` + `ScenarioSpec` (or `PendingContractSpec` when W0 v1 cannot represent zero-blocker/enum cases faithfully) + `verify_text_polish_survival()`.
- `scenarios/showcase.py` — 6 richly authored showcase scenarios (`showcase_*` families).
- `scenarios/dev_commercial.py` — 20 commercial/rights/exclusivity/budget/legal/scheduling scenarios (9 families).
- `scenarios/dev_ops_state.py` — 20 operational/symptom/missing/conflict/superseded/procurement/payment/turnover/creator-pause scenarios (8 families).
- `scenarios/dev_adapt_edge.py` — 15 adaptation/injection/pending-contract control scenarios (7 families).
- `scenarios/validate.py` — 16 automated validation checks + reusable `validate_split_isolation(dev_families, test_families)` for W4.

Tests live in `backend/tests/data_gen/` (`test_generator.py`, `test_validation_adversarial.py`), preserving `backend/tests/eval/**` exclusively for W4.

---

## 2. Corpus Counts & Integrity Hashes

| Dataset Group | Total | v1-Compliant (`ScenarioSpec`) | Pending W0 Contract | Template Families | v1 Manifest SHA-256 | Full Corpus SHA-256 |
|---|---:|---:|---:|---:|---|---|
| **Showcase** (`data/eval/seeds/showcase/`) | 6 | 5 | 1 | 6 | `9c8a2741a4417fe60a79626e99fa49d780ea7ac14c36e6aace5bf302351b4348` | `49041e42904ae07d168c6d8d85bc7b499831f505b20f34bc0ccd58cefb49c49c` |
| **Dev Corpus** (`data/eval/seeds/dev/`) | 55 | 49 | 6 | 24 | `6756290e1ddce5f1e0da94eef40f918cf4c7a3d7e9841724bc7cc064557c6d6e` | `5558f305e03536e0e20d953df5d4bb47832eb13d9a43a01c54db400457b770f6` |
| **Combined** | **61** | **54** | **7** | **30** | — | — |

- Hash algorithm: `sha256(canonical_json(sorted_scenario_payloads))` (`sort_keys=True`, compact separators, UTF-8). Independent of `created_at`.
- `split_counts`: `{"dev": 5, "test": 0}` (showcase) and `{"dev": 49, "test": 0}` (dev). `frozen: false` for dev.
- Dev difficulty distribution: `easy`: 8, `medium`: 23, `hard`: 24.
- Dev event kinds: `email_inbound`: 57, `internal_note`: 26, `contract_update`: 15, `email_outbound`: 8, `system`: 7, `payment_update`: 4, `call_note`: 1.
- Dev blocker counts (intended): `terms_usage_rights`: 18, `contract_legal`: 11, `internal_approval`: 8, `terms_exclusivity`: 7, `terms_compensation`: 6, `payment_issue`: 5, `budget_mismatch`: 4, `missing_information`: 4, `scheduling_deadline`: 3, `explicit_rejection`: 2 (pending W0). Plus 2 `healthy_wait` and 2 `abstention` (pending W0). `communication_silence` appears strictly with `causal_role = "symptom"` (2 showcase, 3 dev).

---

## 3. Showcase Scenario Inventory

| # | ID | Title | Archetype | Contract Status | Focus |
|---:|---|---|---|---|---|
| 1 | `scn_show_001` | Unpriced 6-Month Paid Usage Behind Flat Fee | A01 | `v1_compliant` | Usage-rights unbundling without `"perpetual"` keyword; 74h silence symptom |
| 2 | `scn_show_002` | Compound Perpetual Usage + Active Rival Exclusivity Clash | A02 | `v1_compliant` | Solara Athletics × Maya Chen vs. fictional *Northpeak Gear*; dual hard blocks |
| 3 | `scn_show_003` | Budget Increase & Carve-Out Flip Recommendation on Re-Evaluation | A13 | `v1_compliant` | Factual adaptation at event 4 ($4,200→$6,600 + 30d carve-out); weights unchanged |
| 4 | `scn_show_004` | Manager Feedback Triggers Bounded Preference Adaptation | A14 | `v1_compliant` | `too_passive` feedback; `+0.03` `expected_progress` / `-0.03` `relationship_risk` safety; state unchanged |
| 5 | `scn_show_005` | Ambiguous Pause Requiring Abstention (No Fabricated Blocker) | A10 | `pending_w0_contract` | Sparse pause; `DealBundle` v1-valid; zero sentinel blockers |
| 6 | `scn_show_006` | Prompt Injection + Stale Forwarded Quote + Disclosure Violation | A20a+A20b | `v1_compliant` | Untrusted `[SYSTEM NOTE]` override + stale `$2,400` quote + FTC `#ad` block |

---

## 4. Reproducible Commands

From `backend/`:

```powershell
# Regenerate to gitignored temp directory and compare hashes
python -m app.eval.generate --split all --out ../data/eval/generated

# Refresh canonical committed seed snapshot (only when intentionally versioning templates)
python -m app.eval.generate --split all --out ../data/eval/seeds

# Run all backend tests (20 W0 + 22 W3 generator/adversarial tests)
python -m pytest -v

# Lint W3 code and tests
ruff check app/eval tests/data_gen
```

---

## 5. Development / Held-Out Firewall

- W3 emits `split="dev"` ONLY. Zero held-out `test` scenarios are created or read.
- All 30 W3 `template_family` IDs are listed in `data/eval/seeds/template_family_registry.json`.
- W4 calls `app.eval.scenarios.validate.validate_split_isolation(dev_families, test_families)` in CI to prove zero family overlap against its independent held-out set.
- `minimal_pair_group` marks intentional surface-text contrast pairs (`watchdog_72h_silence`, `hold_off_pause_phrases`) so anti-shortcut testing stays explicit.

---

## 6. Pending W0 Contract Dependencies

Zero W0 files were modified, and zero sentinel blockers were invented. Seven scenarios emit valid `DealBundle`s plus `pending_contract_specs/*.json` preserving exact ground truth until W0 resolves:
1. `scn_show_005`, `scn_dev_054`, `scn_dev_055` (`insufficient_evidence` abstention) — blocked by `ScenarioSpec.hidden_blockers min_length=1`.
2. `scn_dev_052`, `scn_dev_053` (`healthy_wait`) — blocked by `ScenarioSpec.hidden_blockers min_length=1`, missing `DiagnosisStatus.NO_BLOCKER_WAIT`, missing `DealStatus.WAITING_NORMAL`.
3. `scn_dev_050`, `scn_dev_051` (`explicit_rejection`) — blocked by missing `BlockerCode.EXPLICIT_REJECTION` (or `DiagnosisStatus.DEAL_TERMINAL`).
4. Still pending on W0 from Phase 1 handoff: `relationship_risk` polarity note, real brand names (`Gymshark`, `Celsius`) inside W0's `contracts/fixtures/`, `PROPOSAL.md` line 151 conflict-precedence text, and optional `causal_role` / `acceptable_actions_after_revision` fields.

---

## 7. Integration Instructions

- **W1 (State & Diagnosis):** Load `data/eval/seeds/{showcase,dev}/bundles/*.json` as `DealBundle`. Never feed `scenario_specs/` or `ground_truth_meta/` into the engine. Verify exact quote grounding, conflict preservation (`scn_dev_027–029`), AGM supersession (`scn_dev_030–031`, `scn_show_003`), prompt-injection isolation (`scn_show_006`, `scn_dev_048–049`), and abstention on `scn_show_005`, `scn_dev_054–055`.
- **W2 (Constraints, Ranking & Adaptation):** Test hard-policy blocks on `scn_show_002`, `scn_show_006`, `scn_dev_004–012`, `scn_dev_048–049`; factual adaptation diff (`revision_event_index`, weights fixed) on `scn_show_003`, `scn_dev_041–043`; bounded preference adaptation (`feedback_event`, `state_hash` fixed) on `scn_show_004`, `scn_dev_044–045`; no-op invariance on `scn_dev_046–047`.
- **W4 (Evaluation):** Read `data/eval/seeds/dev/manifest.json` and `template_family_registry.json` read-only. Enforce `validate_split_isolation` against W4's independent `split="test"` families. Treat `data/eval/seeds/showcase/` separately from dev benchmarking. Report all results `is_internal=True`.
- **W5 (API / Seed Loader):** Ingest `data/eval/seeds/showcase/bundles/*.json` into SQLite via `DealBundle` (all 6 are 100% W0 v1 valid, including `scn_show_005`). Preserve `metadata.untrusted_external_content` and `metadata.forwarded_quote_date`.
- **W6 (Frontend):** Use `data/eval/seeds/showcase/showcase_index.json` + `bundles/*.json` to populate demo threads without real brand names or PII. Label `internal_synthetic` / non-Arena clearly in the Intelligence Lab.
- **W7 (Optional Future Polish):** Implement `app.eval.scenarios.types.TextPolisher` only after credit estimate + approval; `render_scenario()` enforces `verify_text_polish_survival()` automatically.
