# W8 Regression and Risk Register

Severity: **H** blocks a truthful demo or claim · **M** visible quality or reliability gap · **L** minor or documented.

| # | Risk | Sev | Evidence | Mitigation / owner |
|---|---|---|---|---|
| R1 | **Model-assisted quality is unqualified.** The mode is implemented, bounded and tested with doubles, but no real-provider run has been measured. | H | `app/inference.py`, `RUNBOOK.md` §2 | Default is rules-only and constructs no provider; a key alone cannot enable a call. W7 and W4 should qualify FULL mode on the dev split before claiming it. Owner W7/W4 |
| R2 | **Factual flip in showcase 003 is a near-tie.** The scenario B recommendation change is between two usage proposals scored 0.728 vs 0.728; any small change in W2's scoring can stop it from flipping | M | VERIFICATION B; `test_b_*` asserts the flip so it fails loudly | Present it honestly as "the new facts reorder close options". Owner W2/W10 |
| R3 | **Preference adaptation rarely reorders.** One bounded step (0.03) leaves deal 004's top action in place (gap ≈0.065). A reorder shows only on near-ties | M | VERIFICATION C | Demo the weight change plus the 003 near-tie reorder; never claim one click changes the recommendation. Owner W10 |
| R4 | ~~No live "new message" entry in the UI.~~ **Fixed (e557929):** the deal page records brand/creator/internal/system messages through the real API with validation, busy/error states, an `event_persisted` disclosure and a diff summary. | M → closed | `RecordMessage.tsx` | Fixture mode keeps its scripted replay. Owner W6 |
| R5 | ~~Engine narrative leaks internals.~~ **Fixed (5eacf4c):** summaries, rationales, conflict text, claim notes and the desk's authority label read as commercial language; a showcase+dev scan finds no boolean reprs, bracket tags, tier/weight tokens, action enums or record ids. | M → closed | `tests/integration/test_explanation_quality.py` | Structured enums remain in their fields as the audit view. Owner W1/W2/W6 |
| R6 | ~~Stored policies are not enforced.~~ **Fixed (a9298c1):** API-saved policies reach the engine, hard rules can only tighten, unsupported rows are reported. | M → closed | `POLICY_COVERAGE.md` | See R18-R21 for the remaining policy limits. Owner W5/W2/W8 |
| R7 | **W1 commitment coverage is phrase-dependent.** "we will confirm by Friday December 22" → `insufficient_evidence`; W1's SLA phrasing → healthy wait | M | W8 edge probe | Coverage gap for W1; not tuned (no held-out tuning). Owner W1 |
| R8 | W7 circuit breaker counts only transport failures; repeated malformed or schema-mismatch outputs keep spending | M | `adaption.py` | Add schema failures to the breaker or a per-run budget before any paid run. Owner W7 |
| R9 | W2's provisional vs confirmed preference labelling (`_direction_counts`) is in memory and resets on restart | L | Code audit | Weights and versions persist (fixed); only the label resets. Owner W2 |
| R10 | W5 validates quotes in state and decision refs at creation; decision-level grounding is also asserted by W8 tests on showcase and dev only, not on arbitrary live text | L | `test_every_quote_*` | W5's gate still rejects ungrounded output at runtime (502 by design). Owner W5 |
| R11 | `sqlite3` with `check_same_thread=False`: safe only while each connection stays request-scoped | L | 3be6b30 | Keep connections request-scoped. Owner W5 |
| R12 | Product name in `/api/meta` and the UI is "Adaptive Deal Intelligence"; the project's public name is Tempo | L | `/api/meta` | Branding is W10's call; W8 did not change it |
| R13 | Qwen IDs appear in W7 research docs and as a model string in W7 test fixtures; the code defaults are gemma-4 (no Qwen) | L | `grep qwen` | No runtime use. W7 may scrub the fixture strings. Owner W7 |
| R14 | ~~21 lint findings in W0 files under the newer ruff.~~ **Fixed (3b81e5f):** mechanical fixes, no rule disabled; `ruff check app tests scripts` is clean. | L → closed | VERIFICATION §2 | Owner W0/W8 |
| R15 | Not multi-tenant: no auth, single SQLite file, global preferences | L (for demo) | Design | Never imply production readiness. Owner all |
| R17 | Relative DB paths resolve differently: the server resolves `ADI_DB_PATH` against the repo root, the scripts resolve `--db` against the cwd. `ADI_DB_PATH=demo.db` serves an empty `./demo.db` at the root, which is not git-ignored (`backend/*.db` only) | L | `settings._resolve_db_path` vs `scripts/*settings_for` | Runbook uses `backend/demo.db`. Unify in W5 |
| R16 | No `npm audit` / `pip-audit` run; Starlette warns that `httpx` with TestClient is deprecated | L | VERIFICATION §2 | Run the audits when network use is authorized. Owner W5/W6 |
| R18 | **W4 edit-style feedback carries no edited-action content.** The driver passes the targeted candidate unchanged rather than inventing terms; metrics that need a substantive edit are not scorable. | M | `eval_driver._feedback` comment | Documented to W4 in `W4_HANDOFF.md`; do not fabricate feedback content or change pre-registered metrics. Owner W4/W8 |
| R19 | `preference_changed` feedback without a structured direction (`weight_deltas` or `prefer`/`over`) moves no weights. This is a legitimate recorded no-op, not an adaptation failure. | L | `preferences._route`; W4 feedback view has no direction field | Keep the distinction in reports; do not parse free-text notes into weight changes. Owner W2/W4 |
| R20 | Only one active rival exclusivity obligation is checked (the parameter holds one name); a second declared obligation is not compared. | L | `integration/policies._strictest`; `POLICY_COVERAGE.md` §3 | The evidence's conflict is never replaced by a declared one. Owner W2/W8 |
| R21 | **Seven public-corpus policy keys have no W2 rule** (`brand_safety_strict`, `min_turnaround_hours`, `no_raw_footage_free`, `no_unqualified_quote_assumption`, `preferred_net_days`, `requires_po_before_shoot`, `territory`). | L | `POLICY_COVERAGE.md` §2 | Reported as `ignored`, never applied. Mapping them would need new rule semantics. Owner W2/W3 |
| R22 | Counter and usage drafts can still exceed the brand's verified budget when the creator floor plus a usage line does not fit it; the budget rule then warns instead of blocking. | L | `library.base_offer`; `policy_brand_budget_limit` | Advisory by design; the decision shows the warning. Owner W2 |
| R23 | Request-size limits are enforced from `Content-Length`; a chunked body without that header is bounded only by the server. | L | `api/middleware.py` | Controlled local demo; add a counting receive wrapper before any deployment. Owner W5 |

## Regression guards added

- `backend/tests/integration/` (25 tests) pins every fix above, scenarios A–G, and verbatim grounding on all public showcase and dev decisions.
- Fixtures pin `llm_provider="mock"` and delete `ADAPTION_API_KEY`, so the suite can never spend money.
- `frontend/tests/lib.test.ts`: current-claim selection and parameter display.

