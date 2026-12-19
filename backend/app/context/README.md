# W1 core intelligence engine

Packages: `app/context` (ingestion, verification, reconstruction), `app/diagnosis`
(blocker diagnosis and abstention), `app/pipeline.py` (`DealIntelligenceEngine`).
Tests: `tests/engine`.

## Flow

```
DealBundle --rules--> ClaimDraft --verify--> ledger (authority, revisions) --> DealState
             (+ optional LLM drafts, which are hypotheses)                         |
                                                   rules over StateView --> DiagnosisResult
                       W2 DecisionStages (injected): propose -> validate -> rank --> Decision
```

- **Untrusted text.** `text.parse_event_text` splits each body into authored, quoted
  history and injection spans, and caps it at 20k characters. Quotes from injection or
  forwarded history never support a business claim. An instruction found in the text
  becomes `security.embedded_instruction` plus an entry in unknowns, never an action.
- **Evidence.** `verify.EvidenceVerifier` checks that the event exists, that it falls
  within the horizon, that the quote is in the event, that the quote is not quarantined,
  and that the quote supports the value. A quote merely existing is not support.
  - LLM claims that fail any check are dropped.
  - Unsupported rule claims are kept as `inferred` with confidence ≤0.45.
- **Authority.** Each claim is checked for authority based on its fact class, its
  source subrole and its modality (`authority.assess_authority`). The authority label is
  `"<level>|<subrole>|<channel>: reason"`.
- **History.** Revisions close older claims (`valid_to`, `superseded_by`) and never
  delete them. Some revisions never close a claim:
  - a proposal or unsigned draft does not replace an agreed term;
  - hearsay does not replace a direct statement;
  - one brand subrole does not replace another;
  - brand text never touches `creator_preference.*`, which comes from the record.
- **Conflicts.** A disagreement between brand and talent is kept as an unresolved
  conflict. An intra-brand contradiction is resolved by authority when possible.
- **Diagnosis.** Hypotheses come from evidence-cited rules and carry causal roles:
  root, interacting root, symptom, secondary, contributing or terminal.
  - Silence is only a symptom.
  - The engine abstains when it finds an unexplained pause, unexplained silence,
    hearsay only, or nothing above threshold.
  - A dated commitment with no roots is reported as a healthy wait.
  - LLM hypotheses are capped at 0.45 and never become primary on their own.
- **Determinism.** Event times decide the horizon (no wall clock is used).
  `state_hash` is a SHA-256 hash of canonical JSON.
- **Contracts.** `context/compat.py` detects W0's refinements at runtime. With legacy
  contracts, modality, party and role tags fall back to `note` and `rule_signals`.
- **Leakage.** `deal.status` and `deal.terms.*.status` are never read. `deal.stage` is
  only copied into `DealState.stage`.

## Integration

```python
from app.context import DirectoryBundleSource, InMemoryBundleSource
from app.pipeline import DealIntelligencePipeline

engine = DealIntelligencePipeline(source, llm=client_or_None, stages=w2_stages)
engine.reconstruct_state(deal_id)
engine.diagnose(state)  # no W2 needed
engine.decide(deal_id, DecisionOptions(use_llm=False))  # needs W2 stages
engine.reevaluate(deal_id, new_event)  # -> DecisionDiff
```

Without injected stages, `decide` and `propose_actions` raise `DecisionStagesUnavailable`
instead of inventing actions. `tests/engine/doubles.py` holds a labelled test double
that is not W2.

`python -m tests.engine.dev_corpus_report [-v]` compares diagnoses with W3 dev and
showcase ground truth. Set `ADI_W3_SEEDS` to point it at the corpus. This is an
internal synthetic check and not an Arena metric.
