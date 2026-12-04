from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("devices", "0006_device_name_constraint")]

    operations = [
        migrations.RemoveConstraint(
            model_name="device", name="unique_device_name_per_type_ci"
        ),
    ]
