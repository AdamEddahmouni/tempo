# SOP: Release

Covers SOP-26 release candidate verification · SOP-27 updating historical documentation · SOP-28 maintaining current project state.

## SOP-26 - Release candidate verification

**Authority:** W8 verifies; Adam decides; W15 publishes.

1. Pin the candidate SHA (a commit, not a branch tip) and the engine freeze SHA.
2. Confirm the integration branch contains all intended workstreams and no unintended ones:
   ```powershell
   git log --oneline <last-release>..<candidate>
   ```
3. Regenerate generated artifacts at the frozen commit and confirm zero drift (contracts, arena artefact).
4. Run the full applicable verification on the candidate: backend suite + lint, frontend typecheck/test/build, live API smoke, privacy/secret scan, docs link check.
5. Reconcile claims: every README/release statement matches measured evidence; label stale or not-requalified claims.
6. Confirm licensing/ownership statements match owner decisions.
7. Record: candidate SHA, freeze SHA, commands, results, failures, holds, environ versions, date.
8. Produce the release report in `docs/w8/`.

**Stop conditions:** any failing gate, unresolved safety hold without written owner acceptance, unlabeled model-assisted claim, dirty candidate, or missing evidence.
**Handoff:** release report + explicit GO / NO-GO recommendation. Only Adam makes the final call.

## SOP-27 - Updating historical documentation

1. Never rewrite history. Historical reports stay as they were.
2. If a figure is later found wrong, add a reconciliation note to the *current* document and a dated addendum to the historical one (if its owner authorizes).
3. Mark superseded documents through the documentation map, not by deletion.
4. Keep current-state facts in `PROJECT_STATE.md` and release reports.

**Verification:** links from current docs to historical docs still resolve.

## SOP-28 - Maintaining current project state

`docs/PROJECT_STATE.md` is the authoritative current snapshot and is owned by the release lane, not by every agent.

1. Update only with facts approved by the owner of the document.
2. Record: date, source commit, evidence label (`VERIFIED`/`REPORTED`/`OPEN`).
3. Remove or archive superseded entries rather than letting the file become a diary.
4. Cross-check the release report, README claims and workstream records.
5. Run `tempo_ops.py docs-check` afterwards.

If you are not the owner: propose the change in your own `docs/w<N>/` record with the exact diff.
