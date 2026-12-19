# E2 - Adaptive Data Enhancement Experiment Design

**Workstream:** W7 | **Status:** DESIGNED, NOT LAUNCHED | No Adaption dataset job has been created.
**Authorization needed before launch:** Adam's explicit approval plus a per-job credit cap.

---

## 1. Question

Does Adaption enhancement of W3's rendered development corpus improve the corpus's realism and diversity **without damaging label integrity or evidence consistency**?

Sub-questions: scenario diversity, linguistic variation, negotiation realism, difficult edge-case representation, ambiguity, contradictory evidence, evidence consistency, structured-output training suitability.

## 2. Non-negotiable protections

| Asset | Protection |
|---|---|
| Original dev corpus | Never modified; enhancement writes a separate dataset and separate download directory |
| Scenario identity | `scenario_id` is carried in a dedicated column and re-joined after every step |
| Correct labels | Adaptation touches only the prompt-side thread text; completions are copied verbatim from the original spec |
| Evidence integrity | After enhancement, every evidence quote from the original completion must still occur verbatim in the enhanced thread, or the row is rejected |
| W4 held-out corpus | Never uploaded, never read by W7; only dev-split files are used |
| Fictionalization / privacy | Synthetic parties only (`.example` domains); a pre-upload scan for real names, emails, phones |
| Reproducibility | Seed, corpus hash, request config, dataset ID and manifest recorded in `data/adaption/manifests/` |
| Split hygiene | Enhanced rows inherit the source split; no template family crosses splits |

## 3. Pilot dataset

- Source: 20 dev scenarios, stratified across template families and difficulty (no held-out scenarios).
- Format: JSONL, one row per scenario.
  - `prompt`: the rendered thread (event lines).
  - `completion`: the expected structured diagnosis/action JSON.
  - `context`: `scenario_id`, `split`, `template_family`, `expected_status`, `hidden_blockers`.
- Storage: `data/adaption/e2/pilot_input.jsonl` (committed as a hash only if it contains no real data; W3 corpus is synthetic so it may be committed, but keep it out of W4 paths).

## 4. Configuration (proposed)

```
datasets.create(source=pilot_input.jsonl)
datasets.adapt(
  column_mapping={"prompt": "prompt", "completion": "completion", "context": ["context"]},
  recipe_specification={"recipes": {"prompt_rephrase": True}},
  expand={"similar_rows": 20},          # optional second arm
  job_specification={"max_rows": 20},
  brand_controls={"blueprint": "<deal-negotiation realism instructions; preserve all facts>"},
  estimate=True,                        # first, always
)
```

Do **not** enable `reasoning_traces` or `hallucination_mitigation` for E2 (the former changes the completion shape; the latter needs web grounding irrelevant to synthetic threads).

## 5. Verified cost input

Free invent estimate (no dataset created, no charge), 2026-12-18:

| Request | Estimated credits |
|---|---|
| Invent 40 rows of a comparable creator-brand dataset | **4** |
| Invent 200 rows | **20** |

=> ~**0.1 credit/row** for invention, linear. This is a calibration point only: `adapt` and `expand` are priced separately, and `expand` is documented at 1 credit/100 rows.

The adapt estimate for this pilot cannot be produced until the pilot dataset exists (upload is a job, out of scope this phase). The estimate request must therefore be the first step after authorization, with a hard cap.

## 6. Phased plan with gates

| Step | Action | Credits | Gate |
|---|---|---|---|
| 0 | Build pilot JSONL from dev scenarios; validate join and label integrity | 0 | 20 rows, all labels match source specs |
| 1 | Upload pilot dataset | import cost (estimate) | Upload succeeds |
| 2 | `adapt(..., estimate=True)` | 0 | Estimate <= cap (proposed **25 credits**) |
| 3 | Run adaptation (rephrase only, 20 rows) | estimate | Quality evaluation available |
| 4 | Evaluate (Adaption `get_evaluation` + our own checks) | included | Quality gates below |
| 5 | Optional arm: `expand.similar_rows=20` for diversity | +cost estimate | Arm 3 passed |
| 6 | Compare on held-out via W4 (no tuning against held-out) | inference only | W4 decides |

## 7. Quality gates (accept / reject)

Accept the enhanced corpus only if **all** hold:
1. 100% of `scenario_id` values preserved and re-joined; no duplicated or lost scenarios.
2. 100% label match to the original spec.
3. Every evidence quote in the original completion still occurs verbatim in the enhanced thread (allow zero paraphrase of quoted spans).
4. No new factual claims contradicted by the source spec (manual review of 20 rows, tracked in a review sheet).
5. Adaption quality score improves (`score_after >= score_before`) - a documented platform metric, not a competition score.
6. Party names, deal values and event order preserved.
7. Zero real personal data detected in the pre-upload scan.

## 8. Stop / decline conditions

Stop and decline the enhanced dataset if any of:
- Estimate exceeds the cap.
- Any label mismatch, lost scenario, or invalidated evidence quote (after one repair attempt).
- The adapt run changes parties, amounts, or the event chronology.
- Quality evaluation shows no improvement, or shows a regression.
- The job fails twice, or runs beyond its time box (2 hours for the pilot).
- The dataset can only be produced by exporting to a public destination (keep private).

## 9. Provenance record

`data/adaption/manifests/e2.json`: corpus sha256, pilot file sha256, dataset ID, request JSON (no key), estimate, actual credits, quality before/after, row counts, join/reject counts, timestamp, decision (accept/decline) with reason.

## 10. Decision

- If accepted: W3 may offer the enhanced corpus as an *optional* variant; the original stays the default. W4 evaluates both without tuning against held-out.
- If declined: record the negative result; W3's generator remains the only source.

## 11. Explicit non-goals

- Do not replace W3's ground truth by construction with model-generated labels.
- Do not generate new scenarios that pretend to be part of the frozen corpus.
- Do not touch W4's held-out data.
