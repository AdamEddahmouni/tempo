-- Canonical SQLite schema v1.
-- Owned by W0 as a contract; W5 implements repositories and migrations against it.
-- Times are ISO-8601 TEXT with offsets. Flexible payloads are JSON TEXT.

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS schema_meta (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

INSERT OR IGNORE INTO schema_meta (key, value) VALUES ('schema_version', '1');

CREATE TABLE IF NOT EXISTS creators (
    id                    TEXT PRIMARY KEY,
    name                  TEXT NOT NULL,
    niche                 TEXT,
    rate_floor_cents      INTEGER CHECK (rate_floor_cents IS NULL OR rate_floor_cents >= 0),
    audience_json         TEXT NOT NULL DEFAULT '[]',
    stated_preferences_json TEXT NOT NULL DEFAULT '{}',
    created_at            TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS brands (
    id           TEXT PRIMARY KEY,
    name         TEXT NOT NULL,
    category     TEXT,
    contacts_json TEXT NOT NULL DEFAULT '[]',
    notes_json   TEXT NOT NULL DEFAULT '{}',
    created_at   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS deals (
    id           TEXT PRIMARY KEY,
    creator_id   TEXT NOT NULL REFERENCES creators(id),
    brand_id     TEXT NOT NULL REFERENCES brands(id),
    title        TEXT,
    stage        TEXT NOT NULL,
    status       TEXT NOT NULL,
    value_cents  INTEGER CHECK (value_cents IS NULL OR value_cents >= 0),
    currency     TEXT NOT NULL DEFAULT 'USD',
    terms_json   TEXT NOT NULL DEFAULT '{}',
    opened_at    TEXT NOT NULL,
    updated_at   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS events (
    id          TEXT PRIMARY KEY,
    deal_id     TEXT NOT NULL REFERENCES deals(id) ON DELETE CASCADE,
    occurred_at TEXT NOT NULL,
    kind        TEXT NOT NULL,
    source      TEXT NOT NULL,
    actor       TEXT,
    raw_text    TEXT NOT NULL,
    metadata_json TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS claims (
    id          TEXT PRIMARY KEY,
    deal_id     TEXT NOT NULL REFERENCES deals(id) ON DELETE CASCADE,
    subject     TEXT NOT NULL,
    predicate   TEXT NOT NULL,
    value_json  TEXT NOT NULL,
    status      TEXT NOT NULL,
    modality    TEXT,
    party       TEXT,
    confidence  REAL NOT NULL CHECK (confidence >= 0 AND confidence <= 1),
    authority   TEXT,
    valid_from  TEXT,
    valid_to    TEXT,
    note        TEXT
);

CREATE TABLE IF NOT EXISTS evidence_refs (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_type TEXT NOT NULL CHECK (owner_type IN ('claim', 'dependency', 'commitment', 'decision', 'action')),
    owner_id   TEXT NOT NULL,
    event_id   TEXT NOT NULL REFERENCES events(id),
    quote      TEXT NOT NULL,
    supports   INTEGER NOT NULL DEFAULT 1 CHECK (supports IN (0, 1)),
    rationale  TEXT
);

CREATE TABLE IF NOT EXISTS dependencies (
    id       TEXT PRIMARY KEY,
    deal_id  TEXT NOT NULL REFERENCES deals(id) ON DELETE CASCADE,
    kind     TEXT NOT NULL,
    owner    TEXT NOT NULL,
    status   TEXT NOT NULL,
    summary  TEXT NOT NULL,
    due_at   TEXT
);

CREATE TABLE IF NOT EXISTS commitments (
    id          TEXT PRIMARY KEY,
    deal_id     TEXT NOT NULL REFERENCES deals(id) ON DELETE CASCADE,
    party       TEXT NOT NULL,
    description TEXT NOT NULL,
    due_at      TEXT,
    status      TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS decisions (
    id             TEXT PRIMARY KEY,
    deal_id        TEXT NOT NULL REFERENCES deals(id) ON DELETE CASCADE,
    created_at     TEXT NOT NULL,
    state_hash     TEXT,
    status         TEXT NOT NULL,
    confidence     REAL NOT NULL CHECK (confidence >= 0 AND confidence <= 1),
    engine_mode    TEXT NOT NULL DEFAULT 'full',
    policy_version TEXT NOT NULL,
    weights_version TEXT NOT NULL,
    decision_json  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS actions (
    id          TEXT PRIMARY KEY,
    deal_id     TEXT NOT NULL REFERENCES deals(id) ON DELETE CASCADE,
    decision_id TEXT NOT NULL REFERENCES decisions(id),
    type        TEXT NOT NULL,
    params_json TEXT NOT NULL DEFAULT '{}',
    status      TEXT NOT NULL,
    created_at  TEXT NOT NULL,
    approved_at TEXT
);

CREATE TABLE IF NOT EXISTS feedback (
    id                TEXT PRIMARY KEY,
    decision_id       TEXT NOT NULL REFERENCES decisions(id) ON DELETE CASCADE,
    verdict           TEXT NOT NULL,
    reason_code       TEXT NOT NULL,
    note              TEXT,
    edited_action_json TEXT,
    context_json      TEXT NOT NULL DEFAULT '{}',
    created_at        TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS preferences (
    id         TEXT PRIMARY KEY,
    scope      TEXT NOT NULL,
    scope_id   TEXT NOT NULL,
    key        TEXT NOT NULL,
    value_json TEXT NOT NULL,
    source     TEXT NOT NULL,
    confidence REAL NOT NULL CHECK (confidence >= 0 AND confidence <= 1),
    updated_at TEXT NOT NULL,
    UNIQUE (scope, scope_id, key)
);

CREATE TABLE IF NOT EXISTS preference_snapshots (
    version       TEXT PRIMARY KEY,
    snapshot_json TEXT NOT NULL,
    created_at    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS policies (
    id         TEXT PRIMARY KEY,
    scope      TEXT NOT NULL,
    scope_id   TEXT,
    rule_key   TEXT NOT NULL,
    params_json TEXT NOT NULL DEFAULT '{}',
    severity   TEXT NOT NULL,
    enabled    INTEGER NOT NULL DEFAULT 1 CHECK (enabled IN (0, 1))
);

CREATE TABLE IF NOT EXISTS eval_runs (
    id           TEXT PRIMARY KEY,
    created_at   TEXT NOT NULL,
    dataset_hash TEXT NOT NULL,
    systems_json TEXT NOT NULL,
    report_json  TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_events_deal_time ON events (deal_id, occurred_at);
CREATE INDEX IF NOT EXISTS idx_claims_deal ON claims (deal_id);
CREATE INDEX IF NOT EXISTS idx_evidence_owner ON evidence_refs (owner_type, owner_id);
CREATE INDEX IF NOT EXISTS idx_decisions_deal_time ON decisions (deal_id, created_at);
CREATE INDEX IF NOT EXISTS idx_actions_deal ON actions (deal_id);
CREATE INDEX IF NOT EXISTS idx_feedback_decision ON feedback (decision_id);
