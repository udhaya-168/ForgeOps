"""Repository layer for platform API persistence.

Repositories own SQL and transactions so routers and dependencies do not depend
on a specific database dialect. Placeholders use ``?`` and are translated for
PostgreSQL by :class:`app.db.Connection`.
"""

from __future__ import annotations

from typing import Any

from .config import Settings
from .db import Connection, utc_now
from .security import hash_password

ROLES = ("admin", "developer", "viewer")


class UserRepository:
    def __init__(self, connection: Connection) -> None:
        self._connection = connection

    def create(
        self,
        username: str,
        password: str,
        role: str = "viewer",
        *,
        iterations: int = 600_000,
        is_active: bool = True,
    ) -> int:
        if role not in ROLES:
            raise ValueError(f"role must be one of {ROLES}")

        row = self._connection.execute(
            """
            INSERT INTO users (username, password_hash, role, is_active, created_at)
            VALUES (?, ?, ?, ?, ?)
            RETURNING id
            """,
            (
                username,
                hash_password(password, iterations),
                role,
                1 if is_active else 0,
                utc_now(),
            ),
        ).fetchone()
        self._connection.commit()
        return int(row["id"])

    def find_for_authentication(self, username: str) -> Any:
        return self._connection.execute(
            """
            SELECT id, username, password_hash, role, is_active
            FROM users
            WHERE lower(username) = lower(?)
            """,
            (username,),
        ).fetchone()

    def find_by_username(self, username: str) -> Any:
        return self._connection.execute(
            """
            SELECT id, username, role, is_active
            FROM users
            WHERE lower(username) = lower(?)
            """,
            (username,),
        ).fetchone()

    def find_by_id(self, user_id: int) -> Any:
        return self._connection.execute(
            """
            SELECT id, username, role, is_active, created_at, last_login_at
            FROM users
            WHERE id = ?
            """,
            (user_id,),
        ).fetchone()

    def count_active_admins(self, *, exclude_user_id: int | None = None) -> int:
        sql = "SELECT COUNT(*) AS total FROM users WHERE role = ? AND is_active = 1"
        params: list[Any] = ["admin"]
        if exclude_user_id is not None:
            sql += " AND id <> ?"
            params.append(exclude_user_id)
        row = self._connection.execute(sql, params).fetchone()
        return int(row["total"])

    def update(
        self,
        user_id: int,
        *,
        role: str | None = None,
        is_active: bool | None = None,
        password: str | None = None,
        iterations: int = 600_000,
    ) -> None:
        assignments: list[str] = []
        params: list[Any] = []

        if role is not None:
            if role not in ROLES:
                raise ValueError(f"role must be one of {ROLES}")
            assignments.append("role = ?")
            params.append(role)
        if is_active is not None:
            assignments.append("is_active = ?")
            params.append(1 if is_active else 0)
        if password is not None:
            assignments.append("password_hash = ?")
            params.append(hash_password(password, iterations))

        if not assignments:
            return

        params.append(user_id)
        self._connection.execute(
            f"UPDATE users SET {', '.join(assignments)} WHERE id = ?",
            params,
        )
        self._connection.commit()

    def update_last_login(self, user_id: int) -> None:
        self._connection.execute(
            "UPDATE users SET last_login_at = ? WHERE id = ?",
            (utc_now(), user_id),
        )
        self._connection.commit()

    def set_active(self, user_id: int, active: bool) -> None:
        self._connection.execute(
            "UPDATE users SET is_active = ? WHERE id = ?",
            (1 if active else 0, user_id),
        )
        self._connection.commit()

    def list_all(self) -> list[Any]:
        return self._connection.execute(
            """
            SELECT id, username, role, is_active, created_at, last_login_at
            FROM users
            ORDER BY lower(username)
            """
        ).fetchall()

    def count(self) -> int:
        row = self._connection.execute("SELECT COUNT(*) AS total FROM users").fetchone()
        return int(row["total"])

    def seed_admin(self, settings: Settings) -> bool:
        """Create the initial administrator when a password is configured."""

        if not settings.admin_password:
            return False
        if self.find_by_username(settings.admin_username) is not None:
            return False
        self.create(
            settings.admin_username,
            settings.admin_password,
            "admin",
            iterations=settings.password_iterations,
        )
        return True


class AuditRepository:
    def __init__(self, connection: Connection) -> None:
        self._connection = connection

    def record(
        self,
        *,
        actor: str,
        action: str,
        outcome: str,
        target: str | None = None,
        detail: str | None = None,
        client_ip: str | None = None,
    ) -> None:
        self._connection.execute(
            """
            INSERT INTO audit_events (created_at, actor, action, target, outcome, detail, client_ip)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (utc_now(), actor, action, target, outcome, detail, client_ip),
        )
        self._connection.commit()

    def list_events(self, *, limit: int = 50, action: str | None = None) -> list[Any]:
        if action:
            return self._connection.execute(
                "SELECT * FROM audit_events WHERE action = ? ORDER BY id DESC LIMIT ?",
                (action, limit),
            ).fetchall()
        return self._connection.execute(
            "SELECT * FROM audit_events ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()

    def list_for_target(self, target: str, *, limit: int = 20) -> list[Any]:
        return self._connection.execute(
            "SELECT * FROM audit_events WHERE target = ? ORDER BY id DESC LIMIT ?",
            (target, limit),
        ).fetchall()


class AiRepository:
    """Single-row AI provider configuration plus request/usage history."""

    CONFIG_ID = 1

    def __init__(self, connection: Connection) -> None:
        self._connection = connection

    def get_config(self) -> Any:
        return self._connection.execute(
            """
            SELECT provider, endpoint, model, api_key_ciphertext, api_key_hint,
                   enabled, timeout_seconds, updated_at, updated_by
            FROM ai_provider_config
            WHERE id = ?
            """,
            (self.CONFIG_ID,),
        ).fetchone()

    def save_config(
        self,
        *,
        provider: str,
        endpoint: str,
        model: str,
        api_key_ciphertext: str | None,
        api_key_hint: str | None,
        enabled: bool,
        timeout_seconds: int,
        updated_by: str,
    ) -> None:
        existing = self.get_config()
        values = (
            provider,
            endpoint,
            model,
            api_key_ciphertext,
            api_key_hint,
            1 if enabled else 0,
            timeout_seconds,
            utc_now(),
            updated_by,
        )
        if existing is None:
            self._connection.execute(
                """
                INSERT INTO ai_provider_config (
                    id, provider, endpoint, model, api_key_ciphertext,
                    api_key_hint, enabled, timeout_seconds, updated_at,
                    updated_by
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (self.CONFIG_ID, *values),
            )
        else:
            self._connection.execute(
                """
                UPDATE ai_provider_config
                SET provider = ?, endpoint = ?, model = ?,
                    api_key_ciphertext = ?, api_key_hint = ?, enabled = ?,
                    timeout_seconds = ?, updated_at = ?, updated_by = ?
                WHERE id = ?
                """,
                (*values, self.CONFIG_ID),
            )
        self._connection.commit()

    def record_request(
        self,
        *,
        actor: str,
        provider: str,
        model: str,
        purpose: str,
        outcome: str,
        latency_ms: int | None = None,
        detail: str | None = None,
        prompt_tokens: int | None = None,
        completion_tokens: int | None = None,
    ) -> None:
        self._connection.execute(
            """
            INSERT INTO ai_request_log (
                created_at, actor, provider, model, purpose, outcome,
                latency_ms, detail, prompt_tokens, completion_tokens
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                utc_now(),
                actor,
                provider,
                model,
                purpose,
                outcome,
                latency_ms,
                detail,
                prompt_tokens,
                completion_tokens,
            ),
        )
        self._connection.commit()

    def recent_requests(self, *, limit: int = 20) -> list[Any]:
        return self._connection.execute(
            """
            SELECT created_at, actor, provider, model, purpose, outcome,
                   latency_ms, detail, prompt_tokens, completion_tokens
            FROM ai_request_log
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()


class ProjectRepository:
    """Software project registry persisted in the platform database."""

    FIELDS = (
        "name",
        "description",
        "repository_url",
        "default_branch",
        "environment",
        "owner",
        "build_config",
        "deploy_config",
        "is_archived",
    )

    def __init__(self, connection: Connection) -> None:
        self._connection = connection

    def create(
        self,
        *,
        name: str,
        slug: str,
        description: str,
        repository_url: str,
        default_branch: str,
        environment: str,
        owner: str,
        build_config: str,
        deploy_config: str,
    ) -> int:
        now = utc_now()
        row = self._connection.execute(
            """
            INSERT INTO projects (
                name, slug, description, repository_url, default_branch,
                environment, owner, build_config, deploy_config,
                is_archived, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?)
            RETURNING id
            """,
            (
                name,
                slug,
                description,
                repository_url,
                default_branch,
                environment,
                owner,
                build_config,
                deploy_config,
                now,
                now,
            ),
        ).fetchone()
        self._connection.commit()
        return int(row["id"])

    def find_by_id(self, project_id: int) -> Any:
        return self._connection.execute(
            "SELECT * FROM projects WHERE id = ?", (project_id,)
        ).fetchone()

    def find_by_slug(self, slug: str) -> Any:
        return self._connection.execute(
            "SELECT * FROM projects WHERE slug = ?", (slug,)
        ).fetchone()

    def list_all(self, *, include_archived: bool = False) -> list[Any]:
        if include_archived:
            return self._connection.execute(
                "SELECT * FROM projects ORDER BY lower(name)"
            ).fetchall()
        return self._connection.execute(
            "SELECT * FROM projects WHERE is_archived = 0 ORDER BY lower(name)"
        ).fetchall()

    def update(self, project_id: int, **fields: Any) -> bool:
        assignments: list[str] = []
        params: list[Any] = []
        for key, value in fields.items():
            if key not in self.FIELDS or value is None:
                continue
            assignments.append(f"{key} = ?")
            params.append((1 if value else 0) if key == "is_archived" else value)
        if not assignments:
            return False
        assignments.append("updated_at = ?")
        params.extend([utc_now(), project_id])
        self._connection.execute(
            f"UPDATE projects SET {', '.join(assignments)} WHERE id = ?",
            params,
        )
        self._connection.commit()
        return True


class DeploymentRequestRepository:
    """Self-service deployment requests with an administrator decision."""

    JOINED_SELECT = """
        SELECT r.id, r.project_id, p.name AS project_name, p.slug AS project_slug,
               r.requested_by, r.version, r.status, r.created_at, r.updated_at,
               r.decided_by, r.decision_note
        FROM deployment_requests r
        JOIN projects p ON p.id = r.project_id
    """

    def __init__(self, connection: Connection) -> None:
        self._connection = connection

    def create(
        self, *, project_id: int, requested_by: str, version: str | None
    ) -> int:
        now = utc_now()
        row = self._connection.execute(
            """
            INSERT INTO deployment_requests (
                project_id, requested_by, version, status, created_at, updated_at
            )
            VALUES (?, ?, ?, 'pending', ?, ?)
            RETURNING id
            """,
            (project_id, requested_by, version, now, now),
        ).fetchone()
        self._connection.commit()
        return int(row["id"])

    def find_by_id(self, request_id: int) -> Any:
        return self._connection.execute(
            self.JOINED_SELECT + " WHERE r.id = ?", (request_id,)
        ).fetchone()

    def list_for(self, username: str, *, is_admin: bool, limit: int = 20) -> list[Any]:
        if is_admin:
            return self._connection.execute(
                self.JOINED_SELECT + " ORDER BY r.id DESC LIMIT ?", (limit,)
            ).fetchall()
        return self._connection.execute(
            self.JOINED_SELECT
            + " WHERE r.requested_by = ? ORDER BY r.id DESC LIMIT ?",
            (username, limit),
        ).fetchall()

    def decide(
        self,
        request_id: int,
        *,
        status: str,
        decided_by: str,
        note: str,
    ) -> None:
        self._connection.execute(
            """
            UPDATE deployment_requests
            SET status = ?, decided_by = ?, decision_note = ?, updated_at = ?
            WHERE id = ?
            """,
            (status, decided_by, note or None, utc_now(), request_id),
        )
        self._connection.commit()


class ReleasePassportRepository:
    """Release evidence passports and their per-kind evidence rows."""

    def __init__(self, connection: Connection) -> None:
        self._connection = connection

    def create(
        self,
        *,
        version: str,
        project_id: int | None,
        commit_sha: str,
        image: str,
        notes: str,
        created_by: str,
    ) -> int:
        now = utc_now()
        row = self._connection.execute(
            """
            INSERT INTO release_passports (
                version, project_id, commit_sha, image, notes, created_by,
                created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            RETURNING id
            """,
            (
                version,
                project_id,
                commit_sha or None,
                image or None,
                notes,
                created_by,
                now,
                now,
            ),
        ).fetchone()
        self._connection.commit()
        return int(row["id"])

    def find_by_id(self, passport_id: int) -> Any:
        return self._connection.execute(
            """
            SELECT p.*, pr.name AS project_name
            FROM release_passports p
            LEFT JOIN projects pr ON pr.id = p.project_id
            WHERE p.id = ?
            """,
            (passport_id,),
        ).fetchone()

    def find_by_version(self, version: str) -> Any:
        return self._connection.execute(
            "SELECT id FROM release_passports WHERE version = ?", (version,)
        ).fetchone()

    def list_all(self, *, limit: int = 50) -> list[Any]:
        return self._connection.execute(
            """
            SELECT p.*, pr.name AS project_name
            FROM release_passports p
            LEFT JOIN projects pr ON pr.id = p.project_id
            ORDER BY p.id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()

    def search(self, *, image: str = "", commit_sha: str = "") -> list[Any]:
        clauses: list[str] = []
        params: list[Any] = []
        if image:
            clauses.append("p.image = ?")
            params.append(image)
        if commit_sha:
            clauses.append("p.commit_sha = ?")
            params.append(commit_sha)
        if not clauses:
            return []
        return self._connection.execute(
            """
            SELECT p.*, pr.name AS project_name
            FROM release_passports p
            LEFT JOIN projects pr ON pr.id = p.project_id
            WHERE """
            + " OR ".join(clauses)
            + " ORDER BY p.id DESC LIMIT 50",
            params,
        ).fetchall()

    def evidence_for(self, passport_id: int) -> list[Any]:
        return self._connection.execute(
            """
            SELECT kind, status, reference, detail, recorded_by, recorded_at
            FROM release_evidence
            WHERE passport_id = ?
            ORDER BY kind
            """,
            (passport_id,),
        ).fetchall()

    def upsert_evidence(
        self,
        passport_id: int,
        *,
        kind: str,
        status: str,
        reference: str,
        detail: str,
        recorded_by: str,
    ) -> None:
        now = utc_now()
        existing = self._connection.execute(
            "SELECT id FROM release_evidence WHERE passport_id = ? AND kind = ?",
            (passport_id, kind),
        ).fetchone()
        if existing is None:
            self._connection.execute(
                """
                INSERT INTO release_evidence (
                    passport_id, kind, status, reference, detail,
                    recorded_by, recorded_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (passport_id, kind, status, reference or None, detail or None, recorded_by, now),
            )
        else:
            self._connection.execute(
                """
                UPDATE release_evidence
                SET status = ?, reference = ?, detail = ?, recorded_by = ?,
                    recorded_at = ?
                WHERE id = ?
                """,
                (status, reference or None, detail or None, recorded_by, now, existing["id"]),
            )
        self._connection.execute(
            "UPDATE release_passports SET updated_at = ? WHERE id = ?",
            (now, passport_id),
        )
        self._connection.commit()


class SecurityFindingRepository:
    """Evidence-based findings with an explicit remediation state."""

    def __init__(self, connection: Connection) -> None:
        self._connection = connection

    def create_if_absent(
        self,
        *,
        passport_id: int | None,
        fingerprint: str,
        source: str,
        kind: str,
        severity: str,
        title: str,
        detail: str | None,
    ) -> bool:
        existing = self._connection.execute(
            "SELECT id FROM security_findings WHERE fingerprint = ?",
            (fingerprint,),
        ).fetchone()
        if existing is not None:
            return False
        now = utc_now()
        self._connection.execute(
            """
            INSERT INTO security_findings (
                passport_id, fingerprint, source, kind, severity, title,
                detail, status, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, 'open', ?, ?)
            """,
            (passport_id, fingerprint, source, kind, severity, title, detail, now, now),
        )
        self._connection.commit()
        return True

    def find_by_id(self, finding_id: int) -> Any:
        return self._connection.execute(
            "SELECT * FROM security_findings WHERE id = ?", (finding_id,)
        ).fetchone()

    def list_all(
        self,
        *,
        status: str | None = None,
        passport_id: int | None = None,
        limit: int = 50,
    ) -> list[Any]:
        clauses: list[str] = []
        params: list[Any] = []
        if status:
            clauses.append("status = ?")
            params.append(status)
        if passport_id is not None:
            clauses.append("passport_id = ?")
            params.append(passport_id)
        where = f" WHERE {' AND '.join(clauses)}" if clauses else ""
        params.append(limit)
        return self._connection.execute(
            "SELECT * FROM security_findings"
            + where
            + " ORDER BY CASE severity WHEN 'critical' THEN 0 WHEN 'high' THEN 1"
            " WHEN 'medium' THEN 2 ELSE 3 END, id DESC LIMIT ?",
            params,
        ).fetchall()

    def count_open(self) -> int:
        row = self._connection.execute(
            "SELECT COUNT(*) AS total FROM security_findings WHERE status = 'open'"
        ).fetchone()
        return int(row["total"])

    def resolve(
        self, finding_id: int, *, status: str, note: str, resolved_by: str
    ) -> None:
        self._connection.execute(
            """
            UPDATE security_findings
            SET status = ?, resolution_note = ?, resolved_by = ?, updated_at = ?
            WHERE id = ?
            """,
            (status, note or None, resolved_by, utc_now(), finding_id),
        )
        self._connection.commit()


class SupplyChainArtifactRepository:
    """Stored SBOM documents and signature verification results."""

    def __init__(self, connection: Connection) -> None:
        self._connection = connection

    def create(
        self,
        *,
        kind: str,
        image: str,
        content: str,
        detail: str | None,
        created_by: str,
    ) -> int:
        row = self._connection.execute(
            """
            INSERT INTO supply_chain_artifacts (
                kind, image, content, size_bytes, detail, created_by, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            RETURNING id
            """,
            (kind, image, content, len(content.encode("utf-8")), detail, created_by, utc_now()),
        ).fetchone()
        self._connection.commit()
        return int(row["id"])

    def find_by_id(self, artifact_id: int) -> Any:
        return self._connection.execute(
            """
            SELECT id, kind, image, size_bytes, detail, created_by, created_at
            FROM supply_chain_artifacts WHERE id = ?
            """,
            (artifact_id,),
        ).fetchone()

    def list_all(self, *, limit: int = 20) -> list[Any]:
        return self._connection.execute(
            """
            SELECT id, kind, image, size_bytes, detail, created_by, created_at
            FROM supply_chain_artifacts ORDER BY id DESC LIMIT ?
            """,
            (limit,),
        ).fetchall()


class ResticRunRepository:
    """History of Restic backup, check and restore operations."""

    def __init__(self, connection: Connection) -> None:
        self._connection = connection

    def create(
        self,
        *,
        kind: str,
        snapshot_id: str | None,
        target: str | None,
        outcome: str,
        detail: str | None,
        actor: str,
    ) -> int:
        row = self._connection.execute(
            """
            INSERT INTO restic_runs (
                kind, snapshot_id, target, outcome, detail, actor, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            RETURNING id
            """,
            (kind, snapshot_id, target, outcome, detail, actor, utc_now()),
        ).fetchone()
        self._connection.commit()
        return int(row["id"])

    def list_all(self, *, limit: int = 20) -> list[Any]:
        return self._connection.execute(
            "SELECT * FROM restic_runs ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()


class RevokedTokenRepository:
    """Revoked JWT IDs until their natural expiry."""

    def __init__(self, connection: Connection) -> None:
        self._connection = connection

    def is_revoked(self, jti: str) -> bool:
        return (
            self._connection.execute(
                "SELECT 1 FROM revoked_tokens WHERE jti = ?", (jti,)
            ).fetchone()
            is not None
        )

    def revoke(self, *, jti: str, expires_at: int, revoked_by: str) -> None:
        import time

        self._connection.execute(
            "DELETE FROM revoked_tokens WHERE expires_at < ?", (int(time.time()),)
        )
        self._connection.execute(
            "DELETE FROM revoked_tokens WHERE jti = ?", (jti,)
        )
        self._connection.execute(
            """
            INSERT INTO revoked_tokens (jti, revoked_at, expires_at, revoked_by)
            VALUES (?, ?, ?, ?)
            """,
            (jti, utc_now(), expires_at, revoked_by),
        )
        self._connection.commit()
