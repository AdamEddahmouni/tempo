# W7 / W4 Unified Adaption Budget Log

Account starting pool: `~1,500` credits (`REPORTED` at activation; `1 credit = $1.00` platform usage).
Hard reserve floor: **`500.0` credits** (preserved throughout every phase; final verified balance **`1,495.530780` credits**).

| Date (UTC) | Phase / campaign | Branch / commit | Cap (credits) | Reported / billed spend | Worst-case bound (incl. unknown failures) | Verified balance after | Status |
|---|---|---|---:|---:|---:|---:|---|
| 2026-12-18 | W7 Phase A + B + B2 initial adapter & smoke verification (`112` calls) | `wp/w7-adaption` | 45.0 | `$0.044588` | `$0.045530` (`~0.07752` delta vs nominal 1,500) | `1,499.922480` | PASS |
| 2026-12-18..19 | W7 Phase 4B recovery & E1/E1b qualification development probes | `wp/w7-qual @ 6b162d1` | 10.0 | `~0.201284` credits (balance delta) | `0.201284` credits | `1,499.721196` | PASS |
| 2026-12-19 | W7 Phase 5A — E2 Adaptive Data pilot (`adapt_with_expand` + `invent`, 60 rows generated, 0 accepted, no training) | `wp/w7-adaptive-data @ b3cc89b` | 25.0 | `4.000000` credits | `4.000000` credits | `1,495.721196` | PASS (corpus DECLINED) |
| 2026-12-19 | W7 Final integrated live qualification Stages A, B, C on `884dfa8` (`720` ledger rows: `693` success, `27` HTTP-429) | `wp/w7-final-qual @ 2e09dac` | 10.0 | `$0.159353` (`0.159701` balance delta) | `$0.180349` (`+$0.020996` unknown-cost 429 bound) | `1,495.561495` | PASS (Stages A–C PASS) |
| 2026-12-19 | W4 Single blind held-out qualification on `884dfa8` (`127` ledger rows: `115` success, `12` errors across `tempo_model_assisted` + `llm_single_prompt_live`) | `wp/w4-heldout-qual @ 0ef343e` | 10.0 | `$0.030655` (`0.030715` balance delta) | `$0.042533` (`+$0.011877` unknown-cost error bound) | `1,495.530780` | PASS |

## Summary reconciliation

- **Total platform balance consumed across entire hackathon (assuming exact `1,500.000000` opening grant):** `4.469220` credits (`0.298%` of pool).
  - `4.000000` credits: W7 E2 Adaptive Data pilot (2 dataset jobs; corpus declined; zero training).
  - `0.469220` credits (`~$0.47`): All live hosted inference across W7 development probes, W7 final integrated qualification Stages A–C (`0.159701` credits), and W4 single blind held-out qualification (`0.030715` credits).
- **Remaining verified balance:** **`1,495.530780` credits** (`995.530780` credits above the `500.0`-credit reserve floor).
- **Guardrails honored:** No AutoScientist training launched, no `qwen` models called in final or held-out qualification (`gemma-4-31b-it` only), no W4 held-out data uploaded to Adaptive Data, and zero additional paid calls permitted during W8-R3 release consolidation.
