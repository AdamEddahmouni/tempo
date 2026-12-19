# data/adaption

W7-owned directory for public-safe Adaption provenance, job ledgers, and credit accounting
(see `docs/ADAPTION.md`, `docs/w7/FINAL_LIVE_QUALIFICATION_REPORT.md`, and
`docs/w7/E2_ADAPTIVE_DATA_PILOT_REPORT.md`).

| Path | Contents | Committed in W8-R3 release |
|---|---|---|
| `BUDGET_LOG.md` | Unified credit spend and balance trail across all Adaption phases | Yes |
| `JOBS.md` | Human-readable Adaptive Data job table (2 succeeded jobs, 4.0 credits, declined) | Yes |
| `manifests/e2.json` | Aggregate provenance & pre-registered gate manifest for the E2 Adaptive Data pilot | Yes |
| `e2/spend.jsonl` | Estimated vs actual credit spend ledger for E2 Adaptive Data jobs | Yes |
| `e2/balance_checks.jsonl` | Free estimate/balance probe trail before and after E2 jobs | Yes |
| `e2/raw/`, `e2/rejected/`, `e2/review_sheet.csv` | Raw/rejected generated rows (contain ungrounded or real-world entity mentions) | **No (intentionally withheld)** |
| `jobs.jsonl`, `usage.jsonl`, `downloads/` | Local runtime ledgers and raw downloads | **No (runtime only; sanitized W7 ledger is in `docs/w7/final_qualification_ledger_sanitized.jsonl`)** |

Rules: no API keys, no real contact data, no raw model prompts/completions, and no rejected rows
containing potentially real identities are tracked in the release branch.
