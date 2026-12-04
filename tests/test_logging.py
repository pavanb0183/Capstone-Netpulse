import json
import re

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from types import SimpleNamespace

from app.auth import get_current_user
from app.db.database import Base, get_session
from app.logging_config import configure_logging, redact_sensitive_fields
from app.main import app


@pytest.fixture
def tracing_client(tmp_path):
    configure_logging()
    engine = create_engine(
        f"sqlite:///{tmp_path / 'trace.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)

    def override_get_session():
        with Session(engine, expire_on_commit=False) as session:
            try:
                yield session
                session.commit()
            except Exception:
                session.rollback()
                raise

    app.dependency_overrides[get_session] = override_get_session
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(username="trace-admin", role="admin", is_active=True)
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()
    engine.dispose()


def test_generated_and_supplied_request_ids(tracing_client):
    generated = tracing_client.get("/health")
    request_id = generated.headers["X-Request-ID"]
    assert re.fullmatch(r"[A-Za-z0-9_-]{1,64}", request_id)

    supplied = tracing_client.get("/health", headers={"X-Request-ID": "lab-trace-101"})
    assert supplied.headers["X-Request-ID"] == "lab-trace-101"


def test_invalid_request_id_is_replaced(tracing_client):
    response = tracing_client.get("/health", headers={"X-Request-ID": "bad value with spaces"})
    request_id = response.headers["X-Request-ID"]
    assert request_id != "bad value with spaces"
    assert re.fullmatch(r"[A-Za-z0-9_-]{1,64}", request_id)


def test_trace_workflow_and_duplicate_alert(tracing_client):
    device = {
        "device_id": "RTR-401",
        "name": "Branch Router",
        "device_type": "router",
        "ip_address": "192.168.10.41",
        "status": "online",
    }
    assert tracing_client.post("/devices", json=device, headers={"X-Request-ID": "lab-trace-401"}).status_code == 201

    response = tracing_client.patch(
        "/devices/RTR-401/status",
        json={"status": "offline"},
        headers={"X-Request-ID": "lab-trace-401"},
    )
    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == "lab-trace-401"

    tracing_client.patch("/devices/RTR-401/status", json={"status": "offline"}, headers={"X-Request-ID": "lab-trace-401"})
    alerts = tracing_client.get("/alerts", headers={"X-Request-ID": "lab-trace-401"}).json()
    assert len([alert for alert in alerts if alert["device_id"] == "RTR-401"]) == 1


def test_redaction_masks_fake_token():
    event = redact_sensitive_fields(None, "info", {
        "event": "test_event",
        "device_id": "RTR-TEST",
        "token": "DEMO-DO-NOT-USE",
    })
    assert event["token"] == "***"
    assert event["device_id"] == "RTR-TEST"
    assert "DEMO-DO-NOT-USE" not in json.dumps(event)


def test_unknown_device_404_and_request_completion(tracing_client, caplog):
    response = tracing_client.get("/devices/unknown-404", headers={"X-Request-ID": "lab-trace-301"})
    assert response.status_code == 404
    assert response.headers["X-Request-ID"] == "lab-trace-301"

    output = caplog.text
    assert "lab-trace-301" in output
    assert "domain_error" in output
    assert "request_completed" in output
