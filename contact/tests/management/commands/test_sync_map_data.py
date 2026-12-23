from unittest.mock import patch

from django.core.management import call_command
from django.test import SimpleTestCase


class SyncMapDataCommandTest(SimpleTestCase):
    @patch("contact.management.commands.sync_map_data.sync_map_data")
    def test_command_invokes_configured_dataset_runner(self, sync_map_data):
        call_command("sync_map_data")

        sync_map_data.assert_called_once_with()
