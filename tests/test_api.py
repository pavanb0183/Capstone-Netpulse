import pytest
from fastapi.testclient import TestClient
from types import SimpleNamespace

from app.auth import get_current_user
from app.main import app
from app.repositories.device_repository import InMemoryDeviceRepository
from app.routes.devices import get_repository, get_service
from app.services.device_service import DeviceService


@pytest.fixture
def client():
    repository = InMemoryDeviceRepository()
    service = DeviceService(repository)
    app.dependency_overrides[get_repository] = lambda: repository
    app.dependency_overrides[get_service] = lambda: service
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(username="test-admin", role="admin", is_active=True)
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_walkthrough_and_errors(client):
    device = {
        "device_id": "RTR-101",
        "name": "Branch Router",
        "device_type": "router",
        "ip_address": "192.168.10.1",
        "status": "online",
    }
    assert client.get("/health").json() == {"status": "ok"}
    assert client.post("/devices", json=device).status_code == 201
    assert client.post("/devices", json=device).status_code == 409
    assert client.get("/devices").json() == [device]
    assert client.get("/devices/RTR-101").json() == device
    assert client.get("/devices/missing").status_code == 404
    assert client.patch("/devices/missing/status", json={"status": "offline"}).status_code == 404
    for _ in range(2):
        response = client.patch("/devices/RTR-101/status", json={"status": "offline"})
        assert response.status_code == 200
        assert response.json()["status"] == "offline"
    alerts = client.get("/alerts").json()
    assert len(alerts) == 1
    assert alerts[0]["device_id"] == "RTR-101"


@pytest.mark.parametrize(
    "field,value",
    [("ip_address", "::1"), ("ip_address", "999.1.1.1"), ("device_type", "desktop"), ("status", "unknown")],
)
def test_invalid_device_returns_422(client, field, value):
    device = {
        "device_id": "RTR-101",
        "name": "Branch Router",
        "device_type": "router",
        "ip_address": "192.168.10.1",
        field: value,
    }
    assert client.post("/devices", json=device).status_code == 422


def test_openapi_contract(client):
    schema = client.get("/openapi.json").json()
    operations = {(method, path) for path, methods in schema["paths"].items() for method in methods}
    assert operations == {
        ("post", "/devices"), ("get", "/devices"), ("get", "/devices/{device_id}"),
        ("patch", "/devices/{device_id}/status"), ("get", "/alerts"), ("get", "/health"),
        ("get", "/devices/summary"), ("get", "/devices/{device_id}/probe"),
        ("get", "/analytics/devices"),
        ("post", "/auth/login"), ("get", "/auth/me"),
    }
    assert "409" in schema["paths"]["/devices"]["post"]["responses"]
    assert "404" in schema["paths"]["/devices/{device_id}"]["get"]["responses"]
    assert "404" in schema["paths"]["/devices/{device_id}/status"]["patch"]["responses"]


def test_summary_probe_and_centralized_errors(client):
    router = {"device_id": "RTR-101", "name": "Branch Router", "device_type": "router", "ip_address": "192.168.10.1"}
    switch = {"device_id": "SW-102", "name": "Floor Switch", "device_type": "switch", "ip_address": "192.168.10.2"}
    assert client.post("/devices", json=router).status_code == 201
    assert client.post("/devices", json=switch).status_code == 201
    assert client.get("/devices/summary").json() == {
        "total_devices": 2,
        "online_count": 2,
        "offline_count": 0,
        "device_types": ["router", "switch"],
    }
    assert client.post("/devices", json=router).json() == {"detail": "Device ID already exists"}
    assert client.get("/devices/missing").json() == {"detail": "Device not found"}
    assert client.get("/devices/missing/probe").status_code == 404
    assert client.patch("/devices/RTR-101/status", json={"status": "invalid"}).status_code == 422
    for _ in range(2):
        assert client.patch("/devices/RTR-101/status", json={"status": "offline"}).status_code == 200
    before = client.get("/alerts").json()
    assert len(before) == 1
    assert client.get("/devices/RTR-101/probe").json() == {
        "device_id": "RTR-101",
        "reachable": True,
        "simulated": True,
    }
    assert client.get("/devices/RTR-101").json()["status"] == "offline"
    assert client.get("/alerts").json() == before
    assert client.get("/devices/summary").json() == {
        "total_devices": 2,
        "online_count": 1,
        "offline_count": 1,
        "device_types": ["router", "switch"],
    }


def test_device_filters_pagination_and_validation(client):
    records = [
        {"device_id": "RTR-1", "name": "Cisco Router", "device_type": "router", "ip_address": "192.168.60.11", "status": "online"},
        {"device_id": "RTR-2", "name": "Branch Router", "device_type": "router", "ip_address": "192.168.60.12", "status": "offline"},
        {"device_id": "SW-1", "name": "Office Switch", "device_type": "switch", "ip_address": "10.20.60.21", "status": "online"},
    ]
    for record in records:
        assert client.post("/devices", json=record).status_code == 201

    assert len(client.get("/devices?status=offline").json()) == 1
    assert len(client.get("/devices?device_type=router").json()) == 2
    assert client.get("/devices?search=Cisco").json()[0]["device_id"] == "RTR-1"
    assert len(client.get("/devices?limit=5&offset=1").json()) == 2
    assert client.get("/devices?limit=0").status_code == 422
    assert client.get("/devices?limit=101").status_code == 422
    assert client.get("/devices?offset=-1").status_code == 422