"""Resource-aware scheduling assessment.

Deterministic thresholds decide whether the host can accept another build or
deployment. The result is explainable: every level lists the reasons and the
measured values that produced it.
"""

from __future__ import annotations

MEMORY_BLOCK_PERCENT = 90.0
DISK_BLOCK_PERCENT = 90.0
MEMORY_WARN_PERCENT = 75.0
DISK_WARN_PERCENT = 75.0
LOAD_BLOCK_FACTOR = 1.5
LOAD_WARN_FACTOR = 1.0


def assess(
    *,
    cpu_count: int,
    load_1: float,
    memory_percent: float,
    disk_percent: float,
) -> dict:
    """Return ``ok``, ``warning`` or ``blocked`` with explicit reasons."""

    cores = max(1, cpu_count)
    reasons: list[str] = []
    level = "ok"

    def raise_to(candidate: str, reason: str) -> None:
        nonlocal level
        reasons.append(reason)
        order = {"ok": 0, "warning": 1, "blocked": 2}
        if order[candidate] > order[level]:
            level = candidate

    if memory_percent >= MEMORY_BLOCK_PERCENT:
        raise_to("blocked", f"memory usage {memory_percent:.0f}% >= {MEMORY_BLOCK_PERCENT:.0f}%")
    elif memory_percent >= MEMORY_WARN_PERCENT:
        raise_to("warning", f"memory usage {memory_percent:.0f}% >= {MEMORY_WARN_PERCENT:.0f}%")

    if disk_percent >= DISK_BLOCK_PERCENT:
        raise_to("blocked", f"disk usage {disk_percent:.0f}% >= {DISK_BLOCK_PERCENT:.0f}%")
    elif disk_percent >= DISK_WARN_PERCENT:
        raise_to("warning", f"disk usage {disk_percent:.0f}% >= {DISK_WARN_PERCENT:.0f}%")

    if load_1 >= cores * LOAD_BLOCK_FACTOR:
        raise_to("blocked", f"load {load_1:.2f} >= {cores * LOAD_BLOCK_FACTOR:.2f}")
    elif load_1 >= cores * LOAD_WARN_FACTOR:
        raise_to("warning", f"load {load_1:.2f} >= {cores * LOAD_WARN_FACTOR:.2f}")

    return {
        "level": level,
        "reasons": reasons,
        "metrics": {
            "cpu_count": cores,
            "load_1": round(load_1, 2),
            "memory_percent": round(memory_percent, 1),
            "disk_percent": round(disk_percent, 1),
        },
        "can_schedule": level != "blocked",
    }
