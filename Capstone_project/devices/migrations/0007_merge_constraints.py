from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("devices", "0005_unique_ip"),
        ("devices", "0006_device_name_constraint"),
    ]

    operations = []
