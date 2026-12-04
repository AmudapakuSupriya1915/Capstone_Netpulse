from django.core.management.base import BaseCommand

from devices.models import Device, location_code

DEVICES = [
    ("RTR-101", "Chennai Core Router", "Router", "192.168.60.11", "Online", "Chennai"),
    (
        "RTR-102",
        "Bengaluru Branch Router",
        "Router",
        "192.168.60.12",
        "Offline",
        "Bengaluru",
    ),
    (
        "RTR-103",
        "Hyderabad Edge Router",
        "Router",
        "192.168.60.13",
        "Online",
        "Hyderabad",
    ),
    (
        "RTR-104",
        "Coimbatore Office Router",
        "Router",
        "192.168.60.14",
        "Online",
        "Coimbatore",
    ),
    ("RTR-105", "Mumbai Lab Router", "Router", "192.168.60.15", "Offline", "Mumbai"),
    ("SW-201", "Chennai Core Switch", "Switch", "10.20.60.21", "Online", "Chennai"),
    (
        "SW-202",
        "Bengaluru Floor Switch",
        "Switch",
        "10.20.60.22",
        "Online",
        "Bengaluru",
    ),
    (
        "SW-203",
        "Hyderabad Branch Switch",
        "Switch",
        "10.20.60.23",
        "Offline",
        "Hyderabad",
    ),
    (
        "SW-204",
        "Coimbatore Lab Switch",
        "Switch",
        "10.20.60.24",
        "Online",
        "Coimbatore",
    ),
    ("SW-205", "Mumbai Access Switch", "Switch", "10.20.60.25", "Online", "Mumbai"),
    ("SRV-301", "Chennai App Server", "Server", "172.16.60.31", "Online", "Chennai"),
    (
        "SRV-302",
        "Bengaluru Database Server",
        "Server",
        "172.16.60.32",
        "Online",
        "Bengaluru",
    ),
    (
        "SRV-303",
        "Hyderabad Backup Server",
        "Server",
        "172.16.60.33",
        "Offline",
        "Hyderabad",
    ),
    (
        "SRV-304",
        "Coimbatore File Server",
        "Server",
        "172.16.60.34",
        "Online",
        "Coimbatore",
    ),
    (
        "SRV-305",
        "Mumbai Monitoring Server",
        "Server",
        "172.16.60.35",
        "Online",
        "Mumbai",
    ),
]


class Command(BaseCommand):
    help = "Seed the NetPulse database with 15 idempotent demo devices."

    def handle(self, *args, **options):
        created_count = 0
        existing_count = 0

        for device_id, name, device_type, ip, status, location in DEVICES:
            if Device.objects.filter(device_id__iexact=device_id).exists():
                existing_count += 1
                continue
            if (
                Device.objects.filter(ip_address=ip)
                .exclude(device_id=device_id)
                .exists()
            ):
                existing_count += 1
                continue
            device_id = f"{location_code(location).upper()}-{device_id}"
            _, created = Device.objects.get_or_create(
                device_id=device_id,
                defaults={
                    "device_name": name,
                    "device_type": device_type,
                    "ip_address": ip,
                    "status": status,
                    "location": location,
                },
            )
            if created:
                created_count += 1
            else:
                existing_count += 1

        self.stdout.write(self.style.SUCCESS(f"Created: {created_count}"))
        self.stdout.write(f"Existing: {existing_count}")
        self.stdout.write(f"Current total: {Device.objects.count()}")
