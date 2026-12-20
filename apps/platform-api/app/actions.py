"""Guarded release action execution (deploy and rollback).

The Platform API is intentionally read-only for most resources. The only
mutating operations are guarded release actions, disabled by default and
designed to run the existing host-side deployment scripts without a shell.
"""

from __future__ import annotations

import logging
import os
import subprocess
import threading
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter
from typing import Literal, Protocol

from .config import Settings
from .deps import ROLE_RANK

logger = logging.getLogger("forgeops.platform_api.actions")

ActionName = Literal["deploy", "rollback"]
ActionOutcome = Literal["success", "failure"]


class ActionDisabledError(RuntimeError):
    """Raised when a guarded action is attempted while actions are disabled."""


@dataclass(frozen=True)
class ActionResult:
    outcome: ActionOutcome
    exit_code: int | None
    detail: str


@dataclass(frozen=True)
class ActionExecution:
    action: ActionName
    target: str
    result: ActionResult
    duration_ms: int


class ActionRunner(Protocol):
    def run_deploy(self, version: str | None) -> ActionResult: ...

    def run_rollback(self) -> ActionResult: ...


def script_available(path: Path) -> bool:
    try:
        return path.is_file() and os.access(path, os.X_OK)
    except OSError:
        return False


class ScriptActionRunner:
    """Run repository deployment scripts as argument vectors (never a shell)."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def _run(self, script: Path, args: list[str], label: str) -> ActionResult:
        try:
            exists = script.is_file()
            executable = exists and os.access(script, os.X_OK)
        except OSError:
            exists = False
            executable = False
        if not exists:
            return ActionResult("failure", None, f"{label} script is not available")
        if not executable:
            return ActionResult("failure", None, f"{label} script is not executable")

        timeout = self._settings.action_timeout_seconds
        env = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith("FORGEOPS_")
        }
        try:
            completed = subprocess.run(
                [str(script), *args],
                cwd=str(self._settings.action_workdir),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=timeout,
                check=False,
                env=env,
            )
        except subprocess.TimeoutExpired:
            logger.warning("%s script timed out after %ss", label, timeout)
            return ActionResult(
                "failure",
                None,
                f"{label} script timed out after {timeout} seconds",
            )
        except OSError as exc:
            logger.warning(
                "%s script could not start (%s)", label, exc.__class__.__name__
            )
            return ActionResult(
                "failure", None, f"{label} script could not be started"
            )

        if completed.returncode == 0:
            return ActionResult("success", 0, f"{label} script completed")
        logger.warning("%s script exited with status %s", label, completed.returncode)
        return ActionResult(
            "failure",
            completed.returncode,
            f"{label} script failed with exit code {completed.returncode}",
        )

    def run_deploy(self, version: str | None) -> ActionResult:
        args = [version] if version else []
        return self._run(self._settings.deploy_script_path, args, "Deploy")

    def run_rollback(self) -> ActionResult:
        return self._run(self._settings.rollback_script_path, [], "Rollback")


class ActionService:
    """Single-flight coordinator for guarded release actions."""

    def __init__(
        self,
        settings: Settings,
        runner: ActionRunner | None = None,
    ) -> None:
        self._settings = settings
        self._runner = runner or ScriptActionRunner(settings)
        self._lock = threading.Lock()

    @property
    def enabled(self) -> bool:
        return self._settings.actions_enabled

    @property
    def busy(self) -> bool:
        return self._lock.locked()

    def script_status(self) -> dict[str, bool]:
        return {
            "deploy": script_available(self._settings.deploy_script_path),
            "rollback": script_available(self._settings.rollback_script_path),
        }

    def status(self, role: str) -> dict[str, object]:
        scripts = self.script_status()
        enabled = self.enabled
        permitted = ROLE_RANK.get(role, 0) >= ROLE_RANK["developer"]
        busy = self.busy
        return {
            "enabled": enabled,
            "busy": busy,
            "role": role,
            "deploy_script_available": scripts["deploy"],
            "rollback_script_available": scripts["rollback"],
            "can_deploy": enabled and permitted and scripts["deploy"] and not busy,
            "can_rollback": enabled and permitted and scripts["rollback"] and not busy,
        }

    def execute(
        self,
        action: ActionName,
        *,
        version: str | None = None,
    ) -> ActionExecution | None:
        if not self.enabled:
            raise ActionDisabledError("Guarded release actions are disabled")
        if not self._lock.acquire(blocking=False):
            return None

        label = "Deploy" if action == "deploy" else "Rollback"
        target = (version or "auto") if action == "deploy" else "standby"
        started = perf_counter()
        try:
            try:
                if action == "deploy":
                    result = self._runner.run_deploy(version)
                else:
                    result = self._runner.run_rollback()
            except Exception:
                logger.exception("Release action %s failed unexpectedly", action)
                result = ActionResult(
                    "failure", None, f"{label} action failed unexpectedly"
                )
        finally:
            duration_ms = int((perf_counter() - started) * 1000)
            self._lock.release()

        logger.info(
            "Release action %s target=%s outcome=%s exit_code=%s duration_ms=%d",
            action,
            target,
            result.outcome,
            result.exit_code,
            duration_ms,
        )
        return ActionExecution(
            action=action,
            target=target,
            result=result,
            duration_ms=duration_ms,
        )
