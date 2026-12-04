from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app import config
from app.db.models import UserRow
from app.main import app
from app.schemas import UserResponse
from app.security import create_access_token, hash_password

ADMIN_PASSWORD = "Test-Admin-Password-123!"
VIEWER_PASSWORD = "Test-Viewer-Password-123!"


@pytest.fixture
def auth_client(override_session, session_factory, admin_password_hash):
    with session_factory.begin() as session:
        session.add_all(
            [
                UserRow(
                    username="Admin",
                    hashed_password=admin_password_hash,
                    role="admin",
                ),
                UserRow(
                    username="Viewer",
                    hashed_password=hash_password(VIEWER_PASSWORD),
                    role="viewer",
                ),
                UserRow(
                    username="Inactive",
                    hashed_password=hash_password(VIEWER_PASSWORD),
                    role="admin",
                    is_active=False,
                ),
            ]
        )
    with TestClient(app) as client:
        yield client


def bearer(client: TestClient, username: str, password: str) -> str:
    response = client.post(
        "/auth/login", json={"username": username, "password": password}
    )
    assert response.status_code == 200
    return response.json()["access_token"]


def test_login_returns_short_lived_token_and_safe_profile(auth_client):
    response = auth_client.post(
        "/auth/login", json={"username": "Admin", "password": ADMIN_PASSWORD}
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["token_type"] == "bearer"
    assert payload["expires_in"] == 1800
    assert "hashed_password" not in payload

    auth_client.headers["Authorization"] = f"Bearer {payload['access_token']}"
    profile = auth_client.get("/auth/me")
    assert profile.status_code == 200
    assert profile.json()["username"] == "Admin"
    assert profile.json()["role"] == "admin"
    assert profile.json()["created_at"].endswith("Z")
    assert "hashed_password" not in profile.json()


def test_public_registration_creates_viewer_without_role_escalation(
    auth_client, session_factory
):
    request = {
        "username": "NewViewer",
        "password": "New-Viewer-Password-123!",
    }
    elevated = auth_client.post("/auth/register", json={**request, "role": "admin"})
    assert elevated.status_code == 422

    response = auth_client.post("/auth/register", json=request)
    assert response.status_code == 201
    assert response.json()["username"] == "NewViewer"
    assert response.json()["role"] == "viewer"
    assert "hashed_password" not in response.json()

    with session_factory() as session:
        user = session.scalar(select(UserRow).where(UserRow.username == "NewViewer"))
        assert user is not None
        assert user.role == "viewer" and user.is_active
        assert user.hashed_password != request["password"]

    token = bearer(auth_client, "NewViewer", request["password"])
    headers = {"Authorization": f"Bearer {token}"}
    assert auth_client.get("/devices", headers=headers).status_code == 200
    assert auth_client.post(
        "/devices",
        json={
            "device_id": "RTR-NEW",
            "name": "New Router",
            "device_type": "router",
            "ip_address": "192.168.10.99",
        },
        headers=headers,
    ).status_code == 403


def test_registration_rejects_duplicate_username_and_short_password(auth_client):
    response = auth_client.post(
        "/auth/register",
        json={"username": "Admin", "password": "Different-Password-123!"},
    )
    assert response.status_code == 409
    assert auth_client.post(
        "/auth/register", json={"username": "ShortPassword", "password": "short"}
    ).status_code == 422


@pytest.mark.parametrize(
    ("username", "password"),
    [("missing", "incorrect"), ("Viewer", "incorrect")],
)
def test_invalid_credentials_are_generic_and_unauthorized(
    auth_client, username, password
):
    response = auth_client.post(
        "/auth/login", json={"username": username, "password": password}
    )
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"
    assert response.json() == {"detail": "Invalid username or password."}


def test_protected_data_routes_require_bearer_token(auth_client):
    for path in ("/devices", "/devices/summary", "/alerts"):
        response = auth_client.get(path, headers={})
        assert response.status_code == 401
        assert response.headers["www-authenticate"] == "Bearer"
    assert auth_client.get("/health").status_code == 200
    assert auth_client.get("/docs").status_code == 200


def test_expired_and_tampered_tokens_are_rejected(auth_client):
    now = datetime.now(UTC)
    expired = jwt.encode(
        {
            "sub": "Admin",
            "iat": now - timedelta(minutes=2),
            "exp": now - timedelta(minutes=1),
        },
        config.JWT_SECRET_KEY,
        algorithm="HS256",
    )
    valid = create_access_token("Admin")
    tampered = f"{valid[:-1]}{'a' if valid[-1] != 'a' else 'b'}"
    for token in (expired, tampered):
        response = auth_client.get(
            "/auth/me", headers={"Authorization": f"Bearer {token}"}
        )
        assert response.status_code == 401
        assert response.headers["www-authenticate"] == "Bearer"


def test_tokens_require_claims_and_fixed_algorithm(auth_client):
    now = datetime.now(UTC)
    payload = {
        "sub": "Admin",
        "iat": now,
        "exp": now + timedelta(minutes=5),
    }
    invalid_tokens = []
    for missing_claim in ("sub", "iat", "exp"):
        incomplete_payload = payload.copy()
        incomplete_payload.pop(missing_claim)
        invalid_tokens.append(
            jwt.encode(incomplete_payload, config.JWT_SECRET_KEY, algorithm="HS256")
        )
    invalid_tokens.append(
        jwt.encode(payload, config.JWT_SECRET_KEY, algorithm="HS512")
    )

    for token in invalid_tokens:
        response = auth_client.get(
            "/auth/me", headers={"Authorization": f"Bearer {token}"}
        )
        assert response.status_code == 401
        assert response.headers["www-authenticate"] == "Bearer"


def test_inactive_user_is_rejected(auth_client):
    token = create_access_token("Inactive")
    response = auth_client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401


def test_deleted_user_is_rejected(auth_client, session_factory):
    token = create_access_token("Viewer")
    with session_factory.begin() as session:
        session.delete(session.query(UserRow).filter_by(username="Viewer").one())
    response = auth_client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401


def test_malformed_password_hash_fails_closed():
    from app.security import verify_password

    assert not verify_password("not-the-password", "not-an-argon2-hash")


def test_viewer_can_read_but_cannot_write(auth_client):
    token = bearer(auth_client, "Viewer", VIEWER_PASSWORD)
    headers = {"Authorization": f"Bearer {token}"}
    device = {
        "device_id": "RTR-101",
        "name": "Branch Router",
        "device_type": "router",
        "ip_address": "192.168.10.1",
        "location": "Chennai",
    }
    assert auth_client.get("/devices", headers=headers).status_code == 200
    assert auth_client.get("/alerts", headers=headers).status_code == 200
    assert auth_client.post("/devices", json=device, headers=headers).status_code == 403
    admin = bearer(auth_client, "Admin", ADMIN_PASSWORD)
    created = auth_client.post(
        "/devices",
        json=device,
        headers={"Authorization": f"Bearer {admin}"},
    )
    assert created.status_code == 201
    update = auth_client.patch(
        "/devices/RTR-101/status",
        json={"status": "offline"},
        headers=headers,
    )
    assert update.status_code == 403
    edit = auth_client.put(
        "/devices/RTR-101",
        json={
            "name": "Updated Router",
            "device_type": "router",
            "ip_address": "192.168.10.1",
            "location": "Chennai",
        },
        headers=headers,
    )
    assert edit.status_code == 403


def test_admin_can_register_and_update_device(auth_client):
    token = bearer(auth_client, "Admin", ADMIN_PASSWORD)
    headers = {"Authorization": f"Bearer {token}"}
    device = {
        "device_id": "RTR-101",
        "name": "Branch Router",
        "device_type": "router",
        "ip_address": "192.168.10.1",
        "location": "Chennai",
    }
    created = auth_client.post("/devices", json=device, headers=headers)
    assert created.status_code == 201
    assert created.json()["location"] == "Chennai"
    updated = auth_client.put(
        "/devices/RTR-101",
        json={
            "name": "Updated Router",
            "device_type": "router",
            "ip_address": "192.168.10.1",
            "location": "Bengaluru",
        },
        headers=headers,
    )
    assert updated.status_code == 200
    assert updated.json()["location"] == "Bengaluru"
    changed = auth_client.patch(
        "/devices/RTR-101/status",
        json={"status": "offline"},
        headers=headers,
    )
    assert changed.status_code == 200
    assert changed.json()["status"] == "offline"


def test_admin_cannot_assign_duplicate_ip_on_create_or_edit(auth_client):
    token = bearer(auth_client, "Admin", ADMIN_PASSWORD)
    headers = {"Authorization": f"Bearer {token}"}
    first = {
        "device_id": "RTR-101",
        "name": "First Router",
        "device_type": "router",
        "ip_address": "192.168.10.1",
        "location": "Chennai",
    }
    assert auth_client.post("/devices", json=first, headers=headers).status_code == 201
    second = {
        **first,
        "device_id": "RTR-102",
        "name": "Second Router",
        "ip_address": "192.168.10.2",
    }
    assert auth_client.post("/devices", json=second, headers=headers).status_code == 201
    duplicate = {**first, "device_id": "RTR-103", "name": "Third Router"}
    assert (
        auth_client.post("/devices", json=duplicate, headers=headers).status_code == 409
    )
    edit = auth_client.put(
        "/devices/RTR-101",
        json={
            "name": "First Router",
            "device_type": "router",
            "ip_address": "192.168.10.2",
            "location": "Chennai",
        },
        headers=headers,
    )
    assert edit.status_code == 409


def test_current_role_is_read_from_database(auth_client, session_factory):
    token = bearer(auth_client, "Viewer", VIEWER_PASSWORD)
    with session_factory.begin() as session:
        session.query(UserRow).filter_by(username="Viewer").one().role = "admin"
    response = auth_client.post(
        "/devices",
        json={
            "device_id": "RTR-101",
            "name": "Branch Router",
            "device_type": "router",
            "ip_address": "192.168.10.1",
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 201


def test_security_headers_and_local_cors(auth_client):
    response = auth_client.get("/health")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    preflight = auth_client.options(
        "/devices",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "authorization",
        },
    )
    assert preflight.status_code == 200
    assert preflight.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_user_rows_have_unique_names_and_safe_output(session_factory):
    with session_factory.begin() as session:
        user = UserRow(
            username="OnlyOnce",
            hashed_password=hash_password("Test-Password-123!"),
            role="viewer",
        )
        session.add(user)
        session.flush()
        assert user.hashed_password != "Test-Password-123!"
        profile = UserResponse.model_validate(user)
        assert profile.username == "OnlyOnce"
        assert "hashed_password" not in profile.model_dump()
        with pytest.raises(IntegrityError), session.begin_nested():
            session.add(
                UserRow(
                    username="OnlyOnce",
                    hashed_password=hash_password("Another-Password-123!"),
                    role="viewer",
                )
            )
            session.flush()
