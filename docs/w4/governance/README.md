# W4 Fresh-Blind Governance Records

These are new, separate records about the Tempo W4 fresh-blind qualification
run `w4fb_qual_a00af81`. They do not modify the original corpus, protocol,
predictions, prediction freeze or `not_qualified` verdict.

| File | Purpose |
|---|---|
| [`FRESH_BLIND_QUALIFICATION_REPORT.md`](FRESH_BLIND_QUALIFICATION_REPORT.md) | Sanitized public qualification report: authorization, custody exception, G3 and G7 discrepancies, all gate outcomes, candidate-versus-baseline comparisons, limitations, permitted claims, and the re-run versus independent-qualification distinction |
| [`QUALIFICATION_GOVERNANCE_RECORD.md`](QUALIFICATION_GOVERNANCE_RECORD.md) | Append-only governance ledger with immutable numbered entries |
| [`PROTOCOL_CORRECTIONS_PROPOSAL.md`](PROTOCOL_CORRECTIONS_PROPOSAL.md) | Prospective corrections for a future protocol version; not applied to v1 |
| [`REMEDIATION_HANDOFF.md`](REMEDIATION_HANDOFF.md) | Aggregate failure categories only, with no private case material |

## Preservation

- Dataset: `adi_heldout_w4_fresh_blind_v1`,
  `7c3963a1af79e6bc927781fd5d5bb865a0af2879c12753b8680f2943bfd16530`
- Protocol: `w4_fresh_blind_protocol_v1`,
  `434d5abb50b8e94188ac7ac5ce5e3399af9cfff3739222bc6916e13fe9be639d`
- Prediction freeze:
  `2da316b320a0cf93570e5c9e430c4f86abe5030c9835db4ff002decf67fd690d`
- Predictions:
  `3f276c22ca525e5d7fd800053dfa351cf63df0be112b9119209958e04d74288b`
- Verdict: `not_qualified`

No private case identifier, family identifier, case text, truth label,
example or case-level prediction appears in these files.

## Change control

The governance record is append-only: entries are never edited or deleted;
corrections are appended as new entries that cite the earlier entry. No
additional qualification run, engine change, private-data disclosure or paid
inference was performed or authorized in producing these records.
