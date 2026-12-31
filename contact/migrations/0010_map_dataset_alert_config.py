from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("contact", "0009_mapdatasetsyncstate_mapmarker"),
    ]

    operations = [
        migrations.CreateModel(
            name="MapDatasetAlertConfig",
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
                ("dataset_label", models.CharField(max_length=100, unique=True)),
                ("alerting_enabled", models.BooleanField(default=True)),
                ("alert_days", models.PositiveIntegerField(default=7)),
            ],
        ),
    ]
