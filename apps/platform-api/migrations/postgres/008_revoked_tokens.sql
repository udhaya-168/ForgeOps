-- ForgeOps platform API migration 008: revoked JWT IDs (PostgreSQL).

CREATE TABLE IF NOT EXISTS revoked_tokens (
    jti TEXT PRIMARY KEY,
    revoked_at TEXT NOT NULL,
    expires_at BIGINT NOT NULL,
    revoked_by TEXT
);

CREATE INDEX IF NOT EXISTS idx_revoked_tokens_expires_at
    ON revoked_tokens (expires_at);
