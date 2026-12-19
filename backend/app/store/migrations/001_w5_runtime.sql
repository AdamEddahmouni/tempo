-- W5 additive runtime tables (schema_version stays 1).
--
-- W0's canonical schema owns the 16 core tables.  These tables add the
-- provenance and safety records W5 is responsible for without changing any
-- W0-owned table or contract:
--
--   state_revisions  immutable snapshots of a reconstructed DealState
--   decision_diffs   persisted DecisionDiff provenance between two decisions
--   idempotency_keys replay protection for event and feedback mutations
--
-- All statements are idempotent so an interrupted initialization is safe to
-- re-run.  This migration never drops or rewrites existing data.

CREATE TABLE IF NOT EXISTS state_revisions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    deal_id     TEXT NOT NULL REFERENCES deals(id) ON DELETE CASCADE,
    revision_no INTEGER NOT NULL CHECK (revision_no >= 1),
    state_hash  TEXT NOT NULL,
    state_json  TEXT NOT NULL,
    trigger     TEXT NOT NULL,
    event_id    TEXT REFERENCES events(id),
    decision_id TEXT REFERENCES decisions(id),
    created_at  TEXT NOT NULL,
    UNIQUE (deal_id, revision_no)
);

CREATE INDEX IF NOT EXISTS idx_state_revisions_deal
    ON state_revisions (deal_id, revision_no);
CREATE INDEX IF NOT EXISTS idx_state_revisions_hash
    ON state_revisions (deal_id, state_hash);

CREATE TABLE IF NOT EXISTS decision_diffs (
    id                     INTEGER PRIMARY KEY AUTOINCREMENT,
    deal_id                TEXT NOT NULL REFERENCES deals(id) ON DELETE CASCADE,
    previous_decision_id   TEXT NOT NULL REFERENCES decisions(id),
    new_decision_id        TEXT NOT NULL UNIQUE REFERENCES decisions(id),
    change_kind            TEXT,
    state_hash_before      TEXT,
    state_hash_after       TEXT,
    weights_version_before TEXT,
    weights_version_after  TEXT,
    diff_json              TEXT NOT NULL,
    created_at             TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_decision_diffs_deal
    ON decision_diffs (deal_id, created_at);
CREATE INDEX IF NOT EXISTS idx_decision_diffs_previous
    ON decision_diffs (previous_decision_id);

CREATE TABLE IF NOT EXISTS idempotency_keys (
    scope        TEXT NOT NULL,
    key          TEXT NOT NULL,
    request_hash TEXT NOT NULL,
    resource_id  TEXT,
    response_json TEXT,
    created_at   TEXT NOT NULL,
    updated_at   TEXT NOT NULL,
    PRIMARY KEY (scope, key)
);
