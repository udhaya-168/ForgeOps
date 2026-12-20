-- ForgeOps platform API migration 002: AI provider configuration and
-- request/usage history (SQLite). API keys are stored encrypted; only a
-- masked hint is kept in clear text.

CREATE TABLE IF NOT EXISTS ai_provider_config (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    provider TEXT NOT NULL,
    endpoint TEXT NOT NULL,
    model TEXT NOT NULL,
    api_key_ciphertext TEXT,
    api_key_hint TEXT,
    enabled INTEGER NOT NULL DEFAULT 0,
    timeout_seconds INTEGER NOT NULL DEFAULT 30,
    updated_at TEXT NOT NULL,
    updated_by TEXT
);

CREATE TABLE IF NOT EXISTS ai_request_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    actor TEXT NOT NULL,
    provider TEXT NOT NULL,
    model TEXT NOT NULL,
    purpose TEXT NOT NULL,
    outcome TEXT NOT NULL CHECK (outcome IN ('success', 'failure')),
    latency_ms INTEGER,
    detail TEXT,
    prompt_tokens INTEGER,
    completion_tokens INTEGER
);

CREATE INDEX IF NOT EXISTS idx_ai_request_log_created_at
    ON ai_request_log (created_at DESC);
