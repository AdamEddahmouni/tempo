# W7 Async Job Plan

**Workstream:** W7 | **Scope:** long-running Adaption operations (dataset generation/adaptation/expansion, AutoScientist training, quality evaluation, batch inference)
**Principle:** a job is a tracked entity, not something an agent session waits on.

---

## 1. Job types and their APIs

| Job type | Create | Status | Cancel | Estimate |
|---|---|---|---|---|
| Dataset import | `datasets.create` | `datasets.get_status` | not documented (`OPEN`) | free/known |
| Invent dataset | `datasets.invent` | `datasets.get` (`running`/`succeeded`/`failed`) | not documented (`OPEN`) | `estimate=True` |
| Adapt dataset | `datasets.adapt` | `datasets.get_status` + `wait_for_completion` | not documented (`OPEN`) | `estimate=True` |
| Augment / translate / localize | `datasets.augment/translate/localize` | new dataset's status | not documented (`OPEN`) | `estimate=True` |
| Quality evaluation | automatic after adapt | `datasets.get_evaluation` (`pending`/`running`/`succeeded`/`failed`/`skipped`) | not documented | `OPEN` |
| AutoScientist training | `autoscientist.create` | `autoscientist.get` (`pending`/`running`/`succeeded`/`failed`/`cancelled`, `iterations_completed`, `best_win_rate`) | `autoscientist.cancel` (409 during SFT->DPO handoff; retry) | none via API/MCP |
| Model download | `autoscientist.download` | streaming response | n/a | free/local |
| Hosted inference call | `responses.create` | synchronous response (not a job) | n/a | n/a |

Documented timeout helpers: dataset `wait_for_completion` (backoff 2-30s, 1h default), training `wait_for_completion` (backoff 10-60s, 4h default). **A timeout stops waiting, not the job** (`VERIFIED`). Long jobs are therefore resumed by ID, never restarted.

---

## 2. Job registry

Location: `data/adaption/jobs.jsonl` (append-only, one JSON object per event) plus a derived `data/adaption/JOBS.md` table for humans. `data/adaption/**` is W7-owned; the registry files are git-ignored except the Markdown summary and manifests.

Event schema:

```json
{
  "ts": "2026-12-18T21:00:00-05:00",
  "job_id": "autoscientist_run_abc123",
  "job_type": "autoscientist_training",
  "experiment_id": "E3",
  "phase": "D",
  "provider": "adaption",
  "status": "running",
  "started_at": "2026-12-18T20:40:00-05:00",
  "estimated_duration": "hours",
  "estimated_credits": 250,
  "actual_credits": null,
  "expected_outputs": ["best-checkpoint.tgz", "run-metrics.json"],
  "dataset_id": "dataset_abc123",
  "model": "Qwen/Qwen3.5-4B",
  "poll_after": "2026-12-18T21:05:00-05:00",
  "cancel_cmd": "python -m app.cli adaption cancel autoscientist_run_abc123",
  "error": null,
  "note": "idempotency_key=e3-qwen4b-v1"
}
```

Required fields for every job event: `ts`, `job_id`, `job_type`, `experiment_id`, `status`, `started_at`, `estimated_credits`, `expected_outputs`, `cancel_cmd`, `error`.

Derived summary (`JOBS.md`) columns: job ID, type, experiment, started, status, last poll, estimate, actual, ETA/next action, cancel path.

---

## 3. State machine

```
planned -> submitted -> queued -> running -> (succeeded | failed | cancelled | timed_out_waiting)
timed_out_waiting -> running      (resume polling by ID)
failed -> retried (new idempotency key) | abandoned
succeeded -> downloaded -> evaluated -> archived
```

Rules:
- `timed_out_waiting` is a *client* state only; the remote job keeps running and must be resumed or cancelled.
- `succeeded` for AutoScientist only means the loop ended; `best_win_rate` must still be compared with the target (`VERIFIED` caveat).
- No job is marked `archived` until its outputs are downloaded and its actual cost recorded (or marked unknown with a reason).

---

## 4. Polling policy

- Backoff: 5s, 10s, 20s, 30s for datasets; 30-60s for training. Max 3 consecutive polls inside one tool call.
- Each poll updates the registry with status, progress fields, and `poll_after`.
- Scheduling across a session: use a scheduled task or the next work block; never sleep in the session while waiting.
- Give up (not cancel) after: dataset 1h without status change, training 4h without iteration change. Then escalate to Adam with the job ID, last status, and cancel command.

---

## 5. Credit accounting

Before submit: `estimated_credits` from `estimate=True` or the app summary is recorded and checked against the phase cap (`CREDIT_BUDGET.md`).
On completion: `actual_credits` from the app balance delta or the response `cost`; if unknown, record `unknown` and the observed balance before/after.
On failure: record whether credits were consumed (partial rows can still be charged - a failed adapted dataset can be downloaded with partial rows, `VERIFIED`).

---

## 6. Cancellation and recovery matrix

| Situation | Action |
|---|---|
| Experiment no longer needed | `autoscientist.cancel(run_id)`; for dataset jobs, check the app (API cancel not documented) |
| Cancel returns 409 (DPO handoff) | Wait for the next iteration, retry |
| Agent session ends | Registry has status + `cancel_cmd`; another session resumes |
| Key unavailable mid-job | Job continues server-side; registry notes it; resume when a key is available |
| Job fails | Read `error`; adjust input; retry with a new idempotency key or abandon |
| Credit cap about to be exceeded | Cancel immediately; log; ask Adam |
| Stale job (> 24h unknown) | Mark `unknown`, list in handoff, do not silently retry |

---

## 7. Non-blocking rules for agents

1. Never call `wait_for_completion` without a short timeout inside a session that has other work; prefer manual polling with the registry.
2. After submitting a job, update the registry and continue the next deliverable.
3. The job's outputs are consumed only after a `succeeded` status and a download.
4. Any session that hands off must leave: job ID, status, next poll time, cancel command, and expected outputs.

---

## 8. CLI sketch (W7-owned implementation target)

```
python -m app.cli adaption submit   --experiment E3 --config data/adaption/experiments/e3.json
python -m app.cli adaption status   --job <job_id>
python -m app.cli adaption poll     --all --once
python -m app.cli adaption cancel   --job <job_id>
python -m app.cli adaption ledger   --phase D
```

The CLI reads the registry, never prints the API key, and refuses to submit a job whose estimated credits exceed its experiment cap unless `--authorized-by` is recorded.
