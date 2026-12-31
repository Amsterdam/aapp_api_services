from importlib import import_module
from unittest.mock import patch

from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase

from contact.services.map_data_sync import DEFAULT_DATASETS, DatasetConfig


class MapDatasetAlertConfigMigrationTest(TransactionTestCase):
    migrate_from = ("contact", "0009_mapdatasetsyncstate_mapmarker")
    migrate_to = ("contact", "0010_map_dataset_alert_config")

    def test_defaults_follow_supported_datasets_and_reverse_cleanly(self):
        executor = MigrationExecutor(connection)
        latest_migrations = executor.loader.graph.leaf_nodes()
        self.addCleanup(
            lambda: MigrationExecutor(connection).migrate(latest_migrations)
        )
        executor.migrate([self.migrate_from])
        datasets = (
            *DEFAULT_DATASETS,
            DatasetConfig("migration-test", "https://example.com", lambda: []),
        )

        with patch("contact.services.map_data_sync.DEFAULT_DATASETS", datasets):
            executor = MigrationExecutor(connection)
            executor.migrate([self.migrate_to])
            apps = executor.loader.project_state([self.migrate_to]).apps
            alert_config = apps.get_model("contact", "MapDatasetAlertConfig")
            self.assertCountEqual(
                alert_config.objects.values_list(
                    "dataset_label", "alerting_enabled", "alert_days"
                ),
                [(dataset.label, True, 7) for dataset in datasets],
            )

            alert_config.objects.create(dataset_label="unrelated")
            migration = import_module(
                "contact.migrations.0010_map_dataset_alert_config"
            )
            with connection.schema_editor() as schema_editor:
                migration.remove_default_alert_configs(apps, schema_editor)
            self.assertEqual(
                list(alert_config.objects.values_list("dataset_label", flat=True)),
                ["unrelated"],
            )
            MigrationExecutor(connection).migrate([self.migrate_from])

        self.assertNotIn(
            "contact_mapdatasetalertconfig", connection.introspection.table_names()
        )
