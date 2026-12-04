from django.db import migrations, models
from django.db.models.functions import Lower


class Migration(migrations.Migration):
    dependencies = [("devices", "0004_editaccessrequest_device_id")]

    operations = [
        migrations.AddConstraint(
            model_name="device",
            constraint=models.UniqueConstraint(
                Lower("device_name"),
                Lower("device_type"),
                name="unique_device_name_per_type_ci",
            ),
        ),
    ]
