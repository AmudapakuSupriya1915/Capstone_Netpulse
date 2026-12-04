from sqlalchemy import create_engine, inspect, text

from app.db import database, models


def test_existing_device_rows_are_preserved_when_location_column_is_added(
    tmp_path, monkeypatch
):
    engine = create_engine(f"sqlite:///{tmp_path / 'legacy.db'}")
    with engine.begin() as connection:
        connection.execute(
            text(
                "CREATE TABLE devices (device_id VARCHAR PRIMARY KEY, name VARCHAR NOT NULL, "
                "device_type VARCHAR NOT NULL, ip_address VARCHAR NOT NULL, status VARCHAR NOT NULL)"
            )
        )
        connection.execute(
            text(
                "INSERT INTO devices (device_id, name, device_type, ip_address, status) "
                "VALUES ('RTR-OLD', 'Existing Router', 'router', '192.168.10.1', 'online')"
            )
        )
    monkeypatch.setattr(database, "engine", engine)

    database.ensure_device_location_column()

    with engine.connect() as connection:
        row = connection.execute(
            text("SELECT device_id, name, location FROM devices")
        ).one()
    assert row == ("RTR-OLD", "Existing Router", "Unspecified")
    engine.dispose()


def test_startup_adds_user_table_without_replacing_devices_or_alerts(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'existing.db'}")
    with engine.begin() as connection:
        connection.execute(
            text(
                "CREATE TABLE devices (device_id VARCHAR PRIMARY KEY, name VARCHAR NOT NULL, "
                "device_type VARCHAR NOT NULL, ip_address VARCHAR NOT NULL, status VARCHAR NOT NULL)"
            )
        )
        connection.execute(
            text(
                "CREATE TABLE alerts (id INTEGER PRIMARY KEY, device_id VARCHAR NOT NULL, "
                "message VARCHAR NOT NULL, timestamp DATETIME NOT NULL)"
            )
        )
        connection.execute(
            text(
                "INSERT INTO devices (device_id, name, device_type, ip_address, status) "
                "VALUES ('RTR-OLD', 'Existing Router', 'router', '192.168.10.1', 'online')"
            )
        )
        connection.execute(
            text(
                "INSERT INTO alerts (id, device_id, message, timestamp) "
                "VALUES (1, 'RTR-OLD', 'Existing alert', '2025-01-01 00:00:00')"
            )
        )
    monkeypatch.setattr(database, "engine", engine)

    models.Base.metadata.create_all(bind=engine)
    database.ensure_device_location_column()

    with engine.connect() as connection:
        device = connection.execute(
            text("SELECT device_id, name, location FROM devices")
        ).one()
        alert = connection.execute(
            text("SELECT id, device_id, message FROM alerts")
        ).one()
        assert inspect(connection).has_table("users")
    assert device == ("RTR-OLD", "Existing Router", "Unspecified")
    assert alert == (1, "RTR-OLD", "Existing alert")
    engine.dispose()
