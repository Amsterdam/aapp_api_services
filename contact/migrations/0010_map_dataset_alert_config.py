from django.db import migrations, models

DATASET_LABELS = ("toilets", "taps")


def create_default_alert_configs(apps, schema_editor):
    alert_config = apps.get_model("contact", "MapDatasetAlertConfig")
    alert_config.objects.using(schema_editor.connection.alias).bulk_create(
        [
            alert_config(
                dataset_label=label,
                alerting_enabled=True,
                alert_days=7,
            )
            for label in DATASET_LABELS
        ]
    )


def remove_default_alert_configs(apps, schema_editor):
    alert_config = apps.get_model("contact", "MapDatasetAlertConfig")
    alert_config.objects.using(schema_editor.connection.alias).filter(
        dataset_label__in=DATASET_LABELS
    ).delete()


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
        migrations.RunPython(
            create_default_alert_configs,
            reverse_code=remove_default_alert_configs,
        ),
    ]
