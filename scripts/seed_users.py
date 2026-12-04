import os

from sqlalchemy import select

from app.db import database, models
from app.db.models import UserRow
from app.security import hash_password

MIN_PASSWORD_LENGTH = 8
DEMO_USERS = (
    ("Admin", "admin", "DEMO_ADMIN_PASSWORD"),
    ("Viewer", "viewer", "DEMO_VIEWER_PASSWORD"),
)


def _configured_password(environment_name: str) -> str:
    password = os.getenv(environment_name, "")
    if len(password) < MIN_PASSWORD_LENGTH:
        raise RuntimeError(
            f"Set {environment_name} locally to a password of at least "
            f"{MIN_PASSWORD_LENGTH} characters."
        )
    return password


def seed_users() -> tuple[int, int]:
    passwords = {
        environment_name: _configured_password(environment_name)
        for _, _, environment_name in DEMO_USERS
    }
    if len(set(passwords.values())) != len(passwords):
        raise RuntimeError(
            "Use different passwords for the demo admin and viewer accounts."
        )
    models.Base.metadata.create_all(bind=database.engine)
    database.ensure_device_location_column()
    created = 0
    skipped = 0
    with database.SessionLocal.begin() as session:
        for username, role, environment_name in DEMO_USERS:
            existing = session.scalar(
                select(UserRow).where(UserRow.username == username)
            )
            if existing is not None:
                skipped += 1
                continue
            session.add(
                UserRow(
                    username=username,
                    role=role,
                    hashed_password=hash_password(passwords[environment_name]),
                    is_active=True,
                )
            )
            created += 1
    return created, skipped


if __name__ == "__main__":
    created, skipped = seed_users()
    print(f"Created: {created}; skipped: {skipped}")
