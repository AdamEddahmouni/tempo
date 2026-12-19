# W13: Product Language, Repository Organisation and Presentation

- **Branch:** `wp/w13-product-polish` (worktree `.worktrees/w13-product-polish`)
- **Base:** `fa9fa69` (W8-R3 verified checkpoint)
- **Scope:** wording, documentation and file organisation only. No behaviour change.

`backend/`, `contracts/`, `data/`, `arena/` and `scripts/` are byte-identical to `fa9fa69`. The frontend changes are string literals, two `title` tooltips and the test assertions that pinned the old wording. No logic, props, routes, API calls, policies, ranking, consent rules or simulation notices were changed.

Related deliverables:

- [Product language guide](../PRODUCT_LANGUAGE.md)
- [Naming conventions](../NAMING_CONVENTIONS.md)
- [Repository organisation map and documentation index](../README.md)
- [Getting Started guide](../GETTING_STARTED.md), which now holds the setup material from the old README

---

## 1. Public-facing content audit

| # | Surface | Finding | Action |
|---|---|---|---|
| C1 | Root README (55 KB, 20 sections) | Opened with a status block of workstream IDs, commit SHAs and audit codes. The product description started below a 20-item table of contents. Judges had to read W-codes to find what Tempo does. | Rewritten, product first. Setup moved to `docs/GETTING_STARTED.md`, full metrics stay in `docs/EVALUATION.md`, audit status stays in `docs/SUBMISSION.md`. |
| C2 | Root README | Claimed a "19-code" blocker taxonomy and "16 intervention types". The shipped contracts and engine define **12** `BlockerCode` and **13** `ActionType` values. The 19 and 16 figures come from W3's proposed research catalogue. | New README uses 12 and 13, verified from `contracts/schemas/*.json` and `backend/app/domain/intelligence.py`. W9 should correct the Devpost draft as well (§8.2). |
| C3 | Root README | Project tree listed `data/fixtures/`. The fixtures live in `contracts/fixtures/`. | Corrected in the new repository map. |
| C4 | Root README | Licence anchor `docs/DISCLOSURES.md#8-repository-license` did not resolve. | New link targets the real heading. |
| C5 | `docs/w3/*` (30 links) | Links were absolute `file:///c:/Users/<user>/...` paths. They were broken on GitHub and exposed a local user path. | Rewritten as relative links. Link targets only, no wording changed. |
| C6 | `docs/w8/W8_R2_FINAL_RELEASE_REPORT.md` (6 links) | `w7/…` and `w4/…` links resolved inside `docs/w8/`. | Corrected to `../w7/…` and `../w4/…`. |
| C7 | `docs/SUBMISSION.md` | Linked to an anchor in the old README. | Re-pointed to the new README's credits section. |
| C8 | `frontend/README.md` | Titled "W6 / W6-R1". Mixed run instructions with remediation history and AUD codes. | Rewritten as an app guide. The history now lives in `docs/w6/`. |
| C9 | `frontend/W6_*.md` | Three engineering handoffs sat at the frontend root, beside the app's README. | Moved to `docs/w6/`, which matches the `docs/w<N>/` convention. |
| C10 | App: Intelligence Lab | Eyebrows read "Pillar 1 · Factual adaptation" and "Pillar 2 · Preference adaptation". Tags read "Factual diff recorded" and "Weights constant". | Plain product language (§3). |
| C11 | App: engine notice | "Deterministic rules-only evaluation", "The engine used its rules only", tag "Rules only". | "Rules-based analysis". Fallback is explained as "model assistance was unavailable". The "Not a full analysis." warning is kept. |
| C12 | App: Decision approval | "server-side validation", "disposition", "finalized", "stale", "backend API" across eleven strings. | Rewritten. Every simulation and "nothing was sent" notice is kept. |
| C13 | App: policies | `<option>` labels "warn" and "block" in lower case. Headings "Fixed invariants (always enforced)" and "Hard safety safeguards". | "Warn" and "Block". "Always enforced", "Hard safeguards". |
| C14 | App: decision detail | "Pareto" and "Pareto-efficient" were unexplained. | Kept as labels (tests and users rely on them). Added tooltips: "No other option is better on every priority". |
| C15 | App: naming | Workspace shown as "Intelligence lab" in the app and "Intelligence Lab" in the docs. | "Intelligence Lab" everywhere. |
| C16 | Devpost draft (`docs/w9/DEVPOST_DRAFT.md`) | Dense with workstream codes, backticked identifiers and "obsidian executive" adjectives. Repeats C2. | Not edited, because W9 owns it. Replacement copy in §8.2. |
| C17 | API metadata (`app/main.py`, `pyproject.toml`) | The FastAPI title is already `Tempo`. The Python distribution is `adaptive-deal-intelligence`. | Left unchanged to keep W8/W11 merges clean and `openapi.json` stable. Rename proposed in §5. |
| C18 | Screenshots in `frontend/verification/` | Authentic captures from W6-V2. A few labels predate C10–C21. | Kept. The README caption says so. Recapture is a W10 task (§8.3). |
| C19 | App: recommendation and decision | "Run a decision", "No decision yet", "Run a fresh decision" and "Re-run the decision" used *decision* for what Tempo produces. | "Get a recommendation", "No recommendation yet", "Run the recommendation again". The manager's approve, edit or reject remains the *decision*. |
| C20 | App: Lab banner | "Internal synthetic evaluation — NOT official OVO Arena accuracy." | "Internal evaluation on synthetic data. These are not official OVO Arena scores." The disclosure is kept, minus the shouting. |
| C21 | Backend-generated text (found in the browser walkthrough) | The Operations reason "No decision yet - analyze this deal" (`backend/app/services/workflow.py:650`) and the Decision summary paragraph ("Diagnosis: terms usage rights (heuristic confidence 0.90, not a probability). brand and creator side hold…") are written by the engine, so they show raw codes and lower-case sentence starts. | **Not changed**, because W13 does no backend work and W8 is merging W11 into the same area. Follow-up for W8 or W1 after the freeze: humanise these strings in the engine, or map them in `labels.ts`. |
| C22 | App: consent checkbox | "Tessa Morales has to agree before anything is sent, and I confirm creator consent is acknowledged." is awkward. | **Not changed**, because it is consent wording (§10 of the brief). Suggested for owner or W9 approval: "Tessa Morales has to agree before anything is sent. I confirm she has given her consent." Check that this matches what `creator_consent_confirmed` is meant to attest. |

What already worked well: most app copy (empty states, error states, evidence wording, demo-data notes, consent text) was concise and human after W6-V2. W13 left it alone.

## 2. Implemented refinements

1. New root `README.md`: product first, quickstart, a two-minute walkthrough, a plain-language architecture diagram, an honest results table, the Adaption story, limitations, credits and licence. About 150 lines instead of 55 KB.
2. New `docs/README.md`: documentation index in seven groups and a repository map.
3. New `docs/GETTING_STARTED.md`: install, demo, helpers, tests and analysis modes, in one place.
4. New `docs/PRODUCT_LANGUAGE.md` and `docs/NAMING_CONVENTIONS.md`.
5. Rewritten `frontend/README.md`.
6. About 60 user-visible strings changed across 16 frontend source files (§3), plus 12 test assertions in 3 test files that pinned the old wording.
7. 37 broken or private-path links fixed (C4–C7).
8. W6 handoffs moved into `docs/w6/` (§4).

## 3. Before and after

| Where | Before | After |
|---|---|---|
| Lab eyebrow | Pillar 1 · Factual adaptation | Updated based on new information |
| Lab eyebrow | Pillar 2 · Preference adaptation | Adjusted to your preferences |
| Lab tag | Factual diff recorded / Weights constant | Change recorded / Preferences unchanged |
| Lab intro | A new event changes the state of the deal. The weights stay the same. | New information changes what Tempo knows about the deal. Your preferences stay the same. |
| Lab | Interactive sensitivity sandbox | Try different priorities |
| Lab | Hard-policy wall | Blocked by policy |
| Lab | Client-verified integrity | Checked in your browser |
| Engine tag | Rules only / Partial | Rules-based / Partial analysis |
| Engine notice | Deterministic rules-only evaluation — external model assistance is turned off for this run. | Produced by Tempo’s rules-based analysis. Model assistance is off for this run. |
| Engine notice | The engine used its rules only for this decision. | Model assistance was unavailable, so Tempo’s rules produced this recommendation. |
| Reason | No external model provider is configured; deterministic rules-only cycle ran. | Rules-based analysis: no model provider is configured. |
| Approval | Proposal pending server-side validation. | Tempo will check this proposal first. |
| Approval error | Rejected by server-side hard policy validation | Blocked by a hard policy |
| Approval error | Hard constraints are authoritative. No disposition was persisted and nothing was sent. | Hard policies always take precedence. Nothing was recorded or sent. |
| Approval error | Decision is stale and cannot be approved or edited | This recommendation is out of date |
| Approval state | This decision is finalized and already marked approved. Simulated disposition recorded — nothing was sent. | This recommendation is already approved. The approval is simulated, so nothing was sent. |
| Approval hint | Edited proposals are validated by the server. Focused keys: A approves… | Tempo checks edited proposals against every hard policy. Shortcuts when focused: A approves… |
| Network error | Could not reach the backend API | Could not reach the Tempo server |
| Decision | Re-evaluation triggers | Watch for |
| Decision | No decision yet / Run a decision | No recommendation yet / Get a recommendation |
| Policies | Decisions made before this change are stale; re-run the decision to apply it. | Recommendations made before this change are now out of date. Run the recommendation again to apply it. |
| Lab banner | Internal synthetic evaluation — NOT official OVO Arena accuracy. | Internal evaluation on synthetic data. These are not official OVO Arena scores. |
| Decision | Multi-objective profile / Comparative tradeoffs | How this option scores / Trade-offs |
| Decision | Recommended intervention | Recommended action |
| Deal | Reconstructed state | Deal facts |
| Deal | Live factual input | New information |
| Policies | Fixed invariants (always enforced) | Always enforced |
| Nav and title | Intelligence lab | Intelligence Lab |
| README opening | "Current Repository Status (Checkpoint `W8-R3` / `wp/w8-release` on qualified engine `884dfa8`): Consolidates the W6-V2…" | "Tempo is adaptive deal intelligence for creator–brand partnerships. It reads the messy record of a sponsorship deal, explains why the deal has stalled, and recommends the next move…" |

## 4. Rename and relocation inventory

| From | To | References updated | Risk |
|---|---|---|---|
| `frontend/W6_R1_HANDOFF.md` | `docs/w6/W6_R1_HANDOFF.md` | `frontend/README.md` (rewritten) | None: no code, test or manifest references it |
| `frontend/W6_V2_HANDOFF.md` | `docs/w6/W6_V2_HANDOFF.md` | No inbound references. One code-span path inside made repository-relative. | None |
| `frontend/W6_V2_DESIGN_AND_AUDIT.md` | `docs/w6/W6_V2_DESIGN_AND_AUDIT.md` | No inbound references. One code-span path inside made repository-relative. | None |

All three moves used `git mv`, so `git log --follow` keeps their history. Nothing else was renamed.

## 5. Proposed higher-risk changes (not implemented)

| Proposal | Benefit | Dependencies found | Migration plan |
|---|---|---|---|
| P1. Rename the Python distribution `adaptive-deal-intelligence` → `tempo` and the npm package `adaptive-deal-intelligence-frontend` → `tempo-app` | Package names match the product | `pyproject.toml`, `package.json`, `package-lock.json`, any existing editable installs (`pip install -e`) | Change both names in one commit after the release freeze. Regenerate the lock file. Reinstall venvs (`pip uninstall adaptive-deal-intelligence`). The import package stays `app`, so no code changes. |
| P2. Rename the GitHub repository to `tempo` (§6) | First impression matches the product | Clone URLs in README, GETTING_STARTED, Devpost draft and portal fields | GitHub redirects old URLs automatically. Update the four docs after the owner renames the repository. Do this before the Devpost submission, or not at all, so the submitted URL is final. |
| P3. Move workstream folders to `docs/engineering/w<N>/` | Separates records from product docs on disk | **High.** Paths are referenced from `backend/scripts/export_openapi.py`, `backend/app/eval/cli.py`, `backend/app/eval/engine_adapter.py`, `backend/app/eval/policies.py`, `backend/app/providers/adaption.py`, `backend/app/qualification/pricing.py`, `backend/app/actions/context.py`, `backend/app/integration/engine.py`, `backend/tests/eval/test_heldout_dataset.py`, `backend/tests/test_workstreams_manifest.py`, `frontend/scripts/gen-types.mjs`, `frontend/src/api/contracts.gen.ts`, frozen `data/eval/w4/*.json` and `data/adaption/manifests/e2.json`, plus more than 60 doc cross-links | **Do not do this.** Frozen manifests record these paths as provenance and cannot be edited. `docs/README.md` §6 gives the same separation without moving anything. |
| P4. Move `docs/PROJECT_STATE.md`, `W0_FOUNDATION.md`, `WORKTREE_PLAYBOOK.md` and `workstreams.json` into an engineering folder | Shorter top-level `docs/` | `backend/tests/test_workstreams_manifest.py` reads `docs/workstreams.json`. Nine docs link to `PROJECT_STATE.md`. | Move the three Markdown files only, with a link-update pass. Leave `workstreams.json` in place. Low value: wait until after submission. |
| P5. Rename `backend/scripts/w8_showcase.py` → `demo.py` (or merge it into the existing `demo.py`) | Removes the workstream name from the main demo command | README, GETTING_STARTED, W10 demo handoff, W8 runbook, Devpost draft, `frontend/README` | Add the new entry point and keep `w8_showcase.py` as a thin wrapper for one release. Update the docs. Touches backend, so it should go through W8. |
| P6. Rename `frontend/design/previews/concept-*.html` and the `verification/w6-*` folders | Consistency | README image links, W6 docs | Not worth it. The names are already descriptive and lowercase. |
| P7. Recapture the README screenshots with the W13 copy | Screenshots match the app | W10 media pipeline | W10 task (§8.3) |

## 6. GitHub presentation recommendations

These are for the owner to apply. W13 changed no remote settings.

- **Repository name:** `tempo` (or `tempo-deal-intelligence` if `tempo` is taken on the account). The current name `adaptive-deal-intelligence` predates the product name.
- **Description (≤ 350 characters):** "Tempo: adaptive deal intelligence for creator–brand partnerships. Diagnoses why a sponsorship deal has stalled, recommends the next move within agency policy, and adapts to new information and manager feedback. Evidence-grounded, human-approved, simulated outbound. OVO Hack 48, Track 3."
- **Website:** the Devpost project URL, once published.
- **Topics:** `creator-economy`, `influencer-marketing`, `deal-intelligence`, `decision-support`, `human-in-the-loop`, `evidence-grounding`, `fastapi`, `react`, `typescript`, `sqlite`, `llm`, `adaption-labs`, `hackathon`, `ovo-hack-48`.
- **Social preview (1280×640):** black background (`#09090D`) with the violet Tempo bar mark from `frontend/src/components/TempoMark.tsx`. "Tempo" in Schibsted Grotesk Bold, and the tagline in Newsreader italic. On the right, a cropped real capture of the Decision workspace (`03-decision-desktop.png`), no mock-ups. W10 owns production.
- **Pinned README sections:** keep the first screen to the pitch, the hero screenshot and "Why Tempo". The current README already does this.
- **Licence display:** GitHub shows "No licence" because there is no `LICENSE` file, which matches owner decisions D01–D13. If the owner wants the evaluation grant visible in the sidebar, add a short `LICENSE` file with the README's licence paragraph. That is an owner decision, not a W13 change.
- **Releases:** tag the frozen submission commit (for example `v1.0.0-ovo`) with a short release note that links the README, EVALUATION and the Devpost entry.

## 7. Verification

Run in `.worktrees/w13-product-polish` on Windows 11 with Python 3.10 and Node 22.

| Check | Result |
|---|---|
| Frontend typecheck (`npm run typecheck`) | Pass |
| Frontend tests (`npx vitest run`) | 80 passed, 0 failed (same count as `fa9fa69`) |
| Frontend production build (`npm run build`) | Pass |
| Backend lint (`ruff check app tests scripts`) | All checks passed |
| Backend tests (`pytest`, `TEMPO_INFERENCE_MODE=rules_only`) | 719 passed, 14 skipped (sealed held-out custody checks), 0 failed. Same as `fa9fa69`. Backend code is unchanged. |
| API and contract compatibility | `git diff fa9fa69 -- backend contracts data arena scripts docs/w5/openapi.json frontend/src/api` is empty, so endpoint paths, schemas, IDs, manifests and the generated types are unchanged. |
| Markdown link check (all tracked and new `.md`, relative links and heading anchors) | 211 links, 0 broken. The baseline at `fa9fa69` had 37 broken links. |
| Stale terminology search | No remaining "Intelligence lab", "disposition", "server-side", "backend API", "Pillar", "rules-only" or "degraded mode" in user-visible frontend strings. The only hits are code comments and the generated `contracts.gen.ts`. |
| File-reference integrity | Moved files: no inbound references from code, tests or manifests (`git grep`). |
| Accessibility text | Changed visible labels keep their accessible names. The new tooltips use `title` on a wrapper without changing the button's accessible name (the visual-excellence test still finds the "Pareto" filter by role and name). |
| Browser walkthrough | Live API (`rules_only`) on a freshly seeded showcase database. Operations, Deal (`deal_show_003`), Decision (got a recommendation, opened the approval dialog and cancelled it) and Intelligence Lab all render the new wording, and the Rules-based notice shows correctly. Nothing was approved or sent. Found C19–C22. |

## 8. Handoffs

### 8.1 W8: integration instructions

1. W13 touches no backend, contract, data, arena or script files, so it cannot conflict with the W11 safety merge (`10f768b`, backend and `docs/w11/` only) or W7 Phase 5B (backend and `docs/w7/` only).
2. Merge after W11: `git merge --no-ff wp/w13-product-polish`. Expected conflicts:
   - `README.md`: take W13's version. If W8 adds new release facts (W11 status, the final `arena/answers.json` provenance), add them to `docs/SUBMISSION.md` or `docs/PROJECT_STATE.md`, not to the README status block. The README should only change if a headline number changes.
   - `frontend/**`: none expected unless another branch edits the same strings.
3. After merging, re-run the frontend checks (`npm run typecheck`, `npm test`, `npm run build`) and the backend suite, then re-run the link check (`docs/w13/W13_REPORT.md` §7).
4. If W8's final numbers change (for example after W11 or an `arena/answers.json` regeneration), update the README results table and `docs/EVALUATION.md` together.
5. Any future rename from §5 should go through W8 as its own commit.

### 8.2 W9: submission copy

Suggested replacements for `docs/w9/DEVPOST_DRAFT.md`. Facts are unchanged. Correct the taxonomy counts (C2).

**Tagline:** The right move, at the right time.

**Elevator pitch (≤ 200 characters):** Tempo works out why a creator–brand deal has stalled and recommends the next move, inside your agency's rules. Every fact is quoted, every action is human-approved, and nothing is sent automatically.

**What it does:**

> Sponsorship deals rarely die with a "no". They go quiet over an unpriced usage clause, an exclusivity clash or a budget waiting on finance, and a generic follow-up makes it worse.
>
> Tempo reads the whole record (emails, DMs, call notes, redlines) and rebuilds what has actually been agreed, linking every fact to the exact quote it came from. It separates the real blocker from symptoms like silence, across 12 blocker categories, and says so when the record is too thin to tell. It then proposes concrete next moves across 13 action types, checks each against the agency's policies and the creator's consent, and ranks only the ones that pass.
>
> When new information arrives, Tempo shows exactly what changed and marks the old recommendation out of date. When a manager approves, edits or rejects, it adjusts its priorities in small, bounded steps without touching the facts. Everything outbound is simulated, and nothing is ever sent.

**Results (one paragraph):**

> On our 64-scenario public development set, Tempo identified the primary blocker 80% of the time, against 32% for a keyword baseline, and recommended an acceptable action 77% of the time, against 41%. On 29 separately written held-out scenarios the gains were modest (16 of 22 against 14 of 22 for blockers), with overlapping confidence intervals, and the baseline abstained better. All data is synthetic. These are our own evaluations, not official Arena scores.

**Adaption (one paragraph):**

> Tempo's optional model-assisted mode runs `gemma-4-31b-it` through the Adaption API, behind a grounding check that rejects any unquoted claim and an automatic fallback to the rules. It matched or slightly improved on the rules in our tests. A pre-registered Adaptive Data pilot produced 60 synthetic rows, none of which passed our quality gates, so we declined it. We also decided not to fine-tune a model on a corpus this small. Total spend was about 4.5 credits.

Avoid in Devpost copy: workstream codes (W1, W8-R3), audit codes, commit SHAs, "obsidian executive", "forensic", and backticked identifiers in prose.

### 8.3 W10: media terminology

- **Workspace names:** Operations, Deal, Decision, Intelligence Lab (capital L).
- **On-screen labels changed by W13**, which existing captures predate. Recapture these if they appear in the video or stills:
  - Intelligence Lab eyebrows: "Updated based on new information" and "Adjusted to your preferences" (were "Pillar 1 · Factual adaptation" and "Pillar 2 · Preference adaptation")
  - Intelligence Lab tags: "Change recorded" and "Preferences unchanged"
  - Engine tag "Rules-based" (was "Rules only")
  - Deal: "Deal facts", "New information", Policies "Always enforced" and "Hard safeguards"
  - Decision: "Recommended action", "How this option scores", "Trade-offs", "Watch for", "Get a recommendation"
  - Intelligence Lab banner: "Internal evaluation on synthetic data. These are not official OVO Arena scores."
- **Narration vocabulary:** say "recommendation" for what Tempo produces and "decision" for what the manager does. Say "rules-based analysis" and "model-assisted analysis", not "rules-only mode" or "degraded mode". Say "updated based on new information" and "adjusted to your preferences", not "Loop A/B" or "factual/preference adaptation".
- **Always say on camera** that approvals are simulated and nothing is sent, and that all data is synthetic.
- **Alt-text pattern:** "Tempo <Workspace> workspace: <what the screen shows>". For example: "Tempo Decision workspace: a ranked recommendation with evidence, policy checks and a simulated approval bar."
- **Captions:** sentence case, no workstream codes, no commit SHAs.

## 9. Remaining limitations and owner decisions

1. **Engine-generated text is still raw in places** (C21). It needs a backend change after the freeze.
2. **Consent sentence** (C22) awaits owner or W9 wording approval.
3. **Screenshots predate the W13 wording.** This is disclosed in the README. Recapture is a W10 task.
4. **Owner decisions needed:** repository rename (P2), package rename (P1), adding a `LICENSE` file that states the evaluation grant (§6), and GitHub topics and description (§6).
5. **The Devpost draft still contains the 19/16 taxonomy figures** until W9 applies §8.2.
6. **`docs/SUBMISSION.md`, `docs/PROJECT_STATE.md`, `docs/EVALUATION.md` and `docs/ADAPTION.md`** were left in their W8-R3 wording apart from one link fix, because W8 is still updating release status in them. They remain accurate but dense. A plain-language pass is worth doing after the release freeze.
7. **POSIX commands** in GETTING_STARTED have not been run on Linux or macOS, as before. This is disclosed.
