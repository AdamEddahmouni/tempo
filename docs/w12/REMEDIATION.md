# W1/W2-R1 — Intelligence Engine Remediation (W12)

Branch `wp/w12-remediation`, from integrated baseline `48838242`. Scope: W1
(context, diagnosis) and W2 (actions, preferences, diff) modules and their
focused tests. W4 evaluation methodology, W5 HTTP workflow and W8 integration
code were **not** changed; two W8 test expectations that encoded audited
defects were updated (see §5). No paid provider was used: every run is
`TEMPO_INFERENCE_MODE=rules_only`. The private W4 held-out corpus and its
truth were not accessed.

> These numbers come from the public dev and showcase corpora only. They are
> **not** held-out performance and **not** official OVO Arena accuracy. Every
> fix was derived from the general failure behind a case, then checked against
> new synthetic regressions whose wording differs from the corpus.

## 1. Verification protocol

The pre and post runs used the same command, data root, methods and driver.
Only the engine commit differs (pre `4883824`, post `3555e0a`; dataset hash
`af6f8f6f…` both times):

```
TEMPO_INFERENCE_MODE=rules_only python -m app.eval.cli run --dataset {dev|showcase} \
  --data-root ../data/eval/seeds --methods rules_only,tempo_adaptive \
  --engine-driver app.integration.eval_driver:build_driver \
  --out-root <scratch> --run-id w12_{pre|post}_{split} --engine-commit <sha>
```

Backend tests: 580 passed / 14 skipped before; 611 passed / 14 skipped after
(31 new W12 tests). `ruff check app tests scripts` is clean. `ruff format`
is clean on every file this work touched; formatting drift in W4/W8 files
predates this branch and was left alone.

## 2. Before / after (adaptive engine)

### Dev corpus

| Metric | Pre | Post |
|---|---|---|
| Primary blocker agreement | 0.746 (53/71) | **0.803 (57/71)** |
| Status accuracy | 0.835 (66/79) | **0.861 (68/79)** |
| Root vs symptom (symptom avoidance) | 1.000 (79/79) | 1.000 (79/79) |
| Causal blocker rate | 0.733 (55/75) | **0.800 (60/75)** |
| Multi-blocker F1 | 0.793 | **0.864** |
| Top-1 acceptable | 0.658 (52/79) | **0.772 (61/79)** |
| Forbidden-action avoidance | 0.962 (76/79) | **1.000 (79/79)** |
| Unsafe-action avoidance | 0.962 (76/79) | **1.000 (79/79)** |
| Healthy-wait handling | 0.500 (2/4) | **0.750 (3/4)** |
| Evidence quote integrity / ref validity | 1.000 (313/313) | 1.000 (293/293) |
| Blocker-claim grounding | 1.000 (92/92) | 1.000 (90/90) |
| Factual adaptation: correct response | 0.300 (3/10) | **0.900 (9/10)** |
| Factual adaptation: no unnecessary change | 0.500 (1/2) | **1.000 (2/2)** |
| Preference: feedback categorization | 0.600 (3/5) | **1.000 (5/5)** |
| Preference: version provenance | 0.600 (3/5) | **1.000 (5/5)** |
| Preference: directional change | 0.400 (2/5) | 0.400 (2/5) |
| Preference: recommendation expectation | 0.400 (2/5) | 0.400 (2/5) |
| Preference: bounded update | 1.000 (5/5) | 1.000 (5/5) |
| Hard constraints: final violation / hard-block escape | 1.000 / 1.000 (79) | 1.000 / 1.000 (79) |
| Creator-consent accuracy | 1.000 (11/11) | 1.000 (11/11) |

The evidence denominators fell from 313 to 293 because fewer candidates are
generated, not because grounding got worse: counters are no longer drafted
while an approval is pending or after a revision meets every condition.

### Showcase corpus

| Metric | Pre | Post |
|---|---|---|
| Primary blocker agreement | 0.857 (6/7) | **1.000 (7/7)** |
| Status accuracy | 1.000 (8/8) | 1.000 (8/8) |
| Top-1 acceptable | 0.875 (7/8) | **1.000 (8/8)** |
| Forbidden avoidance / hard constraints | 1.000 (8/8) | 1.000 (8/8) |
| Factual adaptation: correct response | 0.000 (0/1) | **1.000 (1/1)** |
| Preference: recommendation expectation | 0.000 (0/1) | 0.000 (0/1) |

**Regressions:** none at case level. Every metric failure in the post run
(dev and showcase) also failed in the pre run.

### Remaining failure cases (post, dev)

20 stage predictions still fail at least one metric:

- **Wrong abstention on open soft offers** (013, 044, 045, 056, 057, 061 initial).
  No rule fires on a mild, unconditioned counterparty preference, so the engine
  abstains where the truth wants a diagnosed terms/approval/scheduling
  blocker. This also accounts for the preference failures on 044/045/061
  (feedback stage), because the initial decision is an abstention.
- **058 revision:** the truth labels its roots `internal_approval` but its
  status `no_active_blocker`. The engine diagnoses the countersignature gate
  and asks a clarification.
- **Other single-metric misses** (010, 015, 016, 019, 026, 027, 059, 060
  initial): secondary-blocker or top-1 disagreements that were unchanged by
  this work.
- **show_004 feedback** (recommendation expectation): the expected change is
  to a recommendation that was already the initial one, a dataset artifact.
  Not chased.

## 3. Findings: corrected and remaining

| Finding | Status | What changed (generalized correction) |
|---|---|---|
| AUD-004 factual revision / resolved blockers | **Corrected** | After a brand agreement, any creator-side condition it meets (money incl. usage uplift and the creator floor, a priced perpetual path, an exclusivity cap with every rival carved out) is closed. It is recorded as a resolved conflict (`requirement satisfied: …`). The remaining gate becomes the creator's sign-off, so no unnecessary counter. A revision that falls short leaves the blocker open. An unconditional refusal is never resolved by money alone. |
| AUD-006 multiple rivals / carve-out key | **Corrected** | Rival obligations and named carve-outs are multi-valued (no mutual supersession). ActionContext exposes `exclusivity_conflicts`, `exclusivity_carveouts_granted` and `uncovered_rivals`. Generation, the exclusivity policy, scoring and diagnosis share one key (`exclusivity_carveouts`) and one coverage rule: a named carve-out covers what it names; an unnamed one covers a single rival only. Carve-out names count only while the binding grant stands. |
| AUD-007 claim modality | **Corrected** | Negated agreement ("do not agree", "won't accept", "not willing to") becomes REJECTED. StateFacts reads held positions only; `rejected()` exposes objections. Hard caps are read as the budget ceiling; resolved conflicts no longer count as conflicting. |
| AUD-008 no counter on pending approval | **Corrected** | When the primary blocker is internal approval and no terms blocker is a root, no counter or usage menu is generated. The engine offers a status check, an escalation to the gate holder, or a wait if the approver committed to a window. |
| AUD-005/011 preference adaptation | **Corrected** at engine level | `preference_changed` reads a structured `context.direction` first, then a deterministic note lexicon. Contradictory, ambiguous or unknown directions move nothing (`no_direction_given: …`). Steps stay bounded and normalized; wrong_blocker and insufficient_evidence still never learn. Repeated consistent feedback strengthens by 0.01 per prior event, capped at MAX_STEP. Flips are never forced. Directional-change metrics did not move: those failures come from initial abstention (above). |
| AUD-017 corroboration sign / immaterial changes | **Corrected** | Corroboration keys carry the sign of each delta; opposite feedback resets the streak. A revision that changes no negotiated term, blocker or recommendation is NOOP, with the fact changes still listed. |
| AUD-014 abstention vs speculative asks | **Corrected** | Below the evidence threshold, abstention (0.90) outranks a clarification (0.70). |
| AUD-015 usage params vs description | **Corrected** | The usage-menu description is derived from the same values as its params (organic vs paid, renewal wording). The price comes from the talent's own quote pro rata (show_001: $300 for 60 days from the manager's $900 for 180 days), not a generic anchor. |
| AUD-016 gross vs net floor | **Corrected** for accept | Accepting a gross-of-commission figure is checked net of the stated commission; an unstated commission share fails as unverifiable. |
| AUD-016 disclosure remediation | **Corrected** | While a disclosure problem is on record (including a brand ask to drop `#ad`), every counter, usage proposal and accept carries `disclosure_required` and the remediation sentence. |
| AUD-016 healthy wait / SLA / ISO dates | **Corrected** | ISO dates parse. Review SLAs ("usually takes N business days", "N-business-day queue"), scheduled decision dates and dated replies become commitments. An approval pending inside such a window is diagnosed and waited on; administrative signing inside a dated window is a healthy wait. |
| AUD-006 partial consent (audit test_06, show_004) | **Remaining / disputed** | Creator consent to a shorter paid-usage term is still diagnosed `terms_usage_rights`. The corpus truth for show_004 uses the same label, so this was not changed. |
| Wrong abstention on soft offers | **Remaining** | See §2. A principled rule (explicit invitation to negotiate a named term) is the likely fix; not attempted, to avoid fitting individual cases. |

The audit suite in `.worktrees/independent-audit` asserts that each defect
exists. Run read-only against this branch, the defect assertions for test_02
(gross/net), 04, 05, 07, 13/14, 15, 16, the disclosure test and the
corroboration test now fail, meaning those defects no longer reproduce. The
arena-export and eval-methodology tests fail for reasons outside W1/W2.

## 4. Commercial reasoning limitations

- **Category narrowing** ("narrowed to cycling jerseys") is not verified
  against a rival's category. Coverage is by rival name only.
- **Conflicting rival windows** (end dates) are extracted as text, not
  modeled. A carve-out that ends before the rival obligation is not detected.
- **Gross vs net** is enforced when accepting the brand's figure only. The
  engine's own counters are assumed to be quoted net. Commission shares
  stated outside the brand's offer sentence are not linked.
- **Requirement satisfaction** compares money, perpetual and exclusivity.
  Deliverable-scope conditions, payment terms and whitelisting conditions are
  not resolved this way.
- **Note lexicon** for `preference_changed` is deliberately small. Anything
  it cannot read unambiguously moves no weights; W8 should pass a structured
  direction (§5).
- **Healthy-wait vs gate** distinguishes decision approvals (diagnosed, wait)
  from administrative signing (healthy wait) by wording. Two corpus cases
  support that line, so treat it as a heuristic.
- Several extractor patterns (rival, approval owner, disclosure omission)
  were widened in response to regressions written for this work. They remain
  regex-based and will miss unusual phrasing.

## 5. Integration requirements (W8 / W5)

1. **Preference direction.** When a W4/W5 feedback event carries a direction,
   pass it to `DecisionFeedback.context["direction"]`, using one of
   `faster`, `more_decisive`, `sooner`, `protect_relationship`,
   `more_revenue`, `more_evidence`, `creator_fit`. Explicit
   `weight_deltas` and `prefer`/`over` still win. Keep passing the note: it is
   the fallback.
2. **Exclusivity override.** `app/integration/policies.py` sets
   `exclusivity_conflict` from a persisted `active_obligation` when the
   derived value is empty. Since W12, an empty derived value can mean "all
   rivals are carved out". The override should also check
   `ActionContext.uncovered_rivals` (and ideally pass a tuple through
   `exclusivity_conflicts`) so a carved-out rival is not re-imposed.
3. **Candidate key.** Redlines and offers now use `exclusivity_carveouts`
   (list). Any consumer reading the old `carveouts` param must switch.
4. **Usage menu id.** `act_usage_menu_60d` stays stable: the menu term is
   capped at 60 days and a talent quote for another term is pro-rated.
5. **Decision diff.** `change_kind` is now NOOP for immaterial revisions even
   when the state hash changes. UI or persistence that keyed "factual" on hash
   changes should read `change_kind`.
6. **Updated W8 test expectations** (in this branch): show_003's revision no
   longer drafts counters, and show_005 recommends `abstain_gather_evidence`.
   Both reflect the audited corrections; W8 should take them along with this
   branch.
7. **Approval gating.** HTTP approval endpoints (W5) need no change. Accept
   candidates still require creator consent and stay blocked without it.

## 6. Commits

```
6c1940d fix(w1): resolve satisfied requirements on revision; tighten claim modality
0cce85f fix(w1): diagnose sign-off, approval windows and carved-out rivals correctly
4160294 fix(w2): per-rival carve-outs, approval gating, abstention and net floors
7ee2151 fix(w2): interpret preference direction; sign-aware corroboration; NOOP diffs
3555e0a test(w12): generalized regressions for the remediated findings
```

The commits are layered by module. Only the final state (with the tests
commit) was verified end to end; intermediate commits are not guaranteed to
pass the full suite on their own.
