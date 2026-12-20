# Release Acceptance Recommendation

Candidate: `<sha>` · Engine freeze: `<sha>` · Date: YYYY-MM-DD
Prepared by: <release engineer> · Decision owner: Adam

## 1. Provenance
| Item | Value | Evidence |
|---|---|---|
| Integration branch | `wp/w8-release` | |
| Candidate commit | `<sha>` | `git rev-parse` |
| Engine freeze commit | `<sha>` | |
| Generated contracts | `<hash/drift>` | `export_schemas.py` |
| Arena artefact | `<hash>` | `arena/README.md` |
| Environment | <python/node versions> | |

## 2. Gate results
| Gate | Result | Command / source | Notes |
|---|---|---|---|
| Backend suite | | | |
| Backend lint | | | |
| Frontend typecheck/test/build | | | |
| Live API smoke | | | |
| Public evaluation claims reconciled | | | |
| Held-out safety status | | | |
| Privacy/secret scan | | | |
| Docs link check | | | |
| Submission fields | | | |

## 3. Open holds and residual risks
| Risk | Severity | Owner choice (resolve / accept) | Evidence |
|---|---|---|---|
| <...> | | | |

## 4. Claims reconciliation
| Public claim | Evidence | Status (current / stale / not requalified) |
|---|---|---|
| <...> | | |

## 5. Recommendation
**<GO | GO WITH DECLARED RESIDUAL RISK | NO-GO>** - <one paragraph of reasoning.>

## 6. Owner decision
<Accepted / rejected / deferred, by Adam, date, with conditions.>

*Only the owner may accept residual risk. Only W15 publishes.*
