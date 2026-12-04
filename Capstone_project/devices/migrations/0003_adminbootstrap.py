from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("devices", "0002_alert")]

    operations = [
        migrations.CreateModel(
            name="AdminBootstrap",
            fields=[
                (
                    "id",
                    models.PositiveSmallIntegerField(
                        default=1, editable=False, primary_key=True, serialize=False
                    ),
                )
            ],
        ),
    ]
