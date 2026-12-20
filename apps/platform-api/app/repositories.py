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
