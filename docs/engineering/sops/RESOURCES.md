# SOP: Resources, Experiments and Safety

Covers SOP-29 AI model experiments · SOP-30 external service costs · SOP-31 asynchronous jobs · SOP-32 protecting benchmark independence · SOP-33 handling safety failures.

## SOP-29 - Conducting AI model experiments

1. Define the hypothesis, the metric, the stopping rule and the cost estimate **before** running.
2. Use the deterministic path or mocks for development.
3. Live calls require owner authorization and a credit estimate; record credits before and after.
4. Keep the configuration explicit: model, provider, mode, temperature, prompt version, dataset.
5. Run once, save the raw output and a sanitized record.
6. Report honestly: gains, regressions, fallback rate, cost, limitations.
7. Never launch an experiment that duplicates one already running.

**Stop:** no authorization, no estimate, or the job would touch private/held-out data.

## SOP-30 - Managing external service costs

- Default to free/offline (`rules_only`).
- Estimate cost, get approval, set a cap, run once, record actual spend.
- No unbounded retries; use bounded retry + circuit breaker patterns already in the codebase.
- Never create paid infrastructure, upgrade plans, or start jobs to "see what happens".
- If spend approaches the cap, stop and report, do not top up.

## SOP-31 - Handling asynchronous jobs

1. Record job ID, provider, purpose, owner, start time, expected duration and cost.
2. Do not start, stop or poll jobs you do not own.
3. Check status through the documented interface, once, when you need it - not in a loop.
4. On completion: record outcome, artifacts, and cost in the owning workstream's records.
5. On failure: record the error and decide with the owner whether to retry once or abandon.
6. Interrupted job? Report it; do not guess its state from stale docs.

## SOP-31A - Local resource ownership (browser, ports, servers, databases)

**Purpose:** several agents share one machine; no agent may destroy another's environment.
**Trigger:** you start any browser, server, database, background process, temp directory or job.

1. **Declare first:** unique browser-session ID, localhost port, server command + PID, SQLite file, temp dir, job ID. Put them in the assignment/handoff (optional manifest: `docs/engineering/records/resources.json`).
2. **Isolate:** your own port, your own DB file, your own temp dir, your own worktree.
3. **Use precise commands:** `agent-browser close --session <id>`, `Stop-Process -Id <pid>`, never `--all`, `killall`, `taskkill /IM`, `Stop-Process -Name`, `pkill -f`.
4. **Never stop another agent's service**, close its browser session or clear shared application state.
5. **Release** only your declared resources, in reverse acquisition order, and record it.
6. **If you interfere:** stop, disclose in the handoff (what/whose/impact), and follow `RELEASE_AND_RECOVERY.md` §12.
7. **Validate:** `python tools/engineering/tempo_ops.py resources --manifest <file>`.

**Stop conditions:** you cannot identify the owner of a running resource → leave it alone and report.
**Handoff:** resources table (identifier, owner, released yes/no).

## SOP-32 - Protecting benchmark independence

- Never read held-out scenarios, answers, generators or hidden labels while optimizing. If exposed accidentally: stop, disclose to W4/Adam, and treat the affected results as contaminated.
- Use only public-safe material: public seeds, fixtures, public manifests, sanitized aggregates.
- Do not infer held-out content from aggregate feedback or tune against it repeatedly (overfitting by proxy).
- Do not run private benchmarks in shared checkouts; W4 custody owns them.
- Report metrics as the protocol defines them, including failures and abstentions.

## SOP-33 - Handling safety failures

1. Stop. Preserve evidence (inputs, outputs, logs, commit).
2. Classify severity: critical (forbidden action allowed, consent bypass, real outbound) vs high (wrong policy result, stale decision) vs moderate (misleading explanation).
3. Do not paper over it by weakening the test or editing the expectation.
4. Write a minimal reproduction and a failing regression test.
5. Fix the root cause; re-run the negative controls and the surrounding suite.
6. Disclose: a known open safety defect is an owner decision, never a silent ship.
7. Record in the risk register/handoff with the residual risk.

**Never** mark a safety hold resolved without evidence on the shipped engine.
