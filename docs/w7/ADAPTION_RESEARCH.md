# W7 Adaption Research

**Workstream:** W7 - Adaption SDK, MCP, inference and training experiments
**Track:** OVO Hack 48 - Track 3 (Rescue the stalled deal)
**Prepared:** 2026-12-18 (build window day 1)
**Status:** Documentation research complete; live capability verification blocked on an `ADAPTION_API_KEY` in this session.

> Evidence labels follow `docs/PROJECT_STATE.md`: `VERIFIED` = read directly in official Adaption documentation during this session; `REPORTED` = founder-supplied or marketing copy, not independently confirmed; `OPEN` = not documented, do not guess; `ASSUMPTION` = working assumption recorded so it can be revisited.

---

## 1. Sources examined

Official Adaption documentation, fetched 2026-12-18:

| Area | Pages |
|---|---|
| Entry | `adaptionlabs.ai` homepage; `docs.adaptionlabs.ai` index |
| Getting started | `/introduction/getting-started/`, `/adaptive-data-quickstart/`, `/autoscientist-quickstart/` |
| Inference | `/inference-stacks/quickstart/`, `/inference-stacks/key-concepts/`, `/inference-stacks/generate-a-model-response/`, `/inference-stacks/models/`, API reference `/api/python/resources/responses/methods/create` |
| Adaptive Data | `/adaptive-data/overview/`, `/adaptive-data/invent-a-dataset/`, `/adaptive-data/expand-data/`, `/adaptive-data/configure-adaptive-data/`, `/adaptive-data/evaluate-dataset-quality/` |
| AutoScientist | `/autoscientist/overview/`, `/autoscientist/running-autoscientist/`, `/autoscientist/interpreting-results/`, `/autoscientist/supported-models/`, `/autoscientist/recommended-hyperparameters/`, `/autoscientist/data-augmentation/`, `/autoscientist/download-the-model/` |
| Tools | `/tools/mcp/`, `/tools/opencode/`, `/oauth/` |
| Runbooks / FAQ | `/resources/faq/`, `/runbooks/train-with-autoscientist/`, `/runbooks/autoscientist-app-walkthrough/` |
| API surface | `/api` (HTTP reference index) |

The docs site publishes a full sitemap; the pages above cover every capability named in the W7 assignment except Claude-plugin specifics (the Claude plugin page was listed but the MCP and OAuth pages describe the same hosted server and scopes, which is what matters for integration).

---

## 2. Platform map

Adaption is three products behind one account and one API host (`https://api.prod.adaptionlabs.ai/api/v1`):

1. **Adaptive Data** - optimizes, invents, expands and evaluates datasets.
2. **AutoScientist** - co-optimizes data and training recipe, trains a model, evaluates it, iterates, and lets you download the checkpoint.
3. **Inference (Responses API + Inference Stacks)** - OpenAI-compatible Responses API over hosted open models, with hosted tools (file search, web search, code execution), remote MCP, connectors, and saved "stacks".

Developer surfaces (`VERIFIED`): Python SDK (`pip install adaption`), HTTP API, hosted MCP server, and editor integrations (OpenCode, Cursor, Claude, ChatGPT/Codex, Hermes, Kilo Code).

---

## 3. Adaptive Data

### 3.1 Verified capabilities

| Capability | What the documentation establishes |
|---|---|
| Import (`VERIFIED`) | `datasets.create(source=...)` from local file, Hugging Face, Kaggle, Google Sheets, or a public S3/GCS object. Formats: CSV, JSON, JSONL, Parquet, PDF, DOCX, PPTX, XLSX, HTML, ZIP, TXT. |
| Invent (`VERIFIED`) | `datasets.invent(...)` generates a dataset from scratch with `dataset_prompt` (max 10,000 chars), optional `domains`/`subdomains` from `invent_domains()`, `rows`, `name`. No source dataset required. Output `instruction_dataset` (`enhanced_prompt`, `enhanced_completion`) or `preference_pairs` (`enhanced_prompt`, `chosen`, `rejected`). |
| Plan limits (`VERIFIED`) | Max `rows` per invent request: Free 5,000 / Builder 50,000 / Enterprise 500,000. Our plan tier is `OPEN`. |
| Adapt (`VERIFIED`) | `datasets.adapt(dataset_id, column_mapping=..., ...)` maps prompt/completion/context/chat/image, then generates adapted completions. |
| Recipes (`VERIFIED`) | `deduplication`, `prompt_rephrase`, `reasoning_traces` under `recipe_specification.recipes`. |
| Expand (`VERIFIED`) | `expand={similar_rows, domain_rows, general_rows}` inside an adapt run, or standalone `datasets.augment(...)`; `translate`, `localize` for language variants. Each Expand block costs **1 credit per 100 rows**, rounded up, capped at 100,000 rows per block. |
| Brand controls (`VERIFIED`) | `brand_controls={length, safety_categories, hallucination_mitigation, blueprint}`. Blueprint is a freeform system instruction applied to every generated completion. |
| Row limiting (`VERIFIED`) | `job_specification.max_rows` samples rows before adaptation; dedup happens after sampling so output can be smaller. |
| Cost estimate (`VERIFIED`) | `estimate=True` returns `estimated_credits_consumed` for adapt, invent, augment, translate, localize without launching a job. |
| Quality evaluation (`VERIFIED`) | After adaptation: `datasets.get_evaluation(dataset_id)` -> before/after scores (0-10), letter grades, improvement percent, percentile. Custom-rubric evals exist at `POST /datasets/{id}/custom-evals` (`VERIFIED` endpoint exists; rubric schema not yet read). |
| Export (`VERIFIED`) | `datasets.download(dataset_id, file_format=csv|json|jsonl|parquet)`; Parquet is a gzipped tar of shards. App-side export to Hugging Face, Kaggle, Google Sheets. |
| Combine (`VERIFIED`) | `datasets.combine` merges compatible datasets; `translation_join_id` is preserved through combine. |
| Retrieval index (`VERIFIED` endpoint exists) | `POST /datasets/{id}/retrieval-index` prepares a dataset for `file_search` at inference time. |
| Idempotency (`VERIFIED`) | `idempotency_key` on costly calls makes retries safe. |

### 3.2 Documented processing order (`VERIFIED`)

Map columns -> limit rows -> deduplicate -> expand languages -> rephrase prompts -> generate completions -> capture reasoning traces -> review safety. Credits are estimated from the row limit plus translated/localized rows; duplicates are not known in advance.

### 3.3 Marketing claims not treated as results

The homepage advertises "82% average improvement in data quality" and 242 languages. These are `REPORTED` marketing claims. The 242-language support is consistent with the SDK docs (`VERIFIED` as a documented capability), but the 82% figure is not an independently established result and must not be cited in our submission as evidence.

---

## 4. AutoScientist

### 4.1 Verified capabilities

| Capability | Documentation |
|---|---|
| Run creation (`VERIFIED`) | `client.autoscientist.create(dataset_id=..., ...)`. Optional: `max_iterations` (1-5), `target_win_rate` (>0.5, <=1), `model`, `training_method` (`instruction` = SFT, `alignment` = DPO), `alignment_dpo_fraction`, `hyperparams`, `augmentation_domain_rows`, `augmentation_general_rows`, `idempotency_key`, `column_mapping`, `warm_start`. |
| Research loop (`VERIFIED`) | Data optimization -> train (SFT or DPO; LoRA or full) -> evaluate against `target_win_rate` -> adjust hyperparameters -> repeat until target or `max_iterations`. |
| Inputs (`VERIFIED`) | An adapted dataset, or a raw prompt/completion dataset (`processing_mode="raw"`). |
| Minimum data (`VERIFIED`) | SFT: 1,000 effective rows. Alignment: 12,000 preference pairs. Gemma >=26B, Qwen >=35B, NVIDIA models: 10,000 rows. 20,000 rows is a recommended quality target, not a hard requirement. |
| Supported base models (`VERIFIED`) | Gemma 3 4B / Gemma 4 31B, gpt-oss 20B/120B, Llama 3.3 70B, Llama 4 Scout, Mistral 7B, Mixtral 8x7B, Nemotron 3 Nano/Super, Qwen 3.5 0.8B, Qwen 3.5 122B-A10B, Qwen 3.6 27B, Qwen 3.6 35B-A3B, plus multimodal variants. Runtime list is authoritative via `list_models()`. |
| Training limits (`VERIFIED`) | Per-model context (e.g. Qwen 3.5 0.8B: 131,072; Gemma 4 31B: 49,152 SFT), single valid batch size per model, `lora_r` 1-64, `lora_alpha` = 1x or 2x `lora_r`. |
| Hyperparameter recommendation (`VERIFIED`) | `autoscientist.recommend_hyperparams` proposes a full recipe before training; defaults should normally be kept. |
| Progress fields (`VERIFIED`) | `status` (`pending`/`running`/`succeeded`/`failed`/`cancelled`), `iterations_completed`, `max_iterations`, `best_win_rate`, `download_available`, `error`, `training_method`, `warm_start`. |
| Waiting (`VERIFIED`) | `wait_for_completion` backs off 10-60s, 4-hour default timeout. A timeout stops waiting, not training; call again with the same ID to resume. |
| Cancellation (`VERIFIED`) | `client.autoscientist.cancel(run.id)`; a cancel during an SFT->DPO handoff can return `409`, retry later. |
| Model ownership / export (`VERIFIED`) | `download` streams a tar archive of the best checkpoint (LoRA adapter files or full weights). Checkpoint is from the best iteration, not necessarily the last. |
| Training success signal (`VERIFIED`) | `best_win_rate` compares adapted vs. base model on evaluations derived from your own dataset. A `succeeded` run may have exhausted iterations without reaching the target. This is an **internal Adaption score**, not an independent benchmark. |
| Warm start (`VERIFIED`) | `warm_start` trains from your own Hugging Face checkpoint or LoRA adapter (requires `model`). |

### 4.2 Documented limits and open questions

- **Duration:** the training runbook says "Runtime is hours" (`VERIFIED` as a statement, no SLA). No per-model duration chart exists. `OPEN`.
- **Training cost:** no public per-run price or credit formula is documented. The app order summary separates augmentation, training costs, and `recommend_hyperparams` exists, but the MCP `create_autoscientist_run` has **no estimate mode** (`VERIFIED`). `OPEN` - must be read from the app before launch.
- **Hosted inference of trained checkpoints:** the app shows a "trained model ID" and the marketing copy says "yours to own, serve, and evolve", but the docs we read do not document calling a trained checkpoint through the Responses API. `OPEN`. Plan: treat download-and-serve-locally as the verified path; a hosted serving path must be confirmed with support before it becomes a dependency.
- **Concurrency:** a `429` means too many jobs in a short time (`VERIFIED` in MCP troubleshooting). Exact rate limits are not published. `OPEN`.

---

## 5. Inference - Responses API and Inference Stacks

### 5.1 Verified capabilities

| Capability | Documentation |
|---|---|
| API shape (`VERIFIED`) | `POST /api/v1/responses`, OpenAI-compatible Responses API; `client.responses.create(model=..., input=..., instructions=..., max_output_tokens=..., temperature=..., stream=..., store=..., previous_response_id=..., tools=..., tool_choice=..., metadata=...)`. |
| Hosted model list (`VERIFIED` from `/inference-stacks/models/`) | See the pricing table below. `client.models.list(type="hosted")` is authoritative at runtime. |
| Stacks (`VERIFIED`) | A stack = saved model + tools + datasets + memory setting; call with `model="stack:<slug>"`. Stacks are account-scoped, served only by the Responses API, and are created in the app, not the API. |
| Tools (`VERIFIED`) | Function tools (run in your code; the model returns a `function_call` item), remote MCP servers by URL, hosted `file_search`, `web_search`, `code_execution`, and app connectors (Slack, Linear, etc.). |
| file_search (`VERIFIED`) | Semantic search over authorized adapted datasets; the model decides queries; citations appear as `file_citation` annotations. Requires a ready retrieval index. |
| web_search (`VERIFIED`) | Public-web search with citations, `search_context_size`, domain filters, country hint. |
| code_execution (`VERIFIED`) | Sandboxed Python/JS/TS/Bash, no network, no credentials, common data packages only; files persist within a response under `/workspace`, or across responses with a `session_id`. |
| Conversation state (`VERIFIED`) | Stateless by default; `store=True` retains a response 30 days for `previous_response_id`. Adaption does not store by default, unlike OpenAI. |
| Streaming (`VERIFIED`) | `stream=True`; events include `response.output_text.delta`, tool-call events, `response.completed`, `error`. |
| Usage & cost (`VERIFIED`) | Response `usage`: `input_tokens`, `output_tokens`, `total_tokens`, details, and `cost` in US dollars when reported. |
| Errors (`VERIFIED` shapes) | `400` validation/plan-limit, `401` auth/scope, `422` no downloadable rows, `429` too many jobs, `502`/`503` upstream model failure. The SDK raises typed exceptions (`adaption.BadRequestError` shown). |
| Multimodal (`VERIFIED`) | Supported models accept `input_image` parts (public URL or base64 data URL). |

### 5.2 Hosted models and pricing (`VERIFIED`, credits per 1M tokens)

Prices are credits per 1M tokens (cached input in parentheses). 1 credit = $1 platform usage (`REPORTED` by the founder; consistent with the docs' credit framing).

| Model ID | Input | Output | Context | Modalities |
|---|---|---|---|---|
| `gemma-4-31b-it` | 0.09 (0.05) | 0.34 | 256,000 | text, image |
| `gemma-4-26b-a4b-it` | 0.077 (0.043) | 0.26 | 256,000 | text, image |
| `qwen4-35b-a3b` | 0.06 (0.003) | 0.36 | 1,048,576 | text, image |
| `qwen3.5-397b` | 0.55 (0.23) | 3.50 | 131,072 | text, image |
| `glm-5.2` | 1.40 (0.26) | 4.40 | 786,432 | text |
| `glm-5.3-flash` | 0.15 (0.03) | 0.50 | 1,048,576 | text, image |
| `deepseek-v4.1-flash-1017` | 0.30 (0.006) | 1.20 | 1,048,576 | text, image |
| `nemotron-SEA-LION-v4.8-120b-a12b` | 0.08 (0.016) | 0.45 | 262,144 | text |
| `qwen-SEA-LION-v5-397b-a17b-plus` | 0.55 (0.23) | 3.50 | 262,144 | text, image |

Cost example (`ASSUMPTION` token profile, see `CREDIT_BUDGET.md`): a four-role decision cycle on `qwen3.5-397b` at ~12k input + ~2.7k output tokens costs ~$0.016. On `gemma-4-31b-it`, ~$0.002.

### 5.3 Documented limitations relevant to us

- **No structured-output parameter is documented.** The Responses API reference lists no `response_format` / JSON-schema output mode (`VERIFIED` absence in the create reference). JSON discipline must come from `instructions`, function-tool schemas, or client-side validation. Our `LLMRequest.response_schema` is a harness-level concept and cannot be assumed to be enforceable server-side.
- **No documented rate limits or latency SLOs.** `OPEN`.
- **No documented deterministic seed.** `temperature=0` is available; exact determinism is not promised. `OPEN`/`ASSUMPTION`: treat outputs as stochastic and evaluate with repeats.
- **Stacks are not discoverable via API**; they must be pre-created in the app.
- **Background mode** is effectively unsupported (`background` accepts only `false` in the documented schema, `VERIFIED`).

---

## 6. MCP and developer integrations

| Item | Documentation |
|---|---|
| MCP server (`VERIFIED`) | Hosted, stateless, POST-only Streamable HTTP at `https://api.prod.adaptionlabs.ai/api/v1/mcp`. |
| MCP auth (`VERIFIED`) | OAuth 2.1 + PKCE (S256) with Client ID Metadata Documents, or `Authorization: Bearer <ADAPTION_API_KEY>`. No dynamic client registration. |
| MCP scopes (`VERIFIED`) | `adaption-mcp:read`, `adaption-mcp:write` (includes read). Tokens follow one organization; access tokens 1h, refresh tokens 30 days. |
| MCP tools (`VERIFIED`) | Datasets: `list_datasets`, `get_dataset`, `get_dataset_status`, `get_dataset_evaluation`, `get_dataset_export_links`, `import_dataset`, `run_dataset_adaptation`, `augment_dataset`, `translate_dataset`, `localize_dataset`, `combine_datasets`. Invent: `list_invent_domains`, `generate_dataset`. AutoScientist: `list_training_models`, `list_autoscientist_runs`, `get_autoscientist_run`, `recommend_autoscientist_hyperparameters`, `create_autoscientist_run`. |
| MCP credit guard (`VERIFIED`) | Estimate modes exist for adaptation, augmentation, translation, localization and generation; `create_autoscientist_run` has none. |
| OpenCode (`VERIFIED`) | Configure Adaption as an inference provider with `@opencode/ai/providers/openai-compatible/responses`, `env: ["ADAPTION_API_KEY"]`, `baseURL: https://api.prod.adaptionlabs.ai/api/v1`; model map keyed by model ID or `stack:<name>`. MCP can be added with `opencode mcp add adaption --global --url .../mcp`. |
| Python SDK (`VERIFIED`) | `pip install adaption`; sync `Adaption` and async `AsyncAdaption`; env `ADAPTION_API_KEY`; version-specific features called out (>=0.7.0 AutoScientist quickstart, >=0.9.0 download file shape, >=0.16.0 inference quickstart). Installed version in this workspace: `OPEN` (SDK not installed here). |
| Claude / Cursor / Codex plugins (`VERIFIED` exist) | Wrapper plugins around the same MCP server plus skills. Not needed for our product integration. |

---

## 7. Credits and platform economics

| Fact | Evidence |
|---|---|
| Credits do not expire; unused credits stay on the organization balance | `VERIFIED` (FAQ) |
| Credits per job are shown by `estimate=True` on dataset operations | `VERIFIED` |
| Expand/augment is 1 credit per 100 rows per block | `VERIFIED` |
| Hosted inference is priced per 1M tokens per the model table | `VERIFIED` |
| Training has no published estimate endpoint; app order summary shows it | `VERIFIED` absence + app walkthrough text |
| Account has ~1,500 credits | `REPORTED` - founder; current balance must be checked in the app |
| 1 credit = $1 | `REPORTED` - founder; consistent with docs pricing |

---

## 8. What is verified for our project vs. what is not

**Verified usable today (with a key):**
- Hosted inference through the Responses API for all four `LLMRole` calls.
- Structured-ish output via instructions plus our own schema validation.
- Usage/cost reporting per response.
- Dataset invent/adapt/expand/estimate/evaluate/download for synthetic creator-brand deal data.
- AutoScientist SFT/DPO with checkpoint download, status polling and cancellation.
- MCP tools for dataset and training management.

**Not verified / blocked:**
- Live authentication in this session (`ADAPTION_API_KEY` absent) - all live calls blocked.
- Current credit balance.
- Actual adaptation and training credit prices for our specific jobs.
- Hosted serving of AutoScientist checkpoints.
- Rate limits, latency distribution, and output determinism.

**Consequence:** the project proceeds with the mock provider and deterministic fallbacks; every Adaption-dependent path is optional at runtime. See `ADAPTION_INTEGRATION_PLAN.md` and `ADAPTION_RISK_REGISTER.md`.
