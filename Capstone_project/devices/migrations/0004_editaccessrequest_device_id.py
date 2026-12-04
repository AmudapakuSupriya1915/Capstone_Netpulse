import django.core.validators
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


def protect_new_ip_assignments(apps, schema_editor):
    if schema_editor.connection.vendor == "sqlite":
        schema_editor.execute("""CREATE TRIGGER devices_unique_ip_insert BEFORE INSERT ON devices_device
            WHEN EXISTS (SELECT 1 FROM devices_device WHERE ip_address = NEW.ip_address)
            BEGIN SELECT RAISE(ABORT, 'IP address already assigned'); END""")
        schema_editor.execute("""CREATE TRIGGER devices_unique_ip_update BEFORE UPDATE OF ip_address ON devices_device
            WHEN EXISTS (SELECT 1 FROM devices_device WHERE ip_address = NEW.ip_address AND id != NEW.id)
            BEGIN SELECT RAISE(ABORT, 'IP address already assigned'); END""")


def remove_ip_triggers(apps, schema_editor):
    if schema_editor.connection.vendor == "sqlite":
        schema_editor.execute("DROP TRIGGER IF EXISTS devices_unique_ip_insert")
        schema_editor.execute("DROP TRIGGER IF EXISTS devices_unique_ip_update")


class Migration(migrations.Migration):
    dependencies = [
        ("devices", "0003_adminbootstrap"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AlterField(
            model_name="device",
            name="device_id",
            field=models.CharField(
                max_length=20,
                unique=True,
                validators=[
                    django.core.validators.RegexValidator(
                        r"\A[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*\Z",
                        "Use letters and numbers separated by single hyphens.",
                    )
                ],
            ),
        ),
        migrations.CreateModel(
            name="EditAccessRequest",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("pending", "Pending"),
                            ("approved", "Approved"),
                            ("denied", "Denied"),
                        ],
                        default="pending",
                        max_length=10,
                    ),
                ),
                ("requested_at", models.DateTimeField(auto_now_add=True)),
                (
                    "user",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.CASCADE,
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={"ordering": ["-requested_at"]},
        ),
        migrations.RunPython(protect_new_ip_assignments, remove_ip_triggers),
    ]
