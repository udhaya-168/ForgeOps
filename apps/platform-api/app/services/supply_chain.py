"""Supply-chain tooling: Syft SBOM generation and Cosign verification.

Tools are external binaries. When a tool is absent the caller gets an explicit
"not installed" error: ForgeOps never fabricates a scan result. Commands use
argv lists with ``shell=False`` and sanitized errors.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path


class ToolUnavailable(Exception):
    """The external tool is not installed or not configured."""


class ToolFailed(Exception):
    """The external tool ran but failed; the message is sanitized."""


@dataclass(frozen=True)
class ToolResult:
    stdout: str
    stderr: str


def tool_available(path: str) -> bool:
    return bool(path) and shutil.which(path) is not None


def run_tool(
    argv: list[str],
    *,
    timeout: float = 60.0,
    env: dict[str, str] | None = None,
) -> ToolResult:
    """Run an allow-listed tool without a shell."""

    try:
        completed = subprocess.run(
            argv,
            shell=False,
            capture_output=True,
            text=True,
            timeout=timeout,
            env={**os.environ, **env} if env else None,
        )
    except FileNotFoundError:
        raise ToolUnavailable(f"{Path(argv[0]).name} is not installed") from None
    except subprocess.TimeoutExpired:
        raise ToolFailed(f"{Path(argv[0]).name} timed out after {timeout:g}s") from None

    if completed.returncode != 0:
        raise ToolFailed(f"{Path(argv[0]).name} exited with status {completed.returncode}")
    return ToolResult(stdout=completed.stdout, stderr=completed.stderr)


def generate_sbom(image: str, *, syft_path: str, timeout: float = 60.0) -> dict:
    """Return the parsed SPDX JSON document produced by Syft."""

    result = run_tool([syft_path, image, "-o", "spdx-json", "-q"], timeout=timeout)
    try:
        document = json.loads(result.stdout)
    except ValueError:
        raise ToolFailed("syft returned invalid JSON") from None
    if not isinstance(document, dict):
        raise ToolFailed("syft returned an unexpected document")
    return document


def verify_signature(
    image: str,
    *,
    cosign_path: str,
    public_key: Path,
    timeout: float = 60.0,
) -> dict:
    """Verify an image signature with a local public key."""

    if not public_key.is_file():
        raise ToolUnavailable("cosign public key is not configured")
    run_tool(
        [cosign_path, "verify", "--key", str(public_key), image],
        timeout=timeout,
    )
    return {"image": image, "verified": True, "key": public_key.name}
