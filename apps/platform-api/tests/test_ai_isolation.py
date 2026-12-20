"""AI code must never be able to execute platform actions or shell commands."""

from __future__ import annotations

import ast
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent.parent / "app"
AI_DIR = APP_DIR / "adapters" / "ai"
AI_ROUTER = APP_DIR / "routers" / "ai_settings.py"

FORBIDDEN_PREFIXES = ("app.actions",)
FORBIDDEN_MODULES = {"subprocess", "os.system"}


def imported_modules(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    modules: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            modules.add(node.module)
    return modules


def test_ai_code_cannot_execute_platform_actions():
    targets = [*sorted(AI_DIR.glob("*.py")), AI_ROUTER]
    assert targets

    for path in targets:
        modules = imported_modules(path)
        for module in modules:
            assert not module.startswith(
                FORBIDDEN_PREFIXES
            ), f"{path.name} imports {module}"
            assert module not in FORBIDDEN_MODULES, f"{path.name} imports {module}"
