-- ForgeOps platform API migration 005: release evidence passports (SQLite).
-- A passport links source evidence to a release; absent evidence is reported
-- as missing rather than inferred.

CREATE TABLE IF NOT EXISTS release_passports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    version TEXT NOT NULL,
    project_id INTEGER REFERENCES projects(id),
    commit_sha TEXT,
    image TEXT,
    notes TEXT NOT NULL DEFAULT '',
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_release_passports_version
    ON release_passports (version);

CREATE TABLE IF NOT EXISTS release_evidence (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    passport_id INTEGER NOT NULL REFERENCES release_passports(id) ON DELETE CASCADE,
    kind TEXT NOT NULL CHECK (kind IN (
        'commit', 'build', 'tests', 'security_scan', 'sbom',
        'image', 'signature', 'approval', 'deployment', 'health_verification'
    )),
    status TEXT NOT NULL CHECK (status IN ('present', 'missing', 'failed')),
    reference TEXT,
    detail TEXT,
    recorded_by TEXT NOT NULL,
    recorded_at TEXT NOT NULL
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_release_evidence_kind
    ON release_evidence (passport_id, kind);
