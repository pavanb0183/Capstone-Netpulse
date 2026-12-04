from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from types import SimpleNamespace

from app.auth import get_current_user
from app.db.database import Base, get_session
from app.db.models import AlertRow, DeviceRow
from app.main import app


@pytest.fixture
def analytics_client(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'analytics.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    test_sessions = sessionmaker(bind=engine, class_=Session, expire_on_commit=False)

    def override_get_session():
        session = test_sessions()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    app.dependency_overrides[get_session] = override_get_session
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(username="test-viewer", role="viewer", is_active=True)
    try:
        with TestClient(app) as client:
            yield client, test_sessions
    finally:
        app.dependency_overrides.pop(get_session, None)
        app.dependency_overrides.pop(get_current_user, None)
        engine.dispose()


def test_analytics_endpoint_returns_grouped_counts_and_alert_joins(analytics_client):
    client, test_sessions = analytics_client
    now = datetime.now(timezone.utc)
    with test_sessions() as session:
        session.add_all(
            [
                DeviceRow(device_id="RTR-103", name="Repeated Router", device_type="router", ip_address="10.0.0.1", status="online"),
                DeviceRow(device_id="RTR-104", name="Quiet Router", device_type="router", ip_address="10.0.0.2", status="offline"),
                DeviceRow(device_id="SW-201", name="Core Switch", device_type="switch", ip_address="10.0.1.1", status="online"),
                DeviceRow(device_id="SRV-301", name="App Server", device_type="server", ip_address="10.0.2.1", status="offline"),
            ]
        )
        session.add_all(
            [
                AlertRow(device_id="RTR-103", message="first router alert", timestamp=now - timedelta(hours=2)),
                AlertRow(device_id="RTR-103", message="latest router alert", timestamp=now),
                AlertRow(device_id="SW-201", message="switch alert", timestamp=now - timedelta(hours=1)),
            ]
        )
        session.commit()

    response = client.get("/analytics/devices", headers={"X-Request-ID": "h7-analytics"})
    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == "h7-analytics"
    data = response.json()
    assert (data["total_devices"], data["online_count"], data["offline_count"]) == (4, 2, 2)
    assert data["devices_by_type"] == [
        {"device_type": "router", "online_count": 1, "offline_count": 1, "total_count": 2},
        {"device_type": "switch", "online_count": 1, "offline_count": 0, "total_count": 1},
        {"device_type": "server", "online_count": 0, "offline_count": 1, "total_count": 1},
    ]
    assert data["total_alerts"] == 3
    counts = {row["device_id"]: row["alert_count"] for row in data["alert_counts_per_device"]}
    assert counts == {"RTR-103": 2, "SW-201": 1, "RTR-104": 0, "SRV-301": 0}
    assert data["repeated_alert_devices"] == [
        {"device_id": "RTR-103", "device_name": "Repeated Router", "alert_count": 2}
    ]
    latest = {row["device_id"]: row["message"] for row in data["latest_alerts"]}
    assert latest == {"RTR-103": "latest router alert", "SW-201": "switch alert"}


def test_analytics_endpoint_handles_empty_database(analytics_client):
    client, _ = analytics_client
    response = client.get("/analytics/devices")
    assert response.status_code == 200
    data = response.json()
    assert data["total_devices"] == 0
    assert data["online_count"] == 0
    assert data["offline_count"] == 0
    assert data["total_alerts"] == 0
    assert data["devices_by_type"] == [
        {"device_type": "router", "online_count": 0, "offline_count": 0, "total_count": 0},
        {"device_type": "switch", "online_count": 0, "offline_count": 0, "total_count": 0},
        {"device_type": "server", "online_count": 0, "offline_count": 0, "total_count": 0},
    ]
    assert data["alert_counts_per_device"] == []
    assert data["repeated_alert_devices"] == []
    assert data["latest_alerts"] == []
