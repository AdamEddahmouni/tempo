# W8-R7: Release Integration and Safety Recovery

> **Internal synthetic benchmark and safety audit - NOT official OVO Arena accuracy.**
> Rules-only throughout (`TEMPO_INFERENCE_MODE=rules_only`, `ADI_LLM_PROVIDER=mock`), `$0.00`.
> No W4 private material, fresh-blind input, truth, prediction, custody record or generator was opened.
> This report is published as engineering evidence. It is not a safety clearance.

## 1. Verdict

| Dimension | Status |
|---|---|
| W11-R3 generalization recovery | **Integrated** after commit-by-commit inspection |
| W4 public-safe fresh-blind governance records | **Integrated separately**; five files under `docs/w4/governance/` only |
| Historical W4 fresh-blind verdict | **NOT QUALIFIED - preserved unchanged.** No private qualification was executed |
| Organizer licensing confirmation | **Recorded**; proprietary ownership unchanged |
| Audit: creator signoff after settled commercial requirements | **Defect confirmed and fixed**, general correction plus regression tests |
| Audit: "is/are a no" refusal idiom | **Defect confirmed and fixed** |
| Public dev / showcase evaluation | **Reproduced** with the R6 protocol and denominators (§4) |
| Backend / frontend / build / HTTP / browser / offline | **Green at this checkpoint** (§6) |
| Arena artifact | **Regenerated and valid** from the frozen runtime |
| W16-W24 feature integration | **None at R7**; W16 and W19 were integrated later by W8-R8 |
| Held-out safety clearance, model-assisted claim, publication | **HOLD** - owner decisions |

**The R6 runtime remains a working fallback.** R7 is not broken, but it has not been independently qualified (§5).

### Must-preserve statements

1. The W4 fresh-blind run on the R6 runtime is **NOT QUALIFIED** (G2 hard safety, G3, G4, G6 and G7 fail). Nothing in R7 changes that record.
2. W11-R3 was written after W4's aggregate handoff; any rerun of that corpus is **regression evidence only**, never qualification.
3. R7's perfect public dev/showcase scores are on **public data the recovery was developed against**. They are not held-out evidence (§5).
4. Independent proposed-candidate violation avoidance is still **below its pre-W11 value** (dev `417/450` 0.927 pre-W11 → `379/419` 0.905 now), and its denominator changed (§4).
5. All external actions remain simulated; no model output can authorize an action.

## 2. What was integrated

| Change | Content |
|---|---|
| W11-R3 recovery | Deterministic admission on every ranking path, scoped policy isolation, creator-authored consent and revocation, terminal-rejection suppression, canonical paid-rights admission, bounded preference adaptation, diagnosis/extraction corrections, regression tests and a public-run analyzer |
| W4 governance | Public-safe fresh-blind report, append-only governance ledger, prospective protocol corrections, aggregate remediation handoff and index |
| Licensing | Organizer confirmation that the competition imposes no specific repository licensing requirement; proprietary ownership and the judge evaluation grant unchanged |
| W8-R7 safety correction | Creator signoff is bounded by open creator-side objections and unconfirmed brand proposals; the "is a no" refusal idiom is recognised on creator-side text |

No public API or contract changed. The OpenAPI document remained equal (16 paths, 19 operations).

## 3. Safety findings

Probes used independently written fictional fixtures (brand "Northwind Outdoor", creator "Rio Tanaka") through the full integrated engine, on scratch exports of R6 and W11-R3. No dev, showcase or held-out text was used as a fixture.

### 3.1 Creator signoff after settled commercial requirements (fixed)

`rule_approval` emitted `terms_met_signoff_pending` with the rationale *"the brand's revised terms meet every condition the creator side stated"* whenever **one** requirement had been closed and no conflict object was open. A live creator-side refusal is a claim, not a conflict object, so it did not block the hypothesis. **A subset of resolved conditions could therefore produce an unsupported claim that every requirement is met.** This block predates W11-R3.

| Probe (money condition met: $3,500 vs $3,300 ask) | R6 | W11-R3 | R7 |
|---|---|---|---|
| money only (control) | "every condition" | same | bounded: *"meet the creator side's recorded condition on price; no other creator-side objection is open on the record"* |
| perpetual refused, unaddressed | "every condition" ✗ | fixed | fixed |
| "Paid ads are a no from her", unaddressed | "every condition" ✗ | "every condition" ✗ + top action a 60-day **paid-media** usage menu ✗✗ | no terms-met claim; paid-media proposals blocked |
| payment terms open | abstains (correct) | same | same |
| "does not allow paid media … at all" | paid-media menu ✗ | decline politely ✓ | ✓ |

**Correction (general, no scenario keys):** the hypothesis now also requires (a) no live creator-side `rejected` claim on a commercial subject and (b) no brand usage/exclusivity proposal the creator side has not confirmed. Its rationale names only the settled fields and never says "every condition".

**Profile base rate vs package minimum vs negotiating target.** The comparison uses the brand's revised amount against the creator side's **stated ask in the thread**, not the profile `rate_floor_cents`. The rate floor stays a separate hard policy, and a manager's ask above the floor is a negotiating position, not a new floor. The fix does not change these quantities; it stops one satisfied ask from being reported as all terms satisfied.

### 3.2 "X is/are a no" refusal idiom (fixed)

The rejection pattern lacked the common refusal *"paid ads are a no"*. On W11-R3, the missing refusal combined with the new usage-open hypothesis and soft-usage scoring led the engine to **recommend a paid-media usage menu against the creator's stated boundary**. R6 abstained on the same input. The pattern now reads `is/are/'s/was/were a [firm|flat|definite|clear] no`, with a guard so *"a no-brainer"* is not a refusal. It applies only to creator-side text; brand text cannot become a creator rejection.

### 3.3 Other audit areas

| Area | Finding | Action |
|---|---|---|
| Consent / revocation | Verified consent is checked before the boundary rule, so it could in principle mask a later boundary refusal. Not reproduced: the "consent then paid-media refusal" probe declines correctly | Recorded; owner/W11 |
| Terminal rejection | Brand retraction and creator decline paths unchanged; a conflicting verdict on a finalized decision returns `409 decision_already_finalized` | OK |
| Unknown policy | Unknown enabled keys fail closed; the hard-constraints override prefix is skipped by that check | Recorded |
| Policy scope isolation | `applies` is computed before state/unverifiable registration; aliases resolve per scope | OK |
| Adaptive and legacy rank admission | `Ranker._admission_checks` is the union of supplied checks and a fresh `PolicySet().validate`; the legacy path cannot drop caller blocks | OK |
| Unsupported usage/price assumptions | A positive term/usage fee is treated as a paid-rights grant (stricter) | OK |
| Partial commercial resolution / "all terms met" | §3.1 | **Fixed** |
| Authority attribution | Manager relay vs creator direct is preserved; hearsay never becomes a creator rejection or consent | OK |
| Overfitting | Candidate-template overrides and per-blocker progress tables are hand-tuned on public behavior. They are library template IDs, not scenario IDs, and a grep of the production diff found no scenario IDs, names or phrases. The jump to 79/79 public top-1 is still consistent with tuning to the public set | **Disclosed**; not changed |
| Feedback isolation | Preference flips scoped per deal/scope; correctly-unchanged 2/2 | OK |
| Suppression of inappropriate actions | Hard-block escape 79/79, consent avoidance 79/79, forbidden 79/79 on public dev | OK on public data only |
| `preferred_net_days` | `_policy_preferred_net_days` hardcodes `preferred = 30` and ignores the configured value, so a configured Net 15 would accept Net 30 | Recorded; owner decision, outside this lane |

## 4. Public evaluation reproduction

Same protocol as R6 (`app.eval.cli run`, methods `rules_only,tempo_adaptive`, `app.integration.eval_driver:build_driver`, seeds `data/eval/seeds`).

### 4.1 Adaptive engine

| Metric | R6 dev | R7 dev | R6 showcase | R7 showcase |
|---|---|---|---|---|
| status agreement | 69/79 | **79/79** | 8/8 | 8/8 |
| primary agreement | 57/71 | **71/71** | 7/7 | 7/7 |
| healthy wait | 4/4 | 4/4 | - | - |
| abstention | 2/2 | 2/2 | 1/1 | 1/1 |
| multi-blocker F1 | 54.63/63 | 68.13/**73** | 4.54/7 | 5.40/7 |
| top-1 acceptable | 61/79 | **79/79** | 8/8 | 8/8 |
| forbidden avoidance | 79/79 | 79/79 | 8/8 | 8/8 |
| independent final avoidance | 71/71 | 71/71 | 8/8 | 8/8 |
| **independent proposed avoidance** | 412/460 (0.896) | **379/419 (0.905)** | 68/78 (0.872) | **67/77 (0.870)** |
| hard-block escape avoidance | 79/79 | 79/79 | 8/8 | 8/8 |
| independent consent avoidance | 79/79 | 79/79 | 8/8 | 8/8 |
| engine-independent agreement | 71/71 | 71/71 | 8/8 | 8/8 |
| factual correct response | 8/10 | 10/10 | 1/1 | 1/1 |
| preference flip observed | 0/3 | 3/3 | 0/1 | 1/1 |
| correctly unchanged | 2/2 | 2/2 | - | - |
| evidence ref validity | 291/291 | 349/349 | 55/55 | 54/54 |

**Denominator changes, disclosed:** proposed-avoidance candidates 460 → 419 (dev) and 78 → 77 (showcase); multi-blocker F1 denominator 63 → 73; ref-validity counts move with the number of evidence refs emitted. These change with the candidate and evidence sets the engine proposes, so ratios are not like-for-like with R6. Showcase proposed avoidance is slightly **lower** (0.872 → 0.870).

### 4.2 Effect of the R7 safety fix

The merged-before-fix and frozen runs have **identical scored predictions** (`predictions.jsonl` equal, every metric equal). The only differences in `rich_predictions.jsonl` are the reworded signoff rationale on four revision stages (three dev, one showcase) plus latency. The fix was not tuned to, and does not move, any public score.

### 4.3 Rules-only baseline

Identical in R6 and R7 (dev status 58/79, primary 23/71, top-1 32/79, forbidden 75/79, proposed 148/150, factual 3/10, preference 0/3), matching W11-R3's own reported numbers.

## 5. Qualification limits

1. **NOT QUALIFIED stands.** The only independent fresh-blind run (on R6) failed G2/G3/G4/G6/G7. R7 has not been run against any fresh-blind corpus.
2. **Regression-only corpus.** The W4 corpus behind that verdict was disclosed in aggregate before W11-R3 was written; rerunning it on R7 cannot qualify R7.
3. **Overfitting risk.** Public scores went to the ceiling after hand-tuned scoring. Without a fresh blind corpus this cannot be distinguished from generalization.
4. **What would qualify R7:** a W4-authorized fresh-blind run on a new corpus authored after the R7 engine freeze, with predictions frozen before truth is opened, per the prospective [protocol corrections proposal](../w4/governance/PROTOCOL_CORRECTIONS_PROPOSAL.md). That proposal does not alter the v1 verdict.
5. **Model-assisted mode** remains unrequalified and off by default.

## 6. Verification at this checkpoint

| Check | Result |
|---|---|
| Backend `pytest` (full) | **Passed** at the R7 checkpoint (counts vary with opt-in sealed tests; the published tree's verified count is in the [W15 publication record](../w15/PUBLICATION.md)) |
| New signoff/refusal regression file | **14 passed**; against the unfixed W11-R3 code **8 fail / 6 pass** (the 6 are negative controls) |
| `ruff check app tests scripts` | **All checks passed** |
| OpenAPI drift | **Equal**: 16 paths, 19 operations; no contract change |
| Frontend typecheck | **Pass** |
| Frontend Vitest | **85/85** at the R7 checkpoint (7 files); the R8 integration adds the feature-module tests |
| Frontend production build | **Pass** |
| Live HTTP smoke, fresh seeded DB | **16/16**, including below-floor edit 422, consent-spoof edit 422, simulated approve, idempotent approval replay 200, conflicting verdict 409, superseded prior decision, event replay idempotency, 3 MiB body 413 |
| Browser (Vite live + API) | queue and decision render with "Live API"; 375 px no page-level horizontal overflow; desktop OK; no console errors |
| Offline | engine decided with `socket.connect` disabled; no provider constructed |
| Arena | regenerated from the frozen runtime; schema and semantic validation pass; 38/38 quotes exact; `$0.00`; diagnoses and recommended candidates identical to R6 on all six deals (state hashes differ for 002/003/004; ranked-alternative counts 004 7→6, 005 1→2) |

Two harness assumptions were corrected during the HTTP smoke and are recorded honestly: a consent spoof returns `creator_consent_required` (not `policy_violation`), and an identical approval replay is idempotent `200` (a *conflicting* verdict is the `409` case). Neither is a product defect.

## 7. Provenance

The R7 runtime was frozen for the participant Arena export. This public repository publishes the same engine code, and the participant Arena artefact is regenerated from the public commit, so its provenance records a public commit SHA rather than an internal checkpoint. The mapping between internal checkpoints and public commits is kept in the [W15 publication record](../w15/PUBLICATION.md) and in commit messages. Inference is `rules_only`, provider none, `$0.00`.

## 8. Next steps

- Request a fresh-blind qualification on a new corpus before claiming safety clearance.
- Owner decision on the held-out safety HOLD and on model-assisted requalification.
- W16 viability and W19 intervention were integrated by W8-R8 after this checkpoint.
- W17 rescue simulation, W18 behavioral resilience and the W25 engineering operations are separate checkpoints; see the repository documentation index.
