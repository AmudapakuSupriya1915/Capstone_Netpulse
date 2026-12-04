import sqlite3
from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils.dateparse import parse_datetime
from django.utils.timezone import is_naive, make_aware

from devices.models import Alert, Device


class Command(BaseCommand):
    help = "Import devices and alerts from a FastAPI NetPulse SQLite database without overwriting existing records."

    def add_arguments(self, parser):
        parser.add_argument(
            "database", help="Path to the existing FastAPI SQLite database"
        )
        parser.add_argument(
            "--location", default="Unspecified", help="Location for imported devices"
        )

    def handle(self, *args, **options):
        path = Path(options["database"]).expanduser().resolve()
        if not path.is_file():
            raise CommandError("Source database does not exist.")
        try:
            with sqlite3.connect(path.as_uri() + "?mode=ro", uri=True) as source:
                devices = source.execute(
                    "SELECT device_id, name, device_type, ip_address, status FROM devices"
                ).fetchall()
                alerts = source.execute(
                    "SELECT device_id, message, timestamp FROM alerts"
                ).fetchall()
        except sqlite3.Error as error:
            raise CommandError(
                f"Could not read the source database: {error}"
            ) from error
        created = skipped = imported_alerts = 0
        with transaction.atomic():
            for device_id, name, device_type, ip_address, status in devices:
                if Device.objects.filter(device_id__iexact=device_id).exists():
                    skipped += 1
                    continue
                device = Device(
                    device_id=device_id,
                    device_name=name,
                    device_type=device_type.title(),
                    ip_address=ip_address,
                    status=status.title(),
                    location=options["location"],
                )
                try:
                    Device._meta.get_field("device_id").clean(device.device_id, device)
                    device._allow_legacy_id = True
                    device.full_clean()
                except ValidationError:
                    skipped += 1
                    continue
                device.save()
                created += 1
            for device_id, message, timestamp in alerts:
                parsed = parse_datetime(timestamp)
                if not parsed or len(device_id) > 20 or len(message) > 200:
                    continue
                if is_naive(parsed):
                    parsed = make_aware(parsed)
                if not Alert.objects.filter(
                    device_id=device_id, message=message, timestamp=parsed
                ).exists():
                    alert = Alert.objects.create(device_id=device_id, message=message)
                    Alert.objects.filter(pk=alert.pk).update(timestamp=parsed)
                    imported_alerts += 1
        self.stdout.write(
            f"Imported {created} devices and {imported_alerts} alerts; skipped {skipped} devices."
        )
