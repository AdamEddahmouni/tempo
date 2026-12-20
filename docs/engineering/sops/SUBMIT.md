# SOP: Submit

Covers SOP-34 preparing demonstration evidence · SOP-35 preparing public-safe publication · SOP-36 final competition submission readiness.

## SOP-34 - Preparing demonstration evidence

1. Use the frozen/latest release candidate and the real running app, not mockups (mockups only if clearly labeled).
2. Prepare a short script: problem → working tool → evidence → adaptation → limitation.
3. Seed the demo data and capture:
   ```powershell
   cd backend
   .\.venv\Scripts\python.exe scripts\w8_showcase.py seed --db demo.db
   $env:ADI_DB_PATH = "backend/demo.db"
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
   # frontend: npm run dev:live -> http://localhost:5173
   ```
4. Record the exact candidate SHA and date with every capture.
5. Keep raw captures and the final edit; preserve provenance.
6. Show a limitation honestly; judges reward accuracy.

## SOP-35 - Preparing public-safe publication

1. Scan for secrets, personal data, private paths, held-out excerpts, and unintentional internal-only files:
   ```powershell
   python tools/engineering/tempo_ops.py docs-check
   ```
2. Confirm the publish set: source, contracts, public data, docs, arena artefact.
3. Confirm licensing/ownership statements: proprietary retained; organizer evaluation permission; judge evaluation grant; organizer confirmed no additional repository licensing requirement (2026-12-19). No open-source license is adopted without Adam's authorization.
4. Confirm the arena artefact is generated from the frozen engine and validates.
5. Get the owner's publication authorization; W15 publishes.
6. Verify the public tree matches the intended candidate (no extra branches, no secrets, no private data).

**Stop:** any secret, private data, unlicensed third-party content, or missing owner authorization.

## SOP-36 - Final competition submission readiness

Checklist (owner-facing):

- [ ] Release candidate frozen and verified; GO/NO-GO recorded.
- [ ] Safety holds either resolved or accepted in writing by Adam.
- [ ] Model-assisted claims qualified or excluded.
- [ ] README / PROJECT_STATE / SUBMISSION / DISCLOSURES consistent with the frozen facts.
- [ ] `arena/answers.json` regenerated at the frozen engine and validated.
- [ ] Demo video captured (2–3 minutes) with the required story.
- [ ] Devpost fields complete; Spotlight evidence real and timestamped.
- [ ] Repository pushed (W15) and public state verified.
- [ ] Submission order respected: Devpost first, then the OVO Portal.
- [ ] Deadline buffer: submit before the hard lock (Sun 07:00 EST), internal target earlier.
- [ ] Confirmation artifacts (submission IDs, screenshots) saved.

**Final rule:** a public repository is not a submitted project. Only a confirmed submission is.
