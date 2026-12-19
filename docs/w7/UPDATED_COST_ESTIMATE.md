# W7 Updated Cost Estimate - Integrated Qualification (Phase 3)

**Workstream:** W7 | **Status:** ESTIMATES ONLY - NOT QUOTES. Phase 4 Stage A spent **$0.010448** and failed; Phase 4B recovery campaign spent **$0.190662 reported / $0.206778 worst-case** across 340 entries vs 15-credit cap = PASS, and final Stage A passed at `6f2b5f0`. See §7, §8 and [PHASE4B_RECOVERY_REPORT.md](PHASE4B_RECOVERY_REPORT.md).
**Source:** `python -m app.qualification.cli estimate` (catalog `w7_integrated_catalog_v1`, commit `5228b65`). Prices are the measured Adaption table (credits per 1M tokens, 1 credit treated as 1 USD platform usage). Authoritative spend is the Adaption usage ledger.

---

## 1. Verified balance, reserve and historical spend

| Item | Value | Status |
|---|---|---|
| Last verified Adaption balance | **1,499.92248 credits** | Verified 2026-12-18 from the free invent-estimate response; **re-read before every live stage** |
| Reserve floor | **500 credits** | Inviolable; preflight refuses any live run where `balance - cap < 500` |
| Historical W7 live spend | 112 ledger entries: **$0.044588 reported** + 1 unknown-cost failure bounded at **$0.000942**; conservative all-in < **0.1 credit** | Measured through Phase A/B/B2 |
| Planned W7 hard caps, Stages A-D | **47 credits** | Per-stage caps 2 + 10 + 25 + 10; Stage D only if triggered |
| Balance after maximum A-D spend | **>= 1,452.92 credits** | Still >= 952.92 above the 500 reserve |
| Stage E (W4-owned) | ~10 credits reference cap (not in W7's 47) | Requires separate W4/Adam authorization |

The 500-credit reserve strategy from `CREDIT_BUDGET.md` is preserved. Caps are hard ceilings, not expected spend; the expected spend is two orders of magnitude smaller.

## 2. Token profile assumptions

All per-call token figures are **estimates** (conservative uplifts of W7 Phase B/B2 measured means and fixtures):

| Condition | Role / prompt | Model | Input / output / max output tokens per call |
|---|---|---|---|
| Integrated Tempo model-assisted | extract_claims | gemma-4-31b-it | 1,200 / 700 / 1,200 |
| Integrated Tempo model-assisted | diagnose | gemma-4-31b-it | 500 / 300 / 1,200 |
| Integrated Tempo model-assisted (Stage D) | diagnose | deepseek-v4.1-flash-1017 | 500 / 1,800 / 3,000 |
| Integrated Tempo model-assisted | propose_actions | gemma-4-31b-it | 500 / 400 / 900 |
| Single-prompt baseline | diagnose_single_prompt | gemma-4-31b-it | 2,500 / 600 / 1,200 |
| Single-prompt baseline Stage D | diagnose_single_prompt | deepseek-v4.1-flash-1017 | 2,500 / 1,800 / 3,000 |

Call model (verified from pinned W8 code): 3 calls per decision cycle (extract -> diagnose -> propose); revision stages rerun the cycle; feedback stages make no call; `EXPLAIN` is never called. Showcase = 6 scenarios / 8 stages / 7 cycles = 21 Tempo calls. Dev = 64 / 79 / 74 = 222 Tempo calls + 79 single-prompt calls = 301 live calls.

Multipliers: **conservative** = estimate x 1.5 (normal repair/retry noise); **worst-case** = every call at its `max_output_tokens` ceiling x 4 (one schema repair + one transport retry). Prices: gemma-4-31b-it 0.09/0.34; gemma-4-26b-a4b-it 0.077/0.26 (configured for explain, never called); deepseek-v4.1-flash-1017 0.30/1.20.

## 3. Stage estimates

| Stage | Corpus (scenarios / stages / cycles) | Conditions | Live calls | Tokens in / out (live) | Estimate | Conservative | Worst-case ceiling x4 | Hard cap |
|---|---|---|---|---|---|---|---|---|
| **A** Smoke | showcase (6 / 8 / 7) | `tempo_rules` (offline) + `tempo_model_assisted` | 21 | 15,400 / 9,800 | **$0.004718** | $0.007077 | $0.036960 | **2 credits** |
| **B** Representative dev | dev (64 / 79 / 74) | `tempo_rules` (offline) + `tempo_model_assisted` | 222 | 162,800 / 103,600 | **$0.049876** | $0.074814 | $0.390720 | **10 credits** |
| **C** Controlled comparison | dev (64 / 79 / 74) | `rules_only`, `tempo_rules`, `tempo_mock`, `llm_single_prompt_mock` (0 calls) + `tempo_model_assisted` (222) + `llm_single_prompt_live` (79) | 301 | 360,300 / 151,000 | **$0.083767** | $0.125650 | $0.590748 | **25 credits** |
| **D** DeepSeek diagnosis (conditional) | dev (64 / 79 / 74) | `tempo_rules` (reuse Stage C control) + `tempo_model_assisted` (222) + `llm_single_prompt_live` (79) | 301 | 360,300 / 356,800 | **$0.439828** | $0.659742 | $2.741232 | **10 credits** |
| **E** W4 held-out (estimate only, W4-owned) | w4_v1 (29 / ~36 / ~34) | `tempo_model_assisted` (102) + `llm_single_prompt_live` (36) | 138 | 164,800 / 69,200 | $0.038360 | $0.057540 | $0.270672 | W4-owned (10 reference) |
| **A-D total** | - | - | **845** | - | **$0.578189** | **$0.867283** | **$3.759660** | **47 credits** |

### Per-condition detail

| Stage | Condition | Calls | Input tokens | Output tokens | Output ceiling tokens | Estimate | Worst-case |
|---|---|---|---|---|---|---|---|
| A | tempo_model_assisted (Gemma defaults) | 21 | 15,400 | 9,800 | 23,100 | $0.004718 | $0.036960 |
| B | tempo_model_assisted (Gemma defaults) | 222 | 162,800 | 103,600 | 244,200 | $0.049876 | $0.390720 |
| C | tempo_model_assisted (Gemma defaults) | 222 | 162,800 | 103,600 | 244,200 | $0.049876 | $0.390720 |
| C | llm_single_prompt_live (Gemma 31B) | 79 | 197,500 | 47,400 | 94,800 | $0.033891 | $0.200028 |
| D | tempo_model_assisted (DeepSeek diagnosis) | 222 | 162,800 | 214,600 | 377,400 | $0.209938 | $1.366632 |
| D | llm_single_prompt_live (DeepSeek V4.1 Flash) | 79 | 197,500 | 142,200 | 237,000 | $0.229890 | $1.374600 |
| E | tempo_model_assisted + llm_single_prompt_live (W4) | 138 | 164,800 | 69,200 | 155,400 | $0.038360 | $0.270672 |

Stage D breakdown (Tempo assisted): extract 74 calls est $0.025604; diagnose DeepSeek 74 calls est $0.170940; propose 74 calls est $0.013394. Single prompt DeepSeek 79 calls est $0.229890.

## 4. Why these estimates differ from the old 12k/2.7k profile

`CREDIT_BUDGET.md` used an early planning assumption of 12,000 input + 2,700 output tokens per decision (~$0.002 all-Gemma). That was a placeholder before live measurement. Measured W7 Phase B2 dev means were far smaller (diagnose ~431 input / 167 output; propose ~321 / 61), and the integrated engine's prompts are stage-scoped, not full transcripts repeated three times. The catalog's per-role profiles (1,200/700 extract, 500/300 diagnose, 500/400 propose) deliberately uplift those measurements and remain intentionally conservative. The single-prompt baseline sees the full stage input (2,500 input / 600 output assumed). Stage D uses 1,800 output tokens per DeepSeek call, below the 3,000 ceiling because reasoning models returned valid output at 3,000 and typically use fewer; the worst case uses the full 3,000 ceiling.

## 5. Uncertainties and controls

- **Prompt size drift:** if W8 changes engine prompts before qualification, the token profile changes; re-run `estimate` baseline probe on `tempo_rules`? (Token estimates remain plan inputs; actual spend comes from the ledger.) Re-check after any W8 code change beyond docs.
- **Retries/repairs:** one schema repair and one transport retry are included in the worst case (x4 output ceiling). A provider retry can double billed input and output; the ledger captures reported usage, and failed/truncated calls record reported usage or a bounded unknown cost.
- **W8 call-topology change:** if W8 starts calling `EXPLAIN` or adds a model call per stage, the call counts increase; the 47-credit cap still bounds spend, but the estimate must be updated before running.
- **Stage D conditional:** if the trigger does not fire, Stage D is skipped and actual authorized cap is 37 credits (2 + 10 + 25). Stage D alone is 10 credits and its worst case ($2.74) is the largest single component.
- **Cap enforcement:** preflight checks per-run `balance - cap >= 500`; gate checks cumulative ledger worst-case against the stage cap using `--ledger-since` (a live gate fails closed when the audited ledger window has zero entries); operators must run the ledger audit after every live run and stop at 75% cap before completion. Keep the campaign ledger and report outputs in `.worktrees/w7-qual-runtime/` outside the qualification checkout.
- **No Adaptive Data or training costs are included**; none is authorized or recommended (see `E2_ADAPTIVE_DATA_EXPERIMENT.md`, `SPECIALIZED_MODEL_GATE.md`, and `W8_W4_HANDOFF.md` §8).

## 6. Recommended authorization request (not yet approved)

1. **Stage A:** cap **2 credits** (21 calls, worst-case $0.037). Stop and review before B.
2. **Stages B + C:** cap **10 + 25 = 35 credits**; **523 live calls total (B 222 + C 301 = 523, not 223)**; worst-case $0.98. Only after A passes. B before C; Stage C comparison decides model value/architecture.
3. **Stage D (conditional):** cap **10 credits** (301 calls; worst-case $2.74) only if the Stage C diagnosis trigger fires (`primary_agreement < 0.80` or `multi_blocker_f1 < 0.82`); otherwise not run.
4. **Total W7 ceiling for A-D:** **47 credits**, against a verified balance >= 1,499.92 and a 500-credit floor, leaving >= 1,452.92 credits after the maximum.
5. **Stage E:** W4-owned, separate authorization and custody; W7 will only prepare the go/no-go recommendation.

Each live run requires the current verified balance, a stage approval id, `--authorize-live`, explicit timeout/retry/ledger env and `--expect-commit` of the isolated qualification checkout.

## 7. Phase 4 actual spend and outcome (2026-12-19)

- Authorization: Stage A cap 2; B 10; C 25; D 10 conditional; total 47; reserve floor 500.
- **Stage A live attempt 1 (`4c0cedc`):** 14 calls (extract 7, diagnose 7, propose 0), reported **$0.004448**; gate FAIL `degraded_rate 1.000` (W8 eval-driver ActionEngine wiring defect).
- **Stage A live attempt 2 (`2b847c0`, wiring fixed):** 21 calls (extract 7 incl. 1 truncation, diagnose 7, propose 7), reported **$0.006000**; gate FAIL `degraded_rate 0.875 > 0.50` (all other mandatory checks PASS).
- **Cumulative Stage A / campaign:** 35 entries (33 success, 2 reported truncation errors; extract 14, diagnose 14, propose 7; all `gemma-4-31b-it`), **$0.010448 reported and worst-case**, 0 unknown-cost entries, 0 forbidden models; ledger cap check PASS against $2.00 Stage A cap and $47 ceiling.
- **Balance:** last verified **1,499.918025 credits** before attempt 2 (free estimate); not re-read after attempt 2 because live calls stopped at the hard gate. Reserve floor 500 untouched.
- **Stages B/C/D not run** (Stage A failed); no B/C/D spend. Under the registered plan B + C would be **523 live calls** (222 + 301), not 223. Recommended frozen configuration: deterministic `tempo_rules` (`rules_only`). Full details: [PHASE4_INTEGRATED_QUALIFICATION_REPORT.md](PHASE4_INTEGRATED_QUALIFICATION_REPORT.md).

## 8. Phase 4B targeted recovery campaign actual spend (2026-12-19)

- Authorization: approval `W7-P4B-DIAG-20261219`, new cumulative campaign cap **15 credits**, mandatory reserve **500**, public dev/showcase only, no Qwen, no Adaptive Data/training, no held-out. Original B/C/D/E were not resumed.
- **Actual campaign cost (final audit):** reported **$0.190662** across 323 reported-cost entries (340 entries: 309 success, 31 errors). 17 unknown-cost HTTP-429 entries bounded at **$0.016117**; **worst-case $0.206778** vs $15 cap = PASS; forbidden models 0; parse errors 0; assumed models 0. Model reported: gemma-31 $0.066316 (plus unknown bound), gemma-26 $0.005186, DeepSeek $0.119160. Campaign ledger audit: `ledger_phase4b_campaign_auditfix.txt`.
- **Model role cost insight:** DeepSeek accounted for $0.119160 (about 63% of reported spend) in role experiments and still truncated; gemma-31 for all final runs includes both Stage A reruns. The 17 HTTP-429 errors cost $0 reported and add only the bounded unknown amount.
- **Balance:** 1,499.912014 at campaign start -> 1,499.737319 before earlier Stage A -> 1,499.727850 after earlier Stage A -> **1,499.721196** free check after final Stage A; reserve 500 untouched. Prior Phase 4 spend $0.010448 remains separate (cumulative integrated ledger 375 rows, about $0.201110 reported).
- **Stage A clean reruns:** at `8db68be`: offline rules $0; live model-assisted 21 calls **$0.009462**; gate PASS 0 errors/0 warnings, degraded 0/8. At final `6f2b5f0` (audit fixes): offline rules $0; live model-assisted 21 calls **$0.006642**; gate PASS 0 errors/0 warnings, degraded 0/8. Stage B final2 10 stages **$0.008267**; Stage C final 17 stages **$0.009672**. All failed/pre-fix attempts and both Stage A runs are listed in the report and sanitized 340-row ledger snapshot `phase4b_usage_ledger_sanitized.jsonl`; none is omitted.
- **Updated estimates:** catalog profiles were revised to bounded extraction ceiling 2,000 tokens, diagnosis/proposal ceilings 900, DeepSeek diagnose/single-prompt floor 4,000; Stage A estimate is now 21 calls / $0.006 estimated / $0.049 worst-case (still within 2-credit stage cap). Full details: [PHASE4B_RECOVERY_REPORT.md](PHASE4B_RECOVERY_REPORT.md).
