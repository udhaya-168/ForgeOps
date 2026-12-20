-- ForgeOps platform API migration 004: self-service deployment requests
-- (SQLite). Requests are recorded and approved by an administrator; approval
-- does not itself execute a deployment.

CREATE TABLE IF NOT EXISTS deployment_requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id),
    requested_by TEXT NOT NULL,
    version TEXT,
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'approved', 'rejected', 'deployed', 'cancelled')),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    decided_by TEXT,
    decision_note TEXT
);

CREATE INDEX IF NOT EXISTS idx_deployment_requests_status
    ON deployment_requests (status);
CREATE INDEX IF NOT EXISTS idx_deployment_requests_requester
    ON deployment_requests (requested_by);
