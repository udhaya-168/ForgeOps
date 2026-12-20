-- ForgeOps platform API migration 006: supply-chain artifacts and security
-- findings (SQLite). Findings are evidence-based; a missing tool is never
-- reported as a completed scan.

CREATE TABLE IF NOT EXISTS supply_chain_artifacts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL CHECK (kind IN ('sbom', 'signature')),
    image TEXT NOT NULL,
    content TEXT NOT NULL,
    size_bytes INTEGER NOT NULL,
    detail TEXT,
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS security_findings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    passport_id INTEGER REFERENCES release_passports(id),
    fingerprint TEXT NOT NULL,
    source TEXT NOT NULL,
    kind TEXT NOT NULL,
    severity TEXT NOT NULL CHECK (severity IN ('critical', 'high', 'medium', 'low')),
    title TEXT NOT NULL,
    detail TEXT,
    status TEXT NOT NULL DEFAULT 'open'
        CHECK (status IN ('open', 'remediated', 'accepted')),
    resolution_note TEXT,
    resolved_by TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_security_findings_fingerprint
    ON security_findings (fingerprint);
CREATE INDEX IF NOT EXISTS idx_security_findings_status
    ON security_findings (status);
