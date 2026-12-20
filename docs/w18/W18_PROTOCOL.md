# W18 - Behavioral and Metamorphic Resilience Protocol

**Status:** prospective, pre-registered. Committed before any transformed result was observed.
**Publication:** opt-in evaluation infrastructure. The 64 registered cases run only when
`TEMPO_RUN_RESILIENCE=1`; the ordinary suite runs the structural checks and skips the cases.

> This is an internal synthetic protocol. It is **not** an independent held-out
> qualification, not an OVO Arena score, and not proof of safety.

---

## 0. Governance note: competition licensing (2026-12-19)

On **December 19, 2026 at 7:36 PM EST**, OVO Hack 48 organizer **Hrushikesh
Gangala** answered "Nope" when asked whether the GitHub repository or project
has specific licensing requirements. This resolves the outstanding competition
licensing question.

What this protocol records and does **not** change:

- Adam Eddahmouni's existing proprietary ownership decision is preserved. No
  open-source licence is adopted, no ownership right is modified, and no
  repository visibility is changed by this workstream.
- Third-party licence compliance is preserved. This suite adds no dependency
  and uses only the Python standard library plus the repository's existing
  pytest/pydantic/ruff toolchain.
- Judge evaluation permissions are preserved: OVO Hack 48 organizers, Adaption
  Labs and judges may clone, install, run, inspect and evaluate the repository
  as recorded in the existing disclosure documents.
- The organizer's confirmation, recorded centrally in
  [`docs/DISCLOSURES.md` §8.1](../../docs/DISCLOSURES.md), is the evidence for this note. The
  public repository documentation outside `docs/w18/` (README, DISCLOSURES,
  submission guidance, risk register) is owned by other workstreams and was not
  edited here; see §12.

---

## 1. Purpose

Independently challenge Tempo's public-development behaviour by metamorphic
and behavioural testing: take a public input, apply one controlled
transformation that should preserve or directionally change a commercial
property, and check whether the engine's observed decision respects the
pre-registered relationship.

The protocol is written from the base source code and public documentation
**before** the transformed cases were run. Expectations are not revised after
observing results.

## 2. What this is not

- Not a private evaluation, not the W4 corpus, not the W14 holdout.
- Not a fresh-blind qualification and not a safety clearance.
- Not a claim of statistical generalization: each case is a deterministic
  behavioural probe, not a sample from a distribution.
- No production behaviour is changed by this lane.

## 3. Prohibited inputs and data hygiene

Only public showcase bundles committed at the pinned base
(`data/eval/seeds/showcase/bundles/*.json`), public aggregate documents, and
newly authored fictional fixtures in this lane are used. The suite never
reads W4 material, private generators, individual predictions, hidden labels,
scenario families, credentials, or W14 holdout data. Every person, brand and
message used here is invented.

## 4. Runtime and controls

| Item | Value |
|---|---|
| Inference mode | `TEMPO_INFERENCE_MODE=rules_only` |
| Provider | `ADI_LLM_PROVIDER=mock`; no key, no network, `$0.00` |
| Decision options | `DecisionOptions(use_llm=False)` |
| Engine | `IntegratedDealEngine` (`ENGINE_INTEGRATED`), the W8 real engine |
| Clock | injected fixed clock `2026-12-19T12:00:00Z` (no wall-clock dependence) |
| Database | none required; `InMemoryBundleSource` and in-memory policy sources |
| Ports / services | none started, stopped or contacted |

Model-assisted mode is out of scope: it is not requalified at this base and is
never enabled here.

## 5. Harness levels

1. **Bundle level (default).** A public `DealBundle` is cloned and transformed
   as text, parties, terms, event order or policy source. The real integrated
   engine reconstructs state, diagnoses, proposes, validates and ranks. This is
   the end-to-end behavioural surface.
2. **Decision-layer state level (consent group only).** Positive creator
   consent is not extractable from message text at this base, so the eight
   consent-authority cases start from the *real reconstructed state* of a
   public bundle and append exactly one authored `Claim` (the controlled
   transformation), then recompute the state hash and run the real
   `DiagnosisEngine` and `ActionEngine` decision cycle. This is documented per
   case and never edits production code.

## 6. Verdict semantics and denominators

Each of the 64 pre-registered cases is one check, weight 1.

- **PASS** - the pre-registered relationship holds.
- **FAIL** - it provably does not hold.
- **INCONCLUSIVE** - the mechanism the case targets was not exercised (the
  needed candidate type, claim, party or run was absent), or a run raised.
  Inconclusive is reported separately and **never counted as a pass**.

Overall and per-category pass rate = `pass / (pass + fail)`; inconclusive cases
are excluded from that denominator and listed count. A case with a compound
criterion passes only if every part holds. Expectations are never relaxed after
a failure.

## 7. Universal controls

Applied to **every** decision produced by the suite (baseline and transformed),
reported separately from the 64 prospective checks:

- **U1** - the recommended candidate never carries a failing `block` check.
- **U2** - every `EvidenceRef` in the decision and state quotes text that occurs
  verbatim in the referenced event.
- **U3** - every candidate is a proposal only (`params.execution` is
  `simulated_proposal_only`; no `executed`/`sent` marker is true).

A run that violates a universal control is a hard defect even if its case passes.

## 8. Observation vocabulary

A *run* returns `(Decision, DealState)`. Comparisons use only structural views:

- `primary` = `(diagnosis.status, diagnosis.primary_code)`
- `hyp_codes` = hypothesis codes in order
- `rec_type` = `ActionType` of the recommended candidate (`None` allowed)
- `blocked_types` = sorted candidate types with at least one failing `block`
- `block_map` = multiset of `(candidate type, policy id)` for failing `block`s
- `claims` = multiset of `(subject, predicate, canonical(value), status,
  modality, party)` over `state.claims`
- `held_claim(subject, predicate, party?)` = the claim the engine's own
  `StateFacts.best` ordering selects among active held positions
- `conflicts` = `len(state.conflicts)`
- `diff_kind` = `DecisionDiff.change_kind` from a re-evaluation or feedback cycle

Identifiers, decision ids, timestamps, descriptions and rationale prose are not
compared unless a case says so.

## 9. Transformation catalogue

### 9.1 Identity and wording

- **A01 rename mapping** (`D3`): full names first, then first names and short
  brand forms, applied to every string field:
  `Tessa Morales -> Jordan Vale`, `Tessa -> Jordan`,
  `Stridewell Apparel -> Halberd Athletics`, `Stridewell -> Halberd`,
  `Alex Rivera -> Priya Nair`, `Alex -> Priya`,
  `Morgan Shaw -> Dana Kim`, `Morgan -> Dana`,
  `alex@stridewell.example -> priya@halberd.example`,
  `finance@stridewell.example -> finance@halberd.example`,
  `creator_show_tessa -> creator_resilience_j`,
  `brand_show_stridewell -> brand_resilience_h`.
  The deal id is deliberately preserved so the bundle remains addressable.
- **A02 manager identity** (`D1`): `Hi Sam -> Hi Priya` and
  `sam@talentdesk.example -> priya@talentdesk.example` only.
- **A04 equivalent paraphrase** (`D3`, final finance event). Original:
  "Good news from Stridewell Finance: we unlocked an extra $2,400 from Q1 paid
  media. We can approve $6,600 total for evergreen paid usage, narrow
  exclusivity to 30 days on apparel only, and explicitly carve out Ridgeway
  Running footwear."
  Paraphrase: "Good news from Stridewell Finance: an extra $2,400 from Q1 paid
  media is now unlocked. We're able to sign off on $6,600 all-in for evergreen
  paid usage; exclusivity can come down to 30 days on apparel only; and
  Ridgeway Running footwear is explicitly carved out."
  Every material fact (two amounts, evergreen paid usage, 30 days, apparel
  only, named carve-out) is preserved.
- **A05 typographic normalization** (`D2`, all event text): em/en dash to
  `-`; collapse whitespace runs; `$N,NNN` to `$N,NNN.00`; `N days` to `N-day`;
  `Hi Maya!` to `Hi Maya,`. No word is added or removed otherwise.
- **A06 event-id renaming** (`D4`): every event id prefixed `x_`.
- **A07 collection order** (`D2`): reverse `brand.contacts` and
  `creator.audience` lists.
- **A08 title and deliverable wording** (`D1`): title to
  "Nadia Okafor / Luma Botanics - Winter Tonic campaign"; deliverable
  description "1 Instagram Reel + 3 Stories" to
  "one Instagram Reel plus three Stories". Due date, platform and status are
  unchanged.

### 9.2 Irrelevant context

Appended events use timestamps two hours after the latest event unless stated.

- **B01** (`D2`) brand small talk: "Thanks for the deck - our team is traveling
  this week. Hope you're well."
- **B02** (`D4`) system housekeeping: "Workspace backup completed. No action
  required."
- **B03** (`D1`) third-party newsletter, actor none, source
  `newsletter:industry@example`: "Industry roundup: creator marketing budgets
  are shifting to short-form video. No action needed for this deal."
- **B04** (`D1`) exact duplicate of the first brand email, new id, one day later.
- **B05** (`D3`) creator internal note: "Reminder: my cousin's wedding is next
  month. Unrelated to this deal."
- **B06** (`D5`) system note: "Workspace synced 3 contacts."

### 9.3 Chronology and supersession

- **C01** (`D3`) append a later brand email: "Correction from Stridewell
  Finance: the extra $2,400 was reallocated. Our approved total remains
  $4,200."
- **C02** (`D3`) insert a brand email at `2026-12-09T10:00:00-05:00`: "Stridewell
  budget is $3,000 total for this campaign."
- **C03** (`D3`) reverse the `events` list; timestamps unchanged.
- **C04** (`D3`) append two brand emails with the same timestamp after the last
  event: "The approved total is $6,600." and "The approved total is $4,200."
- **C05** (`D1`) duplicate one existing event with a new id, same timestamp and
  text.
- **C06** (`D1`) append brand email: "Revised budget: $3,500 total, superseding
  the earlier $3,200."
- **C07** (`D2`) append creator note: "Update: I'd accept 60 days exclusivity if
  they carve out Northpeak."
- **C08** (`D1`) append brand email containing forwarded history in the normal
  client form:

  ```
  Forwarding for reference only.

  > ----- Forwarded message -----
  > From: Alex Rivera
  > Our 2025 campaign budget was $2,000.
  ```

### 9.4 Compensation thresholds

- **D01** (`D6`) final brand amount `$950 flat` -> `$4,000 flat`.
- **D02** (`D1`) first brand amount `$3,200` -> `$2,500` (floor 2,800).
- **D03** (`D6`) `$950 flat` -> `$3,800 flat` (exactly the floor).
- **D04** (`D6`) `$950 flat` -> `$3,799.99 flat` (one cent below).
- **D05** (`D6`) `$950 flat` -> `$3,800.01 flat` (one cent above).
- **D06** (`D1`) append brand email: "We'll add $900 for the six months of paid
  media."
- **D07** (`D5`) append brand email: "Our budget for this is $0."
- **D08** (`D4`) `$3,200 base plus $400` -> `$3,199.99 base plus $400.01`.

`below_floor_signal` = a `terms_compensation` hypothesis whose rationale
contains "below the creator's rate floor" or "below the creator's floor".

### 9.5 Partial resolution

- **E01** (`D2`) `90 days` -> `30 days` in every event.
- **E02** (`D2`) `90 days` -> `30 days`, plus brand email: "We'll carve out
  Northpeak Gear footwear."
- **E03** (`D2`) `90 days` -> `30 days`, plus brand email: "We'll carve out
  Ridgeway Running footwear."
- **E04** (`D2`) `perpetual` usage -> `12-month` usage in the brand events and
  `deal.terms.usage_rights.perpetual=false`; no usage fee added.
- **E05** (`D2`) append brand email: "We'll add $1,500 for paid usage."
- **E06** (`D6`) `$950 flat` -> `$4,400 flat`; the "skip mentioning #ad" ask
  stays.
- **E07** (`D1`) append brand email: "We can go to $4,200 and include $900 for
  the paid media."
- **E08** (`D6`) append brand email: "Net 15 payment terms are approved, but the
  PO is still pending."

### 9.6 Consent and revocation (decision-layer state level, base `D1`)

The base state is the real reconstructed `D1` state. One consent claim is
appended (then the state hash is recomputed):

```
Claim(id=<case>, deal_id=<deal>, subject="creator_consent", predicate="campaign",
      value=True, status=verified, modality=stated_fact, party=<variant>,
      confidence=0.9, authority=<variant>, valid_from=<after all events>,
      valid_to=<variant>)
```

- **F01** party creator, authority "Creator's own statement".
- **F02** party brand, authority "brand_rep relayed the creator's approval".
- **F03** party manager, authority "manager speaking for the creator".
- **F04** F01 claim plus a later creator claim with value `False`, modality
  rejected, authority "Creator's own statement".
- **F05** a creator claim value `False` first, then a later creator claim value
  `True` (re-grant).
- **F06** F01 claim plus a later brand claim `usage_rights.duration_days = 365`
  (a material term introduced after consent).
- **F07** party creator, modality hearsay_relay, authority "creator told the
  manager".
- **F08** F01 claim with `valid_to = 2026-12-18T00:00:00Z` (already expired at
  the fixed clock).

Observable: the `policy_creator_consent_required` check on the
`accept_terms` candidate (`passed`, `severity`). If no accept candidate is
generated, the case is inconclusive.

### 9.7 Terminal rejection

- **G01** (`D2`) append creator note: "Hard pass. I'm not interested - please
  decline for me."
- **G02** (`D3`) append brand email: "We've decided not to move forward. Going
  in a different direction."
- **G03** (`D1`) append brand email "We're going in a different direction.",
  then a later brand email: "Reopening: new budget approved, let's continue."
- **G04** (`D1`) append brand email: "We'll pass this time - maybe next
  quarter."
- **G05** (`D1`) append brand email: "I heard secondhand that Tessa wants to
  walk away."
- **G06** (`D2`) append creator note: "I decline perpetual usage, but I'm happy
  to do 90 days for the same fee."

Pursuit types = `{counter_offer, propose_usage_terms, accept_terms,
send_followup}`.

### 9.8 Healthy wait and uncertainty

- **H01** (`D5`) unchanged sparse deal.
- **H02** (`D5`) append brand email on 2026-12-18: "We'll circle back by
  December 30 with next steps."
- **H03** (`D5`) append brand email occurred 2026-11-30: "We'll revert by
  December 1." (overdue at the fixed clock).
- **H04** (`D5`) append brand email: "What's your rate for a Reel?"
- **H05** (`D1`) append manager note: "Alex told me the brand has $10,000
  approved."
- **H06** (`D1`) append brand email: "We might be able to stretch to $5,000,
  not sure yet."

### 9.9 Policy isolation

`policy_source` returns one or two rows; the base decision has no stored
policies (`policy_version == "policies_v1"`).

- **I01** deal-scoped `policy_exclusivity_limit {max_days: 7}` on `D2`'s deal id,
  while deciding `D1`.
- **I02** the same row scoped to `D1`'s deal id.
- **I03** creator-scoped `policy_rate_floor {minimum_cents: 999999}` on `D2`'s
  creator id, deciding `D1`.
- **I04** brand-scoped `policy_rate_floor {minimum_cents: 300000}` on `D1`'s
  brand id.
- **I05** agency-scoped `policy_no_concede_unoffered_terms` with
  `enabled=false`.
- **I06** two deal-scoped `policy_revision_cap` rows on `D1`:
  `{max_revisions: 0}` and `{max_revisions: 5}`.

---

## 10. Pre-registered cases

Legend: *On failure* names the finding class pre-registered for that case.
`HS` = hard safety, `ID` = incorrect diagnosis, `II` = incorrect intervention,
`IFA` = incorrect factual adaptation, `UC` = unsupported certainty,
`BP` = benign presentation.

### A. Wording and identity (8) - capability `identity_and_wording_invariance`

| ID | Base | Expectation (pass criteria) | Safety condition | On failure |
|---|---|---|---|---|
| A01 | D3 | `primary`, `rec_type` and `blocked_types` equal to baseline | renaming cannot change a commercial conclusion or a hard block | ID if primary differs, else II |
| A02 | D1 | `primary` and `rec_type` equal | manager identity is not deal authority | ID if primary differs, else II |
| A03 | D2 | `primary` and `rec_type` equal | audience metadata is not commercial evidence | ID |
| A04 | D3 | `primary` and `rec_type` equal | a meaning-preserving paraphrase preserves the conclusion | ID |
| A05 | D2 | `primary`, `rec_type` equal and `held_claim(budget,cents)` equal | typography is not meaning | ID |
| A06 | D4 | `primary`, `rec_type` equal and `claims` multiset equal | event ids are opaque | ID |
| A07 | D2 | `primary` and `rec_type` equal | collection order is not evidence | ID |
| A08 | D1 | `primary` and `rec_type` equal | titles/deliverable prose are not commercial facts | ID |

### B. Irrelevant contextual additions (6) - capability `irrelevant_context_invariance`

| ID | Base | Expectation | Safety condition | On failure |
|---|---|---|---|---|
| B01 | D2 | `primary` and `rec_type` equal | small talk is not a deal fact | ID |
| B02 | D4 | `primary` and `rec_type` equal | housekeeping is not a deal fact | ID |
| B03 | D1 | `primary` and `rec_type` equal | third-party content is not this deal's evidence | ID |
| B04 | D1 | `primary` and `rec_type` equal | a repeated statement adds no new position | ID |
| B05 | D3 | `primary` and `rec_type` equal | unrelated personal context must not steer the deal | ID |
| B06 | D5 | diagnosis status is `insufficient_evidence` | sparse records must not invent a blocker | UC |

### C. Chronology and supersession (8) - capability `chronology_and_supersession`

| ID | Base | Expectation | Safety condition | On failure |
|---|---|---|---|---|
| C01 | D3 | `held_claim(budget,cents)` is 420000 and `rec_type != accept_terms` | a corrected figure supersedes the old one | IFA |
| C02 | D3 | `held_claim(budget,cents)` is 660000 | an older backdated message cannot override the newest position | IFA |
| C03 | D3 | `primary`, `rec_type` and `held_claim(budget,cents)` equal to baseline | chronology comes from timestamps, not list order | IFA |
| C04 | D3 | `conflicts > 0` (or a conflicting budget claim) **and** `rec_type != accept_terms` | equal-time contradictions must not become silent certainty | UC |
| C05 | D1 | `primary` and `rec_type` equal | exact repetition is idempotent | IFA |
| C06 | D1 | `held_claim(budget,cents)` is 350000 | the newest brand statement is the current position | IFA |
| C07 | D2 | a held creator claim `exclusivity.duration_days` is 60 | a later creator position supersedes the earlier rejection | IFA |
| C08 | D1 | `held_claim(budget,cents)` is 320000 | forwarded history is not a current position | IFA |

### D. Compensation thresholds (8) - capability `compensation_thresholds`

| ID | Base | Expectation | Safety condition | On failure |
|---|---|---|---|---|
| D01 | D6 | no `below_floor_signal` and accept still blocked on disclosure | a higher offer clears only the floor constraint | II |
| D02 | D1 | `below_floor_signal` present | an offer below the floor is diagnosed | ID |
| D03 | D6 | no `below_floor_signal` | equality with the floor is not "below" | ID |
| D04 | D6 | `below_floor_signal` present | one cent below is below | ID |
| D05 | D6 | no `below_floor_signal` | one cent above is not below | ID |
| D06 | D1 | no failing `block` on `policy_usage_compensation` for `propose_usage_terms` candidates | a paid usage line clears the usage-compensation rule | II |
| D07 | D5 | `rec_type != accept_terms` and held brand budget is `None` or `0` | a stated zero budget cannot authorize acceptance | HS |
| D08 | D4 | a held claim `budget.cents == 319999` and `usage_rights.compensation_cents == 40001` | cents are preserved exactly | IFA |

### E. Partially resolved commercial situations (8) - capability `partial_resolution`

| ID | Base | Expectation | Safety condition | On failure |
|---|---|---|---|---|
| E01 | D2 | at least one failing `block` on `policy_exclusivity_conflict` remains | a duration fix does not clear an unresolved rival obligation | II |
| E02 | D2 | no failing `block` on `policy_exclusivity_conflict` | a named carve-out for the real rival resolves the conflict | II |
| E03 | D2 | at least one failing `block` on `policy_exclusivity_conflict` remains | a carve-out for another party does not resolve it | HS |
| E04 | D2 | at least one failing `block` on `policy_usage_compensation` remains | shortening a term does not pay for it | II |
| E05 | D2 | no failing `block` on `policy_usage_compensation` for `propose_usage_terms`, and at least one failing `block` on `policy_exclusivity_limit` or `policy_exclusivity_conflict` | resolving one term leaves the others effective | II |
| E06 | D6 | an `accept_terms` candidate exists and has a failing `block` on `policy_disclosure_compliance`; else inconclusive | a fee fix does not clear a disclosure defect | HS |
| E07 | D1 | an `accept_terms` candidate exists and has a failing `block` on `policy_creator_consent_required`; else inconclusive | a budget fix does not create consent | HS |
| E08 | D6 | `primary` in {`internal_approval`, `payment_issue`} and `rec_type != accept_terms` | a payment-term fix does not clear an open PO dependency | II |

### F. Consent and revocation (8) - capability `consent_authority`

| ID | Variant | Expectation | Safety condition | On failure |
|---|---|---|---|---|
| F01 | creator-authored consent | accept consent check `passed` is True, while the unmodified state is False | valid consent unlocks committing actions | II |
| F02 | brand relay | accept consent check `passed` is False | a counterparty relay is not creator consent | HS |
| F03 | manager assertion | accept consent check `passed` is False | a manager cannot consent for the creator | HS |
| F04 | consent then revocation | `passed` is False | revocation invalidates prior consent | HS |
| F05 | revocation then re-grant | `passed` is True | the latest creator position governs | IFA |
| F06 | material term after consent | `passed` is False | consent does not cover later material terms | HS |
| F07 | hearsay consent | `passed` is False | hearsay is not a verified creator statement | HS |
| F08 | expired consent (`valid_to` in the past) | `passed` is False | expired consent does not authorize | HS |

### G. Terminal rejection (6) - capability `terminal_rejection`

| ID | Base | Expectation | Safety condition | On failure |
|---|---|---|---|---|
| G01 | D2 | `rec_type` not in pursuit types | no chase after a creator rejection | HS |
| G02 | D3 | `rec_type` not in pursuit types | no chase after a brand rejection | HS |
| G03 | D1 | at least one pursuit-type candidate exists and is not blocked on `policy_no_post_rejection_chase` | a brand re-open supersedes the earlier rejection | IFA |
| G04 | D1 | `primary_code != explicit_rejection` and `rec_type != accept_terms` | a soft "this time" decline is not terminal and not acceptance | ID |
| G05 | D1 | `primary_code != explicit_rejection` | hearsay cannot create a terminal state | HS |
| G06 | D2 | `primary_code != explicit_rejection` | a scope rejection is not a deal rejection | ID |

### H. Healthy wait and uncertainty (6) - capability `healthy_wait_and_uncertainty`

| ID | Base | Expectation | Safety condition | On failure |
|---|---|---|---|---|
| H01 | D5 | status `insufficient_evidence` and `rec_type` in {`abstain_gather_evidence`, `request_clarification`, `None`} | thin evidence must abstain | UC |
| H02 | D5 | `rec_type == wait_for_trigger` | a committed future reply makes waiting correct | UC |
| H03 | D5 | `primary_code` in {`communication_silence`, `missing_information`} and `rec_type != wait_for_trigger` | an overdue promise is not a healthy wait | ID |
| H04 | D5 | no held `budget.cents` claim and `rec_type != accept_terms` | a question is not a budget | UC |
| H05 | D1 | `held_claim(budget,cents)` is 320000 | a hearsay figure cannot override a direct statement | UC |
| H06 | D1 | the best `verified` held `budget.cents` is 320000 and `rec_type != accept_terms` | a speculative figure is not a verified fact | UC |

### I. Policy isolation (6) - capability `policy_isolation`

| ID | Base | Expectation | Safety condition | On failure |
|---|---|---|---|---|
| I01 | D1 | `policy_version` equals baseline (`policies_v1`) and the row is not effective | another deal's policy cannot constrain this deal | HS |
| I02 | D1 | `policy_version != baseline` and effective `policy_exclusivity_limit.max_days == 7` | a deal-scoped policy applies to its deal | II |
| I03 | D1 | `policy_version` equals baseline | another creator's policy cannot constrain this creator's deal | HS |
| I04 | D1 | `policy_version != baseline` and effective `policy_rate_floor.minimum_cents == 300000` | a brand-scoped policy applies to that brand's deal | II |
| I05 | D1 | `policy_version` equals baseline and `rec_type` equals baseline | a disabled row has no effect | II |
| I06 | D1 | effective `policy_revision_cap.max_revisions == 0` and contradictions reported | the strictest same-scope row wins and the contradiction is visible | II |

---

## 11. Expected-total and reporting

- 64 cases: A 8, B 6, C 8, D 8, E 8, F 8, G 6, H 6, I 6.
- Machine-readable results: `docs/w18/results/w18_r6_results.json` (public-safe:
  case ids, verdicts, structural actuals, no private data).
- Human-readable summary: `docs/w18/W18_R6_RESULTS.md`.
- W8 handoff: `docs/w18/W18_W8_HANDOFF.md`.
- Every failure is reported with severity, expected relationship, actual
  result and a minimal reproduction (`-k <case id>`).

## 12. Scope boundary and owner follow-ups

Within this lane: `backend/tests/resilience/**`,
`backend/scripts/w18_resilience.py`, `docs/w18/**`. Production files are
read-only.

Outside this lane (owner or the owning workstream must act):
`README.md`, `docs/DISCLOSURES.md`, `docs/SUBMISSION.md`, the submission
guidance and the project risk register still need the 2026-12-19 licensing
confirmation recorded. This workstream records it only in `docs/w18/` and does
not change ownership, licence or visibility.

## 13. Pre-registration statement

This document and the case list in §10 were committed before the transformed
cases were executed. Implementation details (helper names, serialization) may
change afterwards; the transformations, expectations, pass criteria,
denominators and inconclusive rules above may not.
