from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase


class MapDatasetAlertConfigMigrationTest(TransactionTestCase):
    migrate_from = ("contact", "0009_mapdatasetsyncstate_mapmarker")
    migrate_to = ("contact", "0010_map_dataset_alert_config")

    def test_migration_creates_empty_config_table_and_reverses_cleanly(self):
        executor = MigrationExecutor(connection)
        latest_migrations = executor.loader.graph.leaf_nodes()
        self.addCleanup(
            lambda: MigrationExecutor(connection).migrate(latest_migrations)
        )
        executor.migrate([self.migrate_from])

        executor = MigrationExecutor(connection)
        executor.migrate([self.migrate_to])
        apps = executor.loader.project_state([self.migrate_to]).apps
        alert_config = apps.get_model("contact", "MapDatasetAlertConfig")
        self.assertEqual(alert_config.objects.count(), 0)
        self.assertIn(
            "contact_mapdatasetalertconfig", connection.introspection.table_names()
        )

        MigrationExecutor(connection).migrate([self.migrate_from])
        self.assertNotIn(
            "contact_mapdatasetalertconfig", connection.introspection.table_names()
        )
