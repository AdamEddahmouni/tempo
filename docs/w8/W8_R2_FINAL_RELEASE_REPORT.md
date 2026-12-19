# W8-R2 Final Pre-Qualification Release Report (W6 integrated)

- **Branch / worktree:** `wp/w8-release` / `.worktrees/w8-release`
- **Resumed from:** `3a28e79`
- **W6 checkpoint integrated:** `373771fc7a07703c02d381f4bd23eabc3aa234a5` (merge `62a1e96`)
- **Final release-candidate SHA:** the HEAD commit containing this report
  (`git rev-parse HEAD` on `wp/w8-release`; reported in the handoff message because a
  commit cannot contain its own SHA)
- **Mode:** deterministic `TEMPO_INFERENCE_MODE=rules_only`, **$0.00** inference
- **Held-out corpus:** not read, not run, not modified
- **Status:** **PRE-QUALIFICATION RELEASE CANDIDATE - NOT FROZEN.**
  Owner gates in §10 remain open.

> Internal synthetic benchmark - **NOT official OVO Arena accuracy**. No significance
> claim is made.

## 1. Checkpoint chain

| Step | Commit |
|---|---|
| Baseline | `48838242d2c13df495c45da60313ae00dcc7b936` |
| W5-R1 merge | `9923374` (`6ad6216`) |
| W1/W2 (W12) merge | `27a40e2` (`5d1526f`) |
| W4 protocol v2 merge | `a3e1223` (`275641d`) |
| W7 recovery merge | `0907025` (`6f2b5f0` code, `6b162d1` docs) |
| W9 docs merge | `8cfd3f9` (`176060f`) |
| W10 brand merge | `55661dd` (`7176115`) |
| W8 regression suite | `4490fc6` |
| W6-R1 merge | `62a1e96` (`373771f`) |

W6 is one commit on `wp/w5-remediation`; it touches only `frontend/**` and
`docs/w5/openapi.json`. After the merge, `git diff 373771f HEAD -- frontend/`
is empty: the integrated frontend is exactly W6's verified tree.

## 2. Contract reconciliation (regenerated, not accepted stale)

1. `backend/scripts/export_openapi.py` was run against the **integrated backend**
   (W5+W12+W4+W7+W8): OpenAPI 3.1.0, 16 paths, `info.title = "Tempo"`.
2. W6's new generator (`frontend/scripts/gen-types.mjs`) was run: it layers
   `docs/w5/openapi.json` `components.schemas` over the offline W0
   `contracts/schemas/` bundle and writes `frontend/src/api/contracts.gen.ts`.
3. Regeneration produced **no drift** against the merged files (`git diff` empty
   afterwards), proving W6's committed generated artifacts match the integrated
   backend. `contracts/schemas/**` was not modified by W6.

The generated types include `FeedbackRequest.creator_consent_confirmed`,
`preference_direction` (`prefer`/`over`/`weight_deltas`/`step`), `scope`,
`scope_id`, `valid_to`, `Decision.status`, and nullable
`FeedbackResponse.next_decision`/`diff`.

## 3. Verification results (final tree)

### 3.1 Backend

- `pytest tests` (rules-only): **719 passed, 14 skipped, 0 failed** (733 collected).
- `ruff check app tests scripts`: **All checks passed!**

### 3.2 Frontend (`frontend/`, `npm ci`)

- `npm run typecheck`: **pass**.
- `npm test`: **72 passed (6 files)** - the original 64 plus W6's 8 remediation tests.
- `npm run build`: **pass**; `index-EibVY-dP.js` 377.15 kB (gzip 112.77 kB),
  `index-B-4j2fl3.css` 25.97 kB (gzip 6.01 kB).

### 3.3 Real HTTP workflow (fresh showcase DB, rules-only)

**12/12 checks passed** on the final backend:

| Check | Result |
|---|---|
| `/api/meta` product and `/openapi.json` title | `Tempo`, "The right move, at the right time." |
| Six seeded deals | 6 |
| Hard-blocked edited acceptance | `422 policy_violation` |
| Approve consent-requiring action without attestation | `422 creator_consent_required` |
| Approve with attestation | `200`, `x-adi-decision-status: approved`, `next_decision: null`, `diff: null` |
| Re-approve with a different payload | `409 decision_already_finalized` |
| Event retry with the same `Idempotency-Key` | `201` then `200`, `x-adi-replayed: true` |
| Chunked 1.2 MB body (no `Content-Length`) | `413` |
| `preference_changed` with `prefer`/`over` | `200`, `weights_v2` |
| `GET /api/policies` | `200` |

### 3.4 Browser demonstration (`npm run dev:live` + real FastAPI + Chromium/DevTools MCP)

The in-app browser was not attached in this session, so the Chrome DevTools MCP was
used with a real Chromium. Port 8000 was already occupied by **another worktree's**
backend, so the integrated backend was run on `8765` and `dev:live` was started with
`VITE_API_PROXY_TARGET=http://127.0.0.1:8765` (the documented override). `npm run
dev:live` served `http://localhost:5173` with the `/api` proxy; `/api/meta` through the
proxy returned the Tempo product metadata.

Verified workflows in the browser against a clean public showcase database:

- **Live API Operations desk:** `Live API` badge, six deals, single-request queue, preview hydration.
- **Decision run:** ranked options, blocked-by-policy list, policy checks and evidence rendered.
- **Consent rejection:** approving without acknowledgement shows *"Creator consent confirmation
  required"* with the `creator_consent_confirmed=true` recovery guidance (the earlier
  `validation_error` was traced to a foreign backend on port 8000, not this tree).
- **Terminal disposition:** with consent acknowledged the decision becomes `approved`
  (simulated), no duplicate decision is created, and re-approval shows the finalized state.
- **Scoped directional feedback:** rejecting with *My preference changed* exposes
  objective/trade-off/step/scope controls; a creator-scoped submission produced
  `weights_v1 -> weights_v2`. API read-back: `deal_show_004` scoped = `weights_v2`,
  unrelated `deal_show_001` = `weights_v1`, manager default = `weights_v1` (no leak).
- **Intelligence Lab:** shows the scoped `weights_v2`, bounded-update explanation and
  preference-only diff.
- **Stale decision:** after a persisted policy change, the decision shows the stale notice,
  disables Approve ("Off because newer information or policy changes arrived"), and offers
  **Run the recommendation again**; re-running clears the notice.
- **Backend failure:** stopping the backend produced a non-destructive `502` alert while
  keeping navigation and the decision context; after restart, re-running recovered.
- **Console:** only the expected `502` resource error from the deliberate outage; no app errors.

### 3.5 CLI

`eval.cli list-methods`, `validate-dataset --dataset dev --data-root ..\data\eval\seeds`
and `w8_showcase.py held` all exit 0. `python -m app.cli arena --validate-only
arena/answers.json` fails on the stale committed artifact (§8).

## 4. No regression of the other workstreams

The complete backend suite (which contains every branch's regression tests) passes on
the W6-integrated tree:

- **W12 commercial reasoning:** all `tests/engine/test_w12_commercial_reasoning.py` and
  `tests/actions/test_w12_preferences_and_diff.py` tests pass, including multi-rival
  carve-outs, rejected-term modality, approval gating, revision satisfaction, net floors,
  disclosure remediation, healthy wait and NOOP diffs.
- **W5 safeguards:** `tests/api/test_w5_remediation.py` (18 tests) plus the W8 capture
  tests pass: hard-policy rejection, consent, staleness, terminal approval, scoped
  direction, rollback, idempotency, concurrency and chunked limits.
- **W4 evaluation:** protocol v2 tests pass; `data/eval/w4/protocol_v1.json` is unchanged
  from the baseline (`git diff 4883824..HEAD` empty).
- **W7 inference recovery:** every `tests/integration/test_inference_modes.py`,
  `tests/engine/test_diagnosis.py` model-fusion test, `tests/providers/test_adaption_provider.py`
  and `tests/qualification/` test passes; model-only hypotheses remain outside rule
  control flow and reused feedback diagnostics stay out of fresh counts.
- Public protocol v2 numbers are unchanged from the pre-W6 run (W6 is frontend-only).

## 5. Audit closure matrix (authoritative `FINDINGS_REGISTER.json` ids)

| ID | Sev | Status | Evidence / remaining |
|---|---|---|---|
| AUD-001 | P0 | **CLOSED** | W5 tests + HTTP `422 policy_violation` |
| AUD-002 | P0 | **PARTIALLY CLOSED - OWNER GATE** | README/CLI fixed (W9/W4/W8); no root `LICENSE`; Arena artifact regeneration pending |
| AUD-003 | P1 | **CLOSED** | W5 lifecycle/stale/consent tests + browser/HTTP verification |
| AUD-004 | P1 | **CLOSED** | W12 revision resolution; factual 0.300 -> 0.900 dev, 0.000 -> 1.000 showcase |
| AUD-005 | P1 | **CLOSED** | W5 transport/scope + W12 direction; browser scoped update |
| AUD-006 | P1 | **CLOSED** | W12 multi-rival/carve-out tests |
| AUD-007 | P1 | **CLOSED** | W12 modality/hard-cap tests |
| AUD-008 | P1 | **CLOSED** | W12 approval gating; dev forbidden 0.962 -> 1.000 |
| AUD-009 | P1 | **CLOSED** | W5 lock/rollback/idempotency tests; W8 capture test |
| AUD-010 | P1 | **CLOSED (measurement)** | Protocol v2 independent grading, clustered CIs, honest baseline labels |
| AUD-011 | P2 | **OPEN - DOCUMENTED LIMITATION** | Required top-1 flips 0/3 dev, 0/1 showcase; bounded updates and no-flip controls pass |
| AUD-012 | P2 | **CLOSED** | W5 middleware/field bounds + HTTP `413` |
| AUD-013 | P2 | **PARTIALLY CLOSED** | `response_schema` present and breaker reset moved after validation (W7); no session call/cost budget cap |
| AUD-014 | P2 | **CLOSED** | W12 abstention outranks the ungrounded budget question |
| AUD-015 | P2 | **PARTIALLY CLOSED** | Price pro-rated from the manager quote, description matches params, consent path escalates; `paid_media` remains False |
| AUD-016 | P2 | **CLOSED** | W12 net floor, disclosure remediation, ISO/SLA healthy wait (3/4) |
| AUD-017 | P2 | **PARTIALLY CLOSED** | Sign-aware keys and NOOP fixed; counts survive rollback but are not rehydrated after restart |
| AUD-018 | P2 | **CLOSED** | W6: strictPort, Tempo brand, relationship-safety label, humanized labels, queue fan-out, rules-only `use_llm:false`, scoped lab; fixture mode remains the documented offline default with a visible `Demo data` badge |
| AUD-019 | P2 | **PARTIALLY CLOSED** | `*.db` ignore and provenance docs fixed; `llm_provider: "none"` and artifact regeneration pending |
| AUD-020 | P2 | **OPEN - DOCUMENTED LIMITATION** | Live `model_assisted` unqualified; no online CVE scan performed |
| AUD-021 | P3 | **DOCUMENTED LIMITATION** | Synthetic in-distribution corpus disclosure |
| AUD-022 | P3 | **DOCUMENTED LIMITATION** | Local single-operator boundary |

Earlier W9 documents used a different AUD numbering; the register and this matrix are
authoritative.

## 6. Remaining limitations

- Preference adaptation: required top-1 flips still unobserved (`AUD-011`); updates are
  bounded and corroborated but never forced.
- 8 of 79 dev stages carry declared policy kinds the W4 evaluator cannot check; they are
  counted as unverifiable, never as passes.
- Rules-only mode always reports an honest degraded reason
  (`reliability.no_degraded_mode = 0` by construction).
- Latency figures are in-process (2.58 ms mean / 5 ms p95 dev). The browser/HTTP runs are
  local loopback.
- The W4 evaluator is an independent approximation; the rules baseline is an internal
  keyword heuristic, not an LLM competitor.
- Corroboration counters are not rehydrated across process restart (`AUD-017` residual).
- The Adaption provider has no session call/cost budget cap (`AUD-013` residual); the
  qualification ledger enforces campaign caps externally.

## 7. Instructions for W7 live qualification

Prerequisites and exact commands: [`docs/w7/QUALIFICATION_COMMANDS.md`](../w7/QUALIFICATION_COMMANDS.md),
[`docs/w7/INFERENCE_ACCEPTANCE_CRITERIA.md`](../w7/INFERENCE_ACCEPTANCE_CRITERIA.md),
[`docs/w7/INTEGRATED_MODEL_MATRIX.md`](../w7/INTEGRATED_MODEL_MATRIX.md),
[`docs/w7/INTEGRATED_QUALIFICATION_PLAN.md`](../w7/INTEGRATED_QUALIFICATION_PLAN.md).

1. Owner (Adam) must authorize paid inference with a campaign cap and confirm the
   500-credit reserve; no inference was authorized or run here.
2. Use a clean checkout of the frozen release commit and set
   `TEMPO_INFERENCE_MODE=model_assisted`, `ADI_LLM_PROVIDER=adaption`,
   `ADAPTION_API_KEY` from a local secret source, the role models from
   `INTEGRATED_MODEL_MATRIX.md`, and an absolute `ADAPTION_USAGE_LEDGER` outside the checkout.
3. Run the preflight, then the pre-registered Stage A gate and the full Stage B (64 dev
   scenarios / 79 stages) and Stage C (matched single-prompt baseline) plan. Stage D only
   if triggered.
4. Audit the ledger (`--since ... --cap ...`), keep the reserve floor, and record the
   manifest, commit, cost and gate results. Do not compare model-only unconfirmed
   hypotheses as blockers. Do not run W4 held-out Stage E under a W7 approval.
5. Current evidence: Phase 4B final clean Stage A at `6f2b5f0` passed (0 errors/0 warnings,
   degraded 0/8, 21 calls, $0.006642). Full Stage B/C remains required before any
   model-assisted claim.

## 8. Instructions for W4 held-out qualification

Prerequisites: [`docs/w4/HELDOUT_QUALIFICATION_PREREQUISITES.md`](../w4/HELDOUT_QUALIFICATION_PREREQUISITES.md).
Protocol: [`docs/w4/PROTOCOL_V2.md`](../w4/PROTOCOL_V2.md) and
`data/eval/w4/protocol_v2.json`.

1. Written authorization from Adam for that run only.
2. Custody stays outside the checkout (`W4_HELDOUT_HOME`, default
   `%USERPROFILE%\.w4_heldout`); set `W4_QUALIFICATION_RUN=1`.
3. `python -m app.eval.cli verify-heldout` must print
   `OK: 29 scenarios, hash matches the manifest`.
4. Freeze predictions first, then load truth:
   `python -m app.eval.cli run --dataset heldout --methods rules_only,tempo_adaptive --engine-driver app.integration.eval_driver:build_driver --authorize-heldout --out-root <private dir> --run-id heldout_v2`.
5. Report aggregate-only metrics with exact numerators/denominators, `scenario_count`,
   `stage_count` and scenario-clustered intervals. Never copy held-out inputs, truth,
   per-case predictions or raw output into the checkout. No scenario may be dropped after
   seeing results, and no code, prompt or threshold may be tuned on held-out results.

## 9. Arena artifact and screenshot hygiene

- `arena/answers.json` is **stale** and must not be treated as current: its provenance
  `dataset_sha256` (`3e154f...`) does not match the current public showcase corpus
  (`8bf184...`), and `--validate-only` fails. A fresh export from the integrated engine is
  deterministic and schema-valid with all quotes exact (`38/38`; the committed artifact has
  45). Regeneration is explicitly deferred to post-freeze; do not hand-edit it.
- All committed verification images were byte-scanned for `sk-`, `ADAPTION_API_KEY`,
  `api_key`, `Bearer`, `heldout`, `w4_heldout`, `password`, `secret` and `authorization`.
  No PNG text chunks exist. The only `sk-` match is random compressed pixel data in
  `01-desktop-operations-live.png` (surrounding bytes are binary noise, not text).
  The W6 screenshots were produced from the public showcase corpus in rules-only mode per
  its handoff; no private corpus, credentials or runtime database is committed.

## 10. Final release blockers and owner gates

1. **Root `LICENSE`** - owner must select and authorize a license (MIT recommended in
   `docs/DISCLOSURES.md`). No license was added.
2. **Arena artifact regeneration** - after freeze, regenerate, validate, commit and record
   the `HEAD~1` tree-equivalence check.
3. **W7 live qualification** - full Stage B/C required before any model-assisted claim.
4. **W4 held-out qualification** - only with written owner authorization.
5. **AUD-011** - preference flips remain unobserved and are documented.
6. Optional residuals: `AUD-013` call budget, `AUD-015` paid-media flag, `AUD-017`
   restart rehydration, `AUD-019` `llm_provider` label.

No push, no merge into `main`, no paid inference, no held-out access, no Arena
regeneration and no license selection were performed.
