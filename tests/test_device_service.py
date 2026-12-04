from datetime import timedelta

import asyncio

import pytest

from app.models import DeviceCreate
from app.repositories.device_repository import InMemoryDeviceRepository
from app.services.probe import simulate_device_probe
from app.services.device_service import (
    DeviceAlreadyExistsError,
    DeviceNotFoundError,
    DeviceService,
)


@pytest.fixture
def setup_service():
    repository = InMemoryDeviceRepository()
    return DeviceService(repository), repository


def make_device(status="online"):
    return DeviceCreate(
        device_id="RTR-101",
        name="Branch Router",
        device_type="router",
        ip_address="192.168.10.1",
        status=status,
    )


def test_registration_and_lookup(setup_service):
    service, repository = setup_service
    registered = service.register(make_device())
    assert registered == service.get("RTR-101")
    assert service.list() == [registered]
    assert repository.list_alerts() == []


def test_duplicate_registration(setup_service):
    service, _ = setup_service
    service.register(make_device())
    with pytest.raises(DeviceAlreadyExistsError):
        service.register(make_device())


def test_missing_device(setup_service):
    service, _ = setup_service
    with pytest.raises(DeviceNotFoundError):
        service.get("missing")
    with pytest.raises(DeviceNotFoundError):
        service.update_status("missing", "offline")


def test_initial_offline_registration_has_no_alert(setup_service):
    service, repository = setup_service
    service.register(make_device("offline"))
    assert repository.list_alerts() == []


def test_offline_transition_and_repeated_update(setup_service):
    service, repository = setup_service
    service.register(make_device())
    assert service.update_status("RTR-101", "offline").status == "offline"
    alerts = repository.list_alerts()
    assert len(alerts) == 1
    assert alerts[0].device_id == "RTR-101"
    assert alerts[0].timestamp.utcoffset() == timedelta(0)
    service.update_status("RTR-101", "offline")
    assert len(repository.list_alerts()) == 1
    service.update_status("RTR-101", "online")
    service.update_status("RTR-101", "offline")
    assert len(repository.list_alerts()) == 2


def test_repository_returns_copies(setup_service):
    service, repository = setup_service
    device = service.register(make_device())
    device.status = "offline"
    assert service.get("RTR-101").status == "online"
    service.update_status("RTR-101", "offline")
    alerts = repository.list_alerts()
    alerts[0].message = "changed"
    assert repository.list_alerts()[0].message != "changed"


def test_empty_summary(setup_service):
    service, _ = setup_service
    assert service.get_device_summary().model_dump() == {
        "total_devices": 0,
        "online_count": 0,
        "offline_count": 0,
        "device_types": [],
    }


def test_populated_summary(setup_service):
    service, _ = setup_service
    service.register(make_device())
    service.register(DeviceCreate(device_id="SW-102", name="Switch", device_type="switch", ip_address="192.168.10.2"))
    service.register(DeviceCreate(device_id="RTR-103", name="Router 3", device_type="router", ip_address="192.168.10.3", status="offline"))
    assert service.get_device_summary().model_dump() == {
        "total_devices": 3,
        "online_count": 2,
        "offline_count": 1,
        "device_types": ["router", "switch"],
    }


def test_simulated_probe():
    assert asyncio.run(simulate_device_probe("RTR-101")) == {
        "device_id": "RTR-101",
        "reachable": True,
        "simulated": True,
    }