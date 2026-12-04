import pytest
from sqlalchemy import select

from app.db.models import UserRow
from scripts.seed_users import seed_users


def test_seed_users_is_idempotent_and_hashes_passwords(session_factory, monkeypatch):
    monkeypatch.setenv("DEMO_ADMIN_PASSWORD", "Test-Admin-Password-123!")
    monkeypatch.setenv("DEMO_VIEWER_PASSWORD", "Test-Viewer-Password-123!")

    assert seed_users() == (2, 0)
    assert seed_users() == (0, 2)

    with session_factory() as session:
        users = {user.username: user for user in session.scalars(select(UserRow)).all()}
    assert set(users) == {"Admin", "Viewer"}
    assert users["Admin"].role == "admin"
    assert users["Viewer"].role == "viewer"
    assert users["Admin"].is_active and users["Viewer"].is_active
    assert users["Admin"].hashed_password != "Test-Admin-Password-123!"
    assert users["Viewer"].hashed_password != "Test-Viewer-Password-123!"


def test_seed_users_requires_local_passwords(session_factory, monkeypatch):
    monkeypatch.delenv("DEMO_ADMIN_PASSWORD", raising=False)
    monkeypatch.setenv("DEMO_VIEWER_PASSWORD", "Test-Viewer-Password-123!")

    with pytest.raises(RuntimeError, match="DEMO_ADMIN_PASSWORD"):
        seed_users()

    with session_factory() as session:
        assert session.scalars(select(UserRow)).all() == []


def test_seed_users_requires_distinct_demo_passwords(monkeypatch):
    monkeypatch.setenv("DEMO_ADMIN_PASSWORD", "Shared-Password-123!")
    monkeypatch.setenv("DEMO_VIEWER_PASSWORD", "Shared-Password-123!")

    with pytest.raises(RuntimeError, match="different passwords"):
        seed_users()
