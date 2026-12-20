from __future__ import annotations

from app.services.resources import assess


def test_healthy_resources_are_ok():
    result = assess(cpu_count=4, load_1=0.5, memory_percent=40.0, disk_percent=50.0)

    assert result["level"] == "ok"
    assert result["can_schedule"] is True
    assert result["reasons"] == []


def test_moderate_pressure_is_a_warning():
    result = assess(cpu_count=4, load_1=4.5, memory_percent=80.0, disk_percent=70.0)

    assert result["level"] == "warning"
    assert result["can_schedule"] is True
    assert any("memory usage" in reason for reason in result["reasons"])
    assert any("load" in reason for reason in result["reasons"])


def test_exhausted_resources_block_scheduling():
    result = assess(cpu_count=2, load_1=3.5, memory_percent=95.0, disk_percent=91.0)

    assert result["level"] == "blocked"
    assert result["can_schedule"] is False
    assert len(result["reasons"]) == 3
    assert result["metrics"] == {
        "cpu_count": 2,
        "load_1": 3.5,
        "memory_percent": 95.0,
        "disk_percent": 91.0,
    }


def test_resource_endpoint_requires_auth_and_returns_measured_values(
    client, admin_token, auth_headers
):
    assert client.get("/api/v1/intelligence/resources").status_code == 401

    response = client.get(
        "/api/v1/intelligence/resources", headers=auth_headers(admin_token)
    )

    assert response.status_code == 200
    body = response.json()
    assert body["level"] in {"ok", "warning", "blocked"}
    assert set(body["metrics"]) == {
        "cpu_count",
        "load_1",
        "memory_percent",
        "disk_percent",
    }
