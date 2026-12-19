# W3 Synthetic Data Generation Plan, Quality Controls & Leakage Prevention

**Workstream:** W3 | **Track:** 3 — Rescue the stalled deal | **Date:** 2026-12-18
**Contract cross-reference:** W0 `backend/app/domain/eval.py` (`ScenarioSpec`, `DatasetManifest`, `Split`, `Difficulty`)
**Methodological basis:** Contamination & template-leakage literature (`S54`, `S55`), Selective Risk-Coverage (`S49`, `S50`)
**Status:** Methodology & plan **only** — do **not** generate final schema-locked datasets until W0 confirms v1/v2 contract tweaks and W4 confirms split ownership!

---

## 1. Core Principle: Ground Truth by Construction + Independent Firewall

Hand-labeling noisy emails produces ambiguous labels and wastes hackathon hours. Instead, generate every synthetic scenario **forward from a hidden structured world specification**:

```text
Hidden World Spec  --->  Event Timeline Generator  --->  Surface Text Renderer (emails/notes/PDF snippets)
  (parties, terms,         (chronological, realistic       (varied voice, typos, quoted replies,
   root blockers,           timestamps, watchdogs,          noise, distractors, multiple actors)
   constraints,             revision & feedback events)
   red herrings,
   ground-truth actions)
```

Because labels (`hidden_blockers`, `facts`, `acceptable_actions`, `forbidden_actions`, `revision_event_index`, `causal_role`, `expected_abstain`) come **directly from the hidden spec**, ground truth is exact and auditable — while the **evaluated system sees only the rendered `DealBundle` (parties + raw event texts + policies)**, never the hidden spec!

---

## 2. Hard Independence Firewall Between W3 and W4

> **W0 `workstreams.json` reconciliation note:** `docs/workstreams.json` assigns W3 to `backend/app/eval/generate.py`, `backend/app/eval/scenarios/**`, and `data/eval/seeds/**`, with `W3-T3` mentioning `"Frozen dev/test dataset"` depending on `W4-T1` (`"Split custody, leakage policy and frozen held-out set"`). To satisfy **both** `workstreams.json` and strict evaluation independence, apply the custody split below: **W3 ships the reusable generator engine + `seed` + `dev` scenarios; W4 holds exclusive custody of final held-out `test` template families, split seeds, and freezing!**

| Artifact | Owner | Access Rules |
|---|---|---|
| **Generator engine & seed blueprints** (`backend/app/eval/generate.py`, `backend/app/eval/scenarios/**`) | W3 | Shared infrastructure; accepts disjoint `template_family` specs and seed ranges |
| **Demo seed scenarios** (5–6 rich stories in `data/eval/seeds/` / `data/seed/`) | W3 (reviewed by W0/W6/W10) | Committed; visible to all agents; used for UI, smoke tests, and demo video |
| **Development synthetic corpus** (~40 scenarios, `split="dev"`) | W3 (consumed by W1/W2/W4) | Used for prompt tuning, rule debugging, threshold selection (e.g., abstention cutoff), and regression testing |
| **Held-out evaluation corpus** (~20–30 scenarios, `split="test"`) | **W4 ONLY** | **W3 MUST NOT generate, edit, inspect answers of, or optimize against the final held-out set.** W3 supplies the *archetype taxonomy, diversity rules, and edge-case checklist* — W4 writes independent `template_family` specs/seeds and freezes `DatasetManifest(frozen=true, sha256=...)`. |
| **OVO Arena inputs** (if released, `U1`/`U2`) | Organizer / W5 Adapter / W9 Packaging | Never reverse-engineered or blended with internal metrics; reported strictly separately |

> **Why this firewall matters (`[VERIFIED]` `S54`, `S55`):** Even well-intentioned agents leak lexical habits, phrasing patterns, and edge-case shortcuts when the same author designs both tuning rules and test cases. A W4-authored held-out set using **disjoint `template_family` IDs** guarantees honest evaluation.

---

## 3. Recommended Corpus Sizing & Stratification (36-Hour Realistic)

Aligning with W0 `PROPOSAL.md` §8.1 (60 total: 40 dev / 20 test) while fixing blind spots W3 discovered:

| Split | Target Count | Composition | Priority |
|---|---|---|---|
| **Seed / Demo (`data/seed/`)** | 5–6 deals | Showcase: A02 (Solara *fictionalized*), A03 (healthy/internal approval), A10 (abstention), A13 (budget-bump re-eval diff), A16 (W-9/PO/COI procurement), A19 (AI-likeness redline) | **P0** |
| **Dev Corpus (`split="dev"`)** | 40 scenarios | ≥2–3 scenarios across all 10 W0 `BlockerCode`s + explicit coverage of `healthy_wait`, `explicit_rejection`, `insufficient_evidence`, `procurement`, `conflict_email_vs_pdf`, `prompt_injection`, `adapt_fact`, `adapt_pref`, `adapt_noop` | **P0/P1** |
| **Held-Out Test (`split="test"`, W4-owned)** | 20–30 scenarios | Stratified: Easy (25%), Medium (40%), Hard (35%); **100% disjoint `template_family` IDs**; include ≥2 abstention, ≥2 healthy-wait negative controls, ≥2 `explicit_rejection`, ≥3 multi-blocker, ≥3 revision-adaptation (≥1 no-op control!), ≥1 adversarial injection | **P0 (W4)** |

*(Optional P2 expansion if time permits after M4: scale dev to 80–120 for error analysis or Adaption AutoScientist fine-tuning, **only** after estimating Adaption credit cost and proving baseline failure modes!)*

---

## 4. Leakage Prevention & Anti-Template-Overfitting Controls

Drawing on Sainz et al. (2023/2024) and Golchin & Surdeanu (2023/2024) (`S54`, `S55`):

1. **Strict split by `template_family` (verified automatically):**
   - Zero overlap between `dev.template_families` and `test.template_families`.
   - Enforce with a CI/pytest check loading `DatasetManifest`: fail loudly if any family appears in both splits or if `sha256` drifts after `frozen=true`.
2. **No superficial paraphrase leakage:**
   - A held-out scenario may **not** be generated by swapping creator name / brand name / dollar amount on a dev scenario! Held-out scenarios must vary **causal structure, stakeholder roles, industry vertical, channel style, event ordering, and phrasing template**.
3. **Zero keyword giveaways (anti-shortcut hygiene):**
   - Avoid writing `"perpetual"` in *every* `terms_usage_rights` case or `"W-9"` as the *only* cue for procurement — include naturalistic paraphrases (*"forever rights"*, *"evergreen license in perpetuity"*, *"no expiration date on paid social"*, *"tax paperwork mismatch with your LLC"*, *"accounts payable won't cut the check until vendor profile clears"*).
   - **Include distractor keywords!** Put `"no reply for 3 days"` in *internal-approval* and *healthy-wait* cases; put `"budget"` in *rights-unbundling* cases; put `"legal"` in *non-legal* cases! This defeats keyword-matching baselines honestly.
4. **Persona & entity randomization (100% fictional):**
   - Disjoint fictional pools for creator names, handles, brand names, domains (`*.example` only — RFC 2606!), niches (fitness, beauty, cooking, tech, parenting, finance-edu, travel, gaming, home, fashion).
   - **Automated denylist check:** Reject any real-world trademarked brand name (e.g., Nike, Gymshark, Celsius, SKIMS, GNC, Cal AI) or real email domain (`gmail.com` etc. — strictly `.example`!).
5. **Channel & formatting diversity:**
   - Mix crisp executive emails, casual creator voice-note transcripts (`call_note`), formal redline excerpts (`contract_update`), terse Slack/internal notes (`internal_note`), noisy auto-replies/OOO bounces, forwarded email chains with quoted history, typos, timezone offsets, and out-of-order timestamps.
6. **Hard negative & invariance checks:**
   - Pair scenarios sharing surface text patterns with *opposite* ground-truth decisions (e.g., same `"3 days silence"` text: one is `healthy_wait`, one is `terms_usage_rights`, one is `brand_internal_approval`, one is `explicit_rejection`).
   - Pair `adapt_fact` scenarios with `adapt_noop` controls (friendly noise event arrives → top recommendation MUST stay identical!).

---

## 5. Generation Pipeline & Optional Adaption AI Gate

### Deterministic-first generation (zero API cost baseline!)
1. **Seeded Python scenario builder** (`seed_start..seed_end`): builds hidden spec dicts deterministically from parameterized templates + distractor injectors + constraint/conflict checkers.
2. **Optional natural-text surface polisher (LLM / Adaption AI):**
   - **Gate before running (`docs/PROJECT_STATE.md` §6):**
     - Do **not** call Adaption API or spend credits without founder authorization + upfront token/cost estimate!
     - Log model name, prompt version, and cost for every generated scenario.
     - **Post-render factual audit:** After any LLM rewrites email prose, run an automated verifier confirming that **every** numeric amount, duration, entity name, date, disclosure demand, and conflict trigger from the hidden spec **survived verbatim without distortion** (and no accidental new conflicting numbers were invented!).
     - Fallback: deterministic multi-template Python text renderer produces 100% reproducible offline datasets at \$0 cost.

---

## 6. Automated & Human Quality-Control Checklist

Every generated scenario (dev or W4 test) must pass **all 8 checks** before freezing:

| # | Check | Verification Method |
|---|---|---|
| 1 | Schema validity | Validates against W0 Pydantic `ScenarioSpec` / `DealBundle` (strict `extra="forbid"`) |
| 2 | Evidence traceability | Every `ScenarioFact.source_event_indexes` points to an event actually containing the asserted value/meaning |
| 3 | No real brands / PII | Automated denylist + enforce `*.example` email domains |
| 4 | Temporal coherence | Contiguous event indexes, timezone-aware ISO timestamps, logical ordering (explicitly tag intentional out-of-order edge cases!) |
| 5 | Action-set soundness | `acceptable_actions ∩ forbidden_actions == ∅`; at least one `acceptable_action` passes **all** hard policies! *(Exception: intentional dead-end scenarios must include `decline_politely` or `abstain` as acceptable!)* |
| 6 | Anti-shortcut diversity | Check that naive rules-only / keyword baseline cannot exceed trivial accuracy due to single-token giveaways |
| 7 | Split isolation | Assert `set(dev.template_families) & set(test.template_families) == set()` + immutable `sha256` in `DatasetManifest` |
| 8 | Human spot-check | Founder/manager-lens review of ≥10% stratified sample (does this read like a real email a talent manager would receive tomorrow?) |

---

## 7. Honest Reporting Contract (Internal Synthetic vs. OVO Arena)

Every benchmark output using synthetic data **must** carry:
- `is_internal: true` (already enforced by W0 `EvalReport` validator!).
- Explicit banner: *"Internal synthetic benchmark — NOT official OVO Arena accuracy."*
- Explicit limitations list: synthetic templates, sample size, heuristic/set-membership action grading, single-model/single-machine variance, potential distribution shift vs. real talent-manager inboxes (WhatsApp/DM shorthand, PDF formatting, cultural nuance).
- **Zero cherry-picking:** Save raw `PredictionRecord` outputs and failure traces (especially false diagnoses, missed hard blocks, over-abstentions, and failed `adapt_noop` controls).

---

## 8. Readiness Gate (What W3 Waits On Before Generating)

Do **not** write `data/dev/*.json` until:
1. W0 confirms whether v1 `ScenarioSpec` is frozen as-is or adds the minimal optional fields proposed in [ENGINEERING_HANDOFF.md](ENGINEERING_HANDOFF.md) (`hidden_blockers` min_length=0, `expected_abstain`, `acceptable_actions_after_revision`, `expected_causal_roles`).
2. W4 confirms the exact split handoff boundary (W3 = `data/seed/` + `data/dev/`, W4 = independent `data/test/`).
3. Founder confirms whether to stay \$0 offline template-rendered or authorize a small budgeted Adaption phrasing pass.
