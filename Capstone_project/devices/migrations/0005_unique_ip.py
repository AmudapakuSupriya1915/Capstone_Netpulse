from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("devices", "0004_editaccessrequest_device_id")]

    operations = [
        migrations.AlterField(
            model_name="device",
            name="ip_address",
            field=models.GenericIPAddressField(protocol="IPv4", unique=True),
        ),
    ]
