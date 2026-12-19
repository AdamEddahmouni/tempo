# W8 Startup, Configuration and Reproducible Demo Commands (W8-R3)

All commands run from a checkout of `wp/w8-release` (or `main` once frozen and merged). Local,
single-operator prototype only: there is no authentication, no multi-tenant isolation, and all
outbound communications are simulated (`real_outbound_actions: false`).

## 1. Install (once)

```powershell
cd backend; python -m venv .venv; .venv\Scripts\python -m pip install -e ".[dev]"; .venv\Scripts\python -m pip check; cd ..
```

```powershell
cd frontend; npm ci; cd ..
```

## 2. Inference modes and configuration

`TEMPO_INFERENCE_MODE` is the single authoritative switch deciding whether an external LLM provider
may be constructed (`backend/app/inference.py`). Presence of `ADAPTION_API_KEY` alone never enables
paid inference.

| `TEMPO_INFERENCE_MODE` | Behaviour | Provider constructed | Qualification status |
|---|---|---|---|
| `rules_only` *(default, also when unset)* | Deterministic engine only; decisions display a calm `"Rules only"` info disclosure. Zero network calls, `\$0.00` spend, no API key required. | None | **Default & primary runtime mode** (qualified at `884dfa8`; re-qualified on public splits at W8-R4 `7d0825d`). |
| `mock` | Offline test-double mode exercising model code paths with W0's `MockLLMProvider`. Explicitly tagged `is_mock: true`; refused by `arena` exporter. | W0 mock | Offline plumbing & failure-path testing only. |
| `model_assisted` | Constructs `AdaptionClient` (`gemma-4-31b-it` across `extract_claims`, `diagnose`, `propose_actions` with deterministic policy/ranking enforcement) when `ADI_LLM_PROVIDER=adaption` and `ADAPTION_API_KEY` are set; degrades safely to deterministic rules on timeout/429/validation rejection. | Adaption (`backend/app/providers/adaption.py`) | **Optional mode, qualified at `884dfa8` only** (W7 Stages A–C PASS, `2e09dac`; modest gains over `rules_only`; subject to live API latency/429 fallback). **Not requalified on the integrated W11 engine `7d0825d`.** |

| Variable | Default | Meaning |
|---|---|---|
| `TEMPO_INFERENCE_MODE` | `rules_only` | Authoritative mode gate (`rules_only` \| `mock` \| `model_assisted`). |
| `ADI_ENGINE` | `integrated` | `integrated` = real W1+W2 engine; `double` = W5 contract test double. Keep `integrated`. |
| `ADI_LLM_PROVIDER` | `mock` | Must be `adaption` when `TEMPO_INFERENCE_MODE=model_assisted`. |
| `ADAPTION_API_KEY` | unset | Never commit or log. Read only when `TEMPO_INFERENCE_MODE=model_assisted`. |
| `ADAPTION_TIMEOUT_S` / `ADAPTION_MAX_RETRIES` | `60` / `2` | Bounded in `model_assisted` mode (`(0, 120]` s, `[0, 3]` retries). |
| `ADAPTION_MODEL_*` | `gemma-4-31b-it` (`extract`, `diagnose`, `propose`), `gemma-4-26b-a4b-it` (`explain`, unused) | Qualified W7 role defaults (`docs/w7/FINAL_LIVE_QUALIFICATION_REPORT.md`). |
| `ADI_DB_PATH` | `backend/adi.db` | SQLite WAL file (git-ignored), resolved relative to **repository root**. |
| `ADI_REANALYZE_ON_EVENT` | `true` | Re-runs state reconstruction & decision diff when an event is posted. |
| `ADI_ENABLE_DEMO_RESET` | `false` | Enables destructive demo reset routes when `true`. |

## 3. Reproducible showcase demo (`rules_only`, `\$0.00`, public W3 data)

Seed the 6 public showcase deals (`deal_show_003`'s `$6,600` finance revision email is held back for live replay):

```powershell
cd backend; .venv\Scripts\python scripts\w8_showcase.py seed --db demo.db
```

Inspect the held-back revision payload from static seeds (**do not pass `--db`** to `held`):

```powershell
cd backend; .venv\Scripts\python scripts\w8_showcase.py held
```

Start FastAPI (`ADI_DB_PATH` resolves against the **repository root**, whereas `--db` above resolved against `backend\`):

```powershell
cd backend; $env:ADI_DB_PATH="backend/demo.db"; $env:TEMPO_INFERENCE_MODE="rules_only"; .venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Start the W6-V2 React workspace connected to FastAPI in a second terminal:

```powershell
cd frontend; npm run dev:live
```

`dev:live` sets `VITE_DATA_SOURCE=http`, proxies `/api` to `http://127.0.0.1:8000`, and enforces port `5173` (`strictPort`). Override the proxy target with `$env:VITE_API_PROXY_TARGET="http://127.0.0.1:<port>"` if port `8000` is busy.

Open `http://localhost:5173/` and confirm the top-right status pill displays **`Live API`**:

1. **Operations -> Tessa Morales with Stridewell Apparel (`deal_show_003`):** Inspect verbatim timeline quotes, brand vs. creator term positions (`Value: $4,200`), and the **Policies** panel (hard safeguards vs. agency preferences).
2. **Decision -> Run a decision:** Inspect ranked rescue options, policy-blocked `Accept the terms`, creator-consent guard on `Approve`, and the calm `"Rules only"` deterministic disclosure.
3. **Deal -> Record a simulated message:** Paste the held-back Stridewell finance email (`$6,600 total... Ridgeway Running carved out`). Confirm the factual diff (`4` fact changes, `1` blocker change), stale-decision lock (`"New information arrived"`), updated recommendation, and `Current value: $6,600 (initial offer $4,200)` on Deal 003 plus `$6,600 (initial $4,200)` on Operations.
4. **Deal 004 -> Decision -> Reject (`Too passive`):** Confirm formatted `Fee breakdown` (`Base fee: $3,200 · Organic usage: $0 · Paid media: $400`) and bounded weight shift `weights_v1 -> weights_v2` in **Intelligence Lab**.
5. **Deal 005 (`Aiden Morales with Harbor Goods`):** Run a decision to observe `insufficient_evidence` abstention (`"No blocker is invented"`).
6. **Policies -> Save `Revision rounds cap` (`1`) -> Re-run the decision:** Confirm policy staleness lock and new decision under `policies_v1+<fingerprint>`.

## 4. Verification Suites

```powershell
# Backend lint + 745 passing tests (14 opt-in sealed held-out skips)
cd backend
$env:TEMPO_INFERENCE_MODE="rules_only"
.venv\Scripts\python -m ruff check app tests scripts
.venv\Scripts\python -m pytest
cd ..
```

```powershell
# Frontend typecheck, 85 passing Vitest tests (7 files), and production bundle build
cd frontend
npm run typecheck
npm test
npm run build
cd ..
```

## 5. Public Synthetic Evaluation (`\$0.00`, `rules_only`)

```powershell
cd backend
$env:TEMPO_INFERENCE_MODE="rules_only"
.venv\Scripts\python -m app.eval.cli run --dataset showcase --data-root ..\data\eval\seeds --methods rules_only,tempo_adaptive --engine-driver app.integration.eval_driver:build_driver --out-root ..\data\eval\generated\w4\runs --run-id showcase_rules_vs_tempo
.venv\Scripts\python -m app.eval.cli run --dataset dev --data-root ..\data\eval\seeds --methods rules_only,tempo_adaptive --engine-driver app.integration.eval_driver:build_driver --out-root ..\data\eval\generated\w4\runs --run-id dev_rules_vs_tempo
```

Always pass `--data-root ..\data\eval\seeds`. Public development results, W7 Stages A–C live
model-assisted results, and W4 single blind held-out results (`0ef343e`) are documented with full
denominators and caveats in [`docs/EVALUATION.md`](../EVALUATION.md). Never set
`W4_QUALIFICATION_RUN=1` or rerun private held-out evaluation.
