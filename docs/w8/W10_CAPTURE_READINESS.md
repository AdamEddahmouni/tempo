# W10 Capture Readiness

> **Status: HOLD** for final media capture until the owner freezes the candidate and W4's safety verdict is stated on screen. This is a readiness note, not a capture authorization.

## 1. What to capture

| Item | Requirement |
|---|---|
| Candidate | `a00af815890c2aca8d3ea136ad815e4c9b0d0e04` (runtime; later commits are docs-only) |
| Mode | `rules_only`, no API key, no paid inference |
| Backend | Fresh seeded showcase DB, isolated port (e.g. 8018) |
| Frontend | Vite live mode proxied to that backend, isolated port (use `--port 5199 --bypass-lock` if the W10 stack occupies 5173) |
| Browser | Fresh profile; 1440 px desktop stills and 375 px mobile checks |
| Pages | Operations queue, Deal workspace, Decision summary, Approval bar, Intelligence Lab, Policies |
| Outputs | 2-3 min demo video, 4 curated stills, Devpost/Portal assets |

## 2. Mandatory on-screen labels

- Any held-out figure must carry **"Safety HOLD"** and the **13/34 final stages unverifiable** caveat.
- Internal synthetic results must be labelled **NOT official OVO Arena accuracy**.
- Model-assisted results must be labelled historical (`884dfa8`), not current.
- Do not show W4 fresh-blind case material; none exists in the checkout.

## 3. What changed since the W8-R5 capture guidance

- W11-R2 added the administrative-countersignature healthy wait and tightened counterparty-relayed consent. The dev `scn_dev_058` revision display can differ; showcase metrics are unchanged.
- `arena/answers.json` was regenerated at `0eb0093` - if Arena packaging is shown, use the current file.
- Public dev figures changed slightly: status agreement `69/79`, healthy wait `4/4`, proposed avoidance `412/460`, factual adaptation `8/10`. The README and `docs/EVALUATION.md` now carry these values.
- The W8-R5 fixes remain: stale decision ids after a DB reseed are dropped, and the queue shows "No recommendation yet - open the deal to get one" until a deal is opened.

## 4. Known wording to keep in frame

- "Diagnosis: …" and "Recommended next step: …" in the decision summary.
- "No recommendation yet - open the deal to get one" in the Operations queue.
- Consent line in the approval bar: **prepared, not applied** owner wording is still pending approval; capture the current sentence until the owner approves the change.

## 5. Capture do-nots

- Do not show private held-out or fresh-blind material.
- Do not describe public `71/71` or `8/8` final-recommendation checks as held-out clearance.
- Do not show a recommendation as sent: the product is simulated and human-reviewed, and nothing is sent.
- Do not record against a dirty or inconsistent DB; reseed and use a fresh browser profile.
