# Tempo Product Language Guide

This guide sets how Tempo talks to people: in the app, in the README, in the Devpost entry and in the demo narration. Engineering records under `docs/w*/` keep their own vocabulary and do not need to follow it.

## 1. Name and tagline

| Item | Use | Avoid |
|---|---|---|
| Product name | **Tempo** | TEMPO, tempo, Tempo AI, Tempo Engine, Adaptive Deal Intelligence (that is the old repository and package name) |
| Tagline | *The right move, at the right time.* | Changing the punctuation, or putting it in a heading |
| Category | adaptive deal intelligence for creator–brand partnerships | AI copilot, AI agent, autonomous negotiator |
| One-line pitch | Tempo works out why a creator–brand deal has stalled and recommends the next move, inside the rules the agency has set. | Superlatives such as "revolutionary" or "best-in-class" |

`brand.ts` in the frontend is the single source for the name and tagline. The page title follows the pattern `<Workspace> - Tempo`.

## 2. Voice

Tempo talks like an experienced talent manager briefing a colleague.

- **Concise.** Lead with the point. One idea per sentence.
- **Concrete.** Name the term, the amount, the party. "Exclusivity is blocking this deal", not "A contractual impediment was detected".
- **Confident, never inflated.** State what Tempo did and how sure it is. Do not claim results the evaluation does not support.
- **Human-centred.** Address the manager as *you*. The creator and the brand are named people or companies, not "entities".
- **Honest about limits.** Say plainly when something is simulated, synthetic, uncertain or unavailable. A polished tone is never a reason to hide a limitation.

## 3. Core vocabulary

| Concept | Product term | Notes |
|---|---|---|
| What Tempo produces for a deal | **recommendation** | The API object is `Decision`. In copy, Tempo *recommends* and the manager *decides*. |
| The manager's response | **decision**: approve, edit or reject | Always lower case in running text. |
| The four screens | **Operations**, **Deal**, **Decision**, **Intelligence Lab** | Workspace names are proper nouns in title case. |
| A reason a deal is stuck | **blocker** | The main one is the **primary blocker**. Do not call silence a blocker when it is a symptom. |
| The causal analysis | **diagnosis** | "Diagnosis out of date" is fine. |
| A candidate next step | **option** or **action** | The top one is the **recommended action**. |
| A guardrail the agency sets | **policy** | Two kinds: **hard policies** block an option; **preferences** shape the ranking. |
| A guardrail no one can switch off | **hard safeguard** | For example: no message is sent without human approval. |
| Ranking priorities | **priorities** in prose, **weights** in tables | The six objectives are listed in `frontend/src/lib/labels.ts`. |
| A quote that supports a claim | **evidence**, **source quote** | Quotes are word for word. Say so. |
| New facts change the recommendation | **Updated based on new information** | Engineering term: *factual adaptation* or *Loop A*. |
| Feedback shifts the ranking | **Adjusted to your preferences** | Engineering term: *preference adaptation* or *Loop B*. |
| Old recommendation after new facts | **out of date** | Avoid "stale" in user-facing copy. "Stale" is fine in code and API errors. |
| Deterministic engine path | **rules-based analysis** | Engineering term: `rules_only`. |
| Model-assisted engine path | **model-assisted analysis** | Engineering term: `model_assisted`. |
| Model assistance failed and Tempo fell back | "Model assistance was unavailable, so Tempo's rules produced this recommendation." | Never "degraded mode" in the UI. |
| Nothing leaves the machine | **simulated** | Use it on every approve, edit and reject surface. |

## 4. Words to translate before they reach a user

| Internal | Say instead |
|---|---|
| degraded, degraded mode | model assistance was unavailable |
| disposition, finalized disposition | decision; recorded decision |
| server-side validation | Tempo checks it against every hard policy |
| factual diff, `DecisionDiff` | what changed |
| state revision, reconstructed state | deal facts; what Tempo knows |
| invariant | always enforced |
| Pareto-efficient | no other option is better on every priority. "Pareto" stays as a filter label, with this explanation in the tooltip |
| raw enum values (`terms_exclusivity`) | readable labels (Exclusivity) via `lib/labels.ts` |
| W1, W2, W8 engine | Tempo, or "the analysis" |
| AUD-0xx, D01, W8-R3 | omit from product copy; link to engineering records when traceability matters |

## 5. Capitalisation and punctuation

- **Sentence case** for headings, buttons, labels and tags: "Review the decision", "Blocked by policy".
- **Title case** only for the product name and the four workspace names.
- Hyphenate *trade-off*, *follow-up* (noun), *rules-based*, *model-assisted*, *creator–brand* (en dash).
- Use the curly apostrophe (’) in UI strings, which the codebase already does.
- Money is shown as `$6,600`. Durations as `30 days`.
- Buttons start with a verb: *Approve*, *Record message*, *Run the recommendation again*.

## 6. Required disclosures

These are part of the product, not boilerplate. Keep them wherever the action happens.

| Disclosure | Where it must appear |
|---|---|
| Nothing is sent; approvals are simulated | Approve, edit and reject dialogs, terminal states, Record message |
| Data is synthetic | Demo data notes, README, Devpost |
| Confidence and urgency scores are heuristics, not probabilities | Operations queue, decision detail |
| Creator consent is required for some options | Option detail, approval dialog |
| Internal evaluation is not an official Arena score | Intelligence Lab, README, Devpost |
| Which analysis produced a recommendation (rules-based, model-assisted, partial) | Decision header notice |

Say each disclosure once per surface, in one sentence, next to the action it qualifies.

## 7. Examples

| Before | After |
|---|---|
| Pillar 1 · Factual adaptation | Updated based on new information |
| Factual diff recorded / Weights constant | Change recorded / Preferences unchanged |
| Deterministic rules-only evaluation — external model assistance is turned off for this run. | Produced by Tempo’s rules-based analysis. Model assistance is off for this run. |
| Rejected by server-side hard policy validation | Blocked by a hard policy |
| Decision is stale and cannot be approved or edited | This recommendation is out of date |
| Could not reach the backend API | Could not reach the Tempo server |
| Fixed invariants (always enforced) | Always enforced |
