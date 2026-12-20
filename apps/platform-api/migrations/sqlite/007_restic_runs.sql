-- ForgeOps platform API migration 007: Restic operation history (SQLite).

CREATE TABLE IF NOT EXISTS restic_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL CHECK (kind IN ('backup', 'check', 'restore_plan', 'restore')),
    snapshot_id TEXT,
    target TEXT,
    outcome TEXT NOT NULL CHECK (outcome IN ('success', 'failure')),
    detail TEXT,
    actor TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_restic_runs_created_at ON restic_runs (created_at DESC);
