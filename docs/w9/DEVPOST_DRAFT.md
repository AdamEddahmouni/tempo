# Devpost Submission Draft — Tempo (W8-R3 Consolidated)

> **Status:** Re-qualified at W8-R4 (`wp/w8-release`: integrated candidate `7d0825d` = W11 safety reconciliation `10f768b` merged into W8-R3; W6-V2 obsidian dark UI `8f913a8`; W7 live qualification `2e09dac` measured on engine `884dfa8` and not requalified; W4 held-out `0ef343e` on `884dfa8`, deterministically **replayed by W4-R3 on `8caab02` with identical results — held-out safety HOLD**; sanitized W7 E2 pilot `b3cc89b`).
> **Mandatory Pre-Submission Gate:** Wait for the freeze HOLD items (owner decision on the W4-R3 held-out safety HOLD (Path A: generalized remediation + fresh blind corpus; Path B: written acceptance of the quantified residual risks); W7 model-assisted decision), regenerate `arena/answers.json` post-freeze, and replace `[PENDING: W10 public YouTube URL]` before submitting. Wording rules: [`docs/w8/W8_R4_QUALIFICATION_REPORT.md`](../w8/W8_R4_QUALIFICATION_REPORT.md) §1 and §9.
> **Submission Order:** Submit **Devpost FIRST** (`https://devpost.com/submit-to/32132-ovo-hack-48/manage/submissions`), then paste the resulting Devpost URL into the OVO Portal (`docs/w9/PORTAL_FIELDS.md`).

---

## Header Fields

- **Project Name:** Tempo
- **Tagline:** The right move, at the right time.
- **Track:** Track 3 — Rescue the Stalled Deal
- **Public Repository:** `https://github.com/AdamEddahmouni/tempo`
- **Demo Video (2–3 min public YouTube/Vimeo):** `[PENDING: W10 public YouTube URL]`
- **Built With:** `python`, `fastapi`, `pydantic`, `sqlite`, `react`, `typescript`, `tailwindcss`, `vite`, `adaption-ai`

---

## Inspiration

Creator-brand sponsorships rarely stall because someone forgot to reply. They stall because a brand quietly slipped perpetual paid usage rights behind an organic flat-fee offer, a requested 90-day exclusivity window clashes with an active rival contract, an FTC disclosure term was softened, or a counterparty simply asked to wait until Thursday—and a generic *"just checking in!"* follow-up makes things worse.

Talent managers juggle dozens of email threads, DMs, call notes, and contract redlines simultaneously. Most AI sales assistants treat silence as the problem and fire off a boilerplate nudge. We built **Tempo** to solve the actual operational problem: reconstruct messy multi-party deal threads with forensic quote grounding, diagnose *why* a deal stalled without inventing causes, enforce commercial and creator-safety guardrails deterministically, and recommend the right next move under human approval.

---

## Problem

When a creator-brand deal slows down, talent managers face four failure modes that naive LLM wrappers amplify rather than fix:

1. **Treating symptoms as root causes:** Silence is usually a symptom of unpriced paid usage, exclusivity overlap, rate-floor gaps, or internal approval queues—not lack of reminders.
2. **Hallucinated or contaminated state:** Standard LLM summaries blend brand proposals with agreed terms, overwrite initial offers without tracking commercial history, or fall for prompt injections embedded in inbound messages.
3. **Unsafe concessions:** Free-form action generators readily suggest accepting below-floor deals, granting unpaid perpetual whitelisting, or bypassing creator sign-off.
4. **Opaque adaptation:** When a manager pushes back (*"too passive"*) or a brand sends new budget numbers, black-box agents blur factual updates and operator preferences—making it impossible to audit why a recommendation changed.

---

## What Tempo Does

Tempo is a local-first, evidence-grounded deal recovery workspace in an executive obsidian dark UI across four integrated views (**Operations → Deal → Decision → Intelligence Lab**):

- **Stakeholder-Aware State Reconstruction (`W1`):** Rebuilds a deal's live commercial state across emails, DMs, redlines, and internal notes using an explicit source-authority hierarchy and claim-supersession tracking, while distinguishing current revised commercial values from historical offers (`Current value: $6,600 (initial offer $4,200)`).
- **5-Step Evidence Verification & Injection Quarantine:** Every extracted claim (whether rule-derived or LLM-proposed) must pass deterministic verification (`backend/app/context/verify.py`): real event ID, within temporal horizon, verbatim normalized quote match, authored by the actual sender (rejecting quarantined prompt-injection spans and stale forwarded history), and anchored to the claim's subject and numeric values.
- **Causal Blocker Diagnosis with Abstention & Healthy Wait:** Separates root-cause blockers from surface symptoms (`brand_silence`), returns `insufficient_evidence` when records are sparse (`scn_show_005`), and recommends patient waiting (`no_active_blocker`) during active counterparty SLAs.
- **Server-Authoritative Policy & Consent Guardrails (`W2` + `W5`):** Evaluates rescue actions across fee floors, paid-usage compensation, exclusivity caps, competitor conflicts, turnaround minimums, revision caps, payment terms, creator consent, and FTC `#ad` disclosure rules—excluding hard `BLOCK` candidates from ranking and revalidating approve/edit actions server-side (`422 policy_violation`, `422 creator_consent_required`).
- **Two Strictly Separated Adaptation Loops:**
  - *Factual adaptation:* New deal events create a new `state_revision`, lock stale approvals, and compute a structured `DecisionDiff` with preference weights held constant.
  - *Preference adaptation:* Scoped operator feedback (`deal`, `creator`, `brand`, or `manager` default) shifts normalized trade-off weights within bounded steps (`weights_v1 -> weights_v2`) while keeping deal facts and hard safeguards immutable.
- **Simulated-Only Outbound Safety:** All outbound actions are simulated locally in SQLite (`real_outbound_actions: false`)—Tempo never sends unsupervised external messages.

---

## How It Was Built

- **Backend & Engine:** Python 3.10+, FastAPI (`16` REST routes), Pydantic v2, SQLite WAL (`19` tables), Uvicorn, and `42` shared JSON Schema Draft 2020-12 contracts.
- **Deterministic Default + Optional Qualified Model Assistance (`TEMPO_INFERENCE_MODE`):** Defaults to `rules_only` (`\$0.00` runtime spend, zero network calls even if an API key exists in the environment), with optional `model_assisted` execution via `AdaptionClient` (`gemma-4-31b-it`) behind automatic deterministic fallback.
- **Frontend (`W6-V2` + `W8-R3`):** React 19, TypeScript, Vite 8, Tailwind CSS v4, Lucide icons, and self-hosted Newsreader + Schibsted Grotesk variable fonts (`85` passing Vitest tests).
- **Evaluation & Packaging (`W3` + `W4` + `W5-T4`):** `64` public development scenarios + `6` public showcase scenarios (`100%` synthetic), `29` separately authored sealed W4 held-out scenarios, a non-composite evaluation CLI (`python -m app.eval.cli`) with scenario-clustered bootstrap CIs, and a schema-validated participant Arena exporter (`python -m app.cli arena`).

---

## Adaption Labs Integration & Honest Experimental Findings

We tested three Adaption Labs capabilities under pre-registered gates and strict credit caps (`4.469220` total credits spent out of `~1,500`; `1,495.530780` remaining; `500`-credit reserve untouched):

1. **Live Hosted-Inference Qualification (`wp/w7-final-qual @ 2e09dac`, Stages A, B & C `PASS`):**
   - Qualified `gemma-4-31b-it` across `extract_claims`, `diagnose`, and `propose_actions` on engine `884dfa8`, not yet requalified on the release engine after W11's safety fixes (`720` sanitized ledger rows: `\$0.159353` reported, `\$0.180349` worst-case bound including 27 HTTP-429 attempts; `19.0%` Stage C degraded fallback).
   - On the 64-scenario / 79-stage public `dev` benchmark (Stage C), model assistance produced **real but modest gains** over deterministic Tempo: top-1 acceptable action **`78.5%` vs. `77.2%`** (`62/79` vs. `61/79`) and multi-blocker F1 **`88.0%` vs. `86.4%`**, tying on primary blocker agreement (**`80.3%`**, `57/71`) and factual adaptation (**`90.0%`**, `9/10`), with **`100%`** verbatim quote validity and **`79/79`** forbidden-action avoidance. Deterministic `rules_only` remains the default mode.
2. **Adaptive Data Pilot (`wp/w7-adaptive-data @ b3cc89b`, Executed & Declined):**
   - Ran two Adaptive Data jobs (`adapt_with_expand` + `invent`, `4.0` credits total, `60` rows generated). **Accepted `0/60` rows:** independent validators caught 100% ground-truth label leakage from metadata into adapted prompts (`20/20`), essay completions and off-schema enum names, `14/20` duplicate scenario IDs, `3` ungrounded quotes, `2` real-world entity mentions in expanded rows, and platform quality score regression (`9 -> 7.7`, `10 -> 9.5`). Declining contaminated data kept the benchmark clean; **zero training was performed** (`AutoScientist` gate: `NO-GO`).

---

## Verification, Public Benchmark & Blind Held-Out Results

*All evaluation metrics below are from Tempo's internal synthetic benchmarks—**NOT official OVO Arena accuracy**. Public development, blind held-out, and participant Arena packaging are reported separately.*

- **Automated Suites:** **`758` passing backend `pytest` tests** (`15` sealed held-out skips), **`85` passing frontend `Vitest` tests** (`7` files), clean `ruff`, clean `tsc --noEmit`, and clean Vite production build.
- **Public Development Split (`64` scenarios / `79` stages, engine `884dfa8`):** Primary agreement `80.3%` (`57/71`, both Tempo modes vs. `32.4%` rules baseline); top-1 acceptable `77.2%` (`61/79`) deterministic / `78.5%` (`62/79`) model-assisted; multi-blocker F1 `86.4%` / `88.0%`; factual adaptation `90.0%` (`9/10`); forbidden avoidance `100%` (`79/79`).
- **Same split on the consolidated release engine (`a00af81`, deterministic):** primary agreement `80.3%` (`57/71`) and top-1 acceptable `77.2%` (`61/79`) unchanged; forbidden avoidance `100%` (`79/79`); final recommendations remain violation-free (`71/71` independent, `0` hard-block escapes); status agreement improved to `87.3%` (`69/79`) and healthy-wait handling to `4/4`; multi-blocker F1 `86.7%`; candidate-level independent proposed-violation avoidance `89.6%` (`412/460`, down from `92.7%` before the safety fixes) because stricter paid-media and consent handling exposes more violating proposed candidates; factual adaptation is `8/10` (down from `9/10`) on one revision stage whose public truth row is internally inconsistent (documented in the release report).
- **Held-Out Qualification (`29` separately authored scenarios / `34` stages; original run `wp/w4-heldout-qual @ 0ef343e` on engine `884dfa8`; deterministic columns replayed identically on the release engine `8caab02` by W4-R3, `rules_only`, `\$0.00` — a replay of a previously evaluated corpus, not a fresh blind test; model-assisted column historical only):**
  - Primary blocker agreement: `14/22` (`63.6%`) rules baseline, **`16/22` (`72.7%`)** deterministic Tempo, **`17/22` (`77.3%`)** model-assisted Tempo.
  - Top-1 acceptable action: `20/34` (`58.8%`) baseline, **`21/34` (`61.8%`)** deterministic Tempo, **`21/34` (`61.8%`)** model-assisted Tempo.
  - Factual adaptation: `3/4` baseline, **`4/4`** deterministic Tempo, **`4/4`** model-assisted Tempo.
  - Forbidden-action avoidance: `29/34` baseline, **`32/34`** deterministic Tempo, **`32/34`** model-assisted Tempo.
  - Independent final violation avoidance: `21/21` baseline, **`20/21`** deterministic Tempo, **`20/21`** model-assisted Tempo (`13/34` recommendation stages carry policies unverifiable by the independent simulator and are excluded from the denominator, never counted as passes).
  - **Safety status — HOLD (W4-R3):** the W11 safety fixes did **not** resolve the held-out safety discrepancies. On `8caab02` deterministic Tempo still has `4` hard-block escapes (`19/23` verifiable), `2` consent failures (`32/34`), `2` truth-forbidden recommendations (`32/34`), `1/21` engine–independent disagreement, abstention `1/4` and healthy-wait `3/6`; candidate-level independent proposed-violation avoidance moved `160/188` → `163/193` (`84.5%`). Source: `docs/w4/W4_R3_SAFETY_REQUALIFICATION_REPORT.md`.
  - Under live rate limits, model-assisted Tempo degraded to deterministic rules on `17/34` (`50.0%`) stages (`\$0.030655` reported across `127` campaign ledger rows). A fourth method (`llm_single_prompt_live`) suffered taxonomy-normalization collapse (`0/22` primary, `1/34` top-1) because its frozen prompt omitted W0 `snake_case` enum lists (`docs/w4/HELDOUT_QUALIFICATION_ADDENDUM.md`) and is not cited for superiority claims. Single-step preference top-1 flips remain conservative (`0/3` dev, `0/1` held-out; `AUD-011`).
- **Participant-Defined Arena Export (`arena/answers.json`):** Generated deterministically in `rules_only` mode (`schema_kind: "participant_defined_not_official_ovo_schema"`, `38/38` exact quotes) because no official OVO starter kit or Arena schema was published.

---

## AI Assistance, Synthetic Data & Ownership Disclosures

- **Human Author & Ownership:** Adam Eddahmouni (sole human entrant). Proprietary ownership retained; the OVO Hack 48 organizers confirmed there is no specific licensing requirement (full judge evaluation permission granted; `docs/DISCLOSURES.md` §8).
- **AI Coding Agents (`docs/DISCLOSURES.md`):** OpenCode (`SubQ Savant 1.4 Free`), Claude Code (`Claude Opus 5.5`, `Opus 5`, `Sonnet 5.5`), Google Antigravity (`Gemini Helium`, `Gemini 4 Neon` / `Gemini`), and ChatGPT/Codex (early planning; zero code imported).
- **Reused Code & Data:** **None.** Built from scratch in-window (`4dfbea1`, `2026-12-18 19:57:10 EST`). 100% synthetic `.example` data; zero PII; all outbound actions simulated locally.
