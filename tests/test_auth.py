from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.config import JWT_ALGORITHM, JWT_ISSUER, JWT_SECRET_KEY
from app.db.database import Base, get_session
from app.db.models import DeviceRow, UserRow
from app.main import app
from app.security import create_access_token, hash_password


@pytest.fixture
def auth_client(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'auth.db'}",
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
    with Session(engine) as session:
        session.add_all(
            [
                UserRow(username="admin-test", hashed_password=hash_password("Admin-Test-Password-123!"), role="admin"),
                UserRow(username="viewer-test", hashed_password=hash_password("Viewer-Test-Password-123!"), role="viewer"),
                UserRow(username="inactive-test", hashed_password=hash_password("Inactive-Test-Password-123!"), role="admin", is_active=False),
            ]
        )
        session.add(DeviceRow(device_id="RTR-TEST", name="Test Router", device_type="router", ip_address="192.0.2.10", status="online"))
        session.commit()

    try:
        with TestClient(app) as client:
            yield client, engine
    finally:
        app.dependency_overrides.pop(get_session, None)
        engine.dispose()


def login(client, username="admin-test", password="Admin-Test-Password-123!"):
    return client.post("/auth/login", json={"username": username, "password": password})


def test_login_profile_hash_privacy_and_public_health(auth_client):
    client, _ = auth_client
    assert client.get("/health").status_code == 200
    response = login(client)
    assert response.status_code == 200
    token = response.json()["access_token"]
    assert response.json()["token_type"] == "bearer"
    assert response.json()["expires_in"] == 1800

    profile = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert profile.status_code == 200
    assert profile.json()["username"] == "admin-test"
    assert profile.json()["role"] == "admin"
    assert "hashed_password" not in profile.json()
    assert "password" not in profile.json()


def test_invalid_credentials_are_generic_and_bearer_challenged(auth_client):
    client, _ = auth_client
    unknown = login(client, "unknown-user", "Wrong-Password-123!")
    wrong_password = login(client, "admin-test", "Wrong-Password-123!")
    inactive = login(client, "inactive-test", "Inactive-Test-Password-123!")
    assert unknown.status_code == wrong_password.status_code == inactive.status_code == 401
    assert unknown.json() == wrong_password.json() == inactive.json()
    assert unknown.headers["WWW-Authenticate"] == "Bearer"


def test_missing_tampered_expired_and_malformed_tokens_return_401(auth_client):
    client, engine = auth_client
    missing = client.get("/devices")
    assert missing.status_code == 401
    assert missing.headers["WWW-Authenticate"] == "Bearer"

    with Session(engine) as session:
        admin_id = session.query(UserRow.id).filter_by(username="admin-test").scalar()
    valid_token = create_access_token(str(admin_id))
    tampered = valid_token[:-2] + "xx"
    expired = jwt.encode(
        {
            "sub": str(admin_id),
            "iss": JWT_ISSUER,
            "iat": datetime.now(timezone.utc) - timedelta(hours=1),
            "exp": datetime.now(timezone.utc) - timedelta(minutes=1),
        },
        JWT_SECRET_KEY,
        algorithm=JWT_ALGORITHM,
    )
    malformed_cases = ["not-a-token", tampered, expired]
    for token in malformed_cases:
        response = client.get("/devices", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 401
        assert response.headers["WWW-Authenticate"] == "Bearer"


def test_inactive_or_deleted_user_invalidates_existing_token(auth_client):
    client, engine = auth_client
    with Session(engine) as session:
        user = session.query(UserRow).filter_by(username="admin-test").one()
        token = create_access_token(str(user.id))
        user.is_active = False
        session.commit()
    assert client.get("/devices", headers={"Authorization": f"Bearer {token}"}).status_code == 401

    with Session(engine) as session:
        session.query(UserRow).filter_by(username="admin-test").delete()
        session.commit()
    assert client.get("/devices", headers={"Authorization": f"Bearer {token}"}).status_code == 401

    with Session(engine) as session:
        session.add(UserRow(username="admin-test", hashed_password=hash_password("Replacement-Password-123!"), role="admin"))
        session.commit()
    assert client.get("/devices", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_viewer_reads_but_cannot_write_and_admin_can_write(auth_client):
    client, _ = auth_client
    viewer_token = login(client, "viewer-test", "Viewer-Test-Password-123!").json()["access_token"]
    viewer_headers = {"Authorization": f"Bearer {viewer_token}"}
    assert client.get("/devices", headers=viewer_headers).status_code == 200
    assert client.get("/alerts", headers=viewer_headers).status_code == 200
    assert client.get("/analytics/devices", headers=viewer_headers).status_code == 200
    device = {
        "device_id": "RTR-VIEWER",
        "name": "Viewer Attempt",
        "device_type": "router",
        "ip_address": "192.0.2.20",
        "status": "online",
    }
    assert client.post("/devices", json=device, headers=viewer_headers).status_code == 403
    assert client.patch("/devices/RTR-TEST/status", json={"status": "offline"}, headers=viewer_headers).status_code == 403

    admin_token = login(client).json()["access_token"]
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    assert client.post("/devices", json=device, headers=admin_headers).status_code == 201
    updated = client.patch("/devices/RTR-TEST/status", json={"status": "offline"}, headers=admin_headers)
    assert updated.status_code == 200
    assert updated.json()["status"] == "offline"


def test_authenticated_validation_cors_and_security_headers(auth_client):
    client, _ = auth_client
    token = login(client).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    invalid = client.patch("/devices/RTR-TEST/status", json={"status": "unknown"}, headers=headers)
    assert invalid.status_code == 422

    response = client.get("/health", headers={"Origin": "http://localhost:5173"})
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"

    preflight = client.options(
        "/devices",
        headers={
            "Origin": "http://127.0.0.1:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization,content-type,x-request-id",
        },
    )
    assert preflight.status_code == 200
    assert preflight.headers["access-control-allow-origin"] == "http://127.0.0.1:5173"


def test_malformed_stored_hash_fails_safely(auth_client):
    client, engine = auth_client
    with Session(engine) as session:
        user = session.query(UserRow).filter_by(username="admin-test").one()
        user.hashed_password = "not-a-valid-argon2-hash"
        session.commit()
    response = login(client, "admin-test", "Admin-Test-Password-123!")
    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid username or password"}


def test_user_uniqueness_and_safe_response_schema(auth_client):
    client, engine = auth_client
    from app.schemas import UserResponse

    assert "hashed_password" not in UserResponse.model_fields
    with Session(engine) as session:
        session.add(UserRow(username="admin-test", hashed_password=hash_password("Duplicate-Password-123!"), role="viewer"))
        with pytest.raises(Exception):
            session.commit()
        session.rollback()
        assert session.query(UserRow).filter_by(username="admin-test").count() == 1