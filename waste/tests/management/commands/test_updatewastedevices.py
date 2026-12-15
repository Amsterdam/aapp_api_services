from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.test import SimpleTestCase

from waste.services.waste_device_update import WasteDeviceUpdateResult


class UpdateWasteDevicesCommandTest(SimpleTestCase):
    @patch("waste.management.commands.updatewastedevices.WasteDeviceUpdateService")
    def test_command_reports_summary_and_returns_after_handled_failures(
        self, service_class
    ):
        service_class.return_value.update_all.return_value = WasteDeviceUpdateResult(
            unique_bags=3,
            successful=1,
            failed=2,
            skipped=0,
            devices_updated=4,
        )
        output = StringIO()

        call_command("updatewastedevices", stdout=output)

        service_class.assert_called_once_with()
        self.assertIn("3 unique BAG IDs", output.getvalue())
        self.assertIn("1 updated, 2 failed", output.getvalue())
        self.assertIn("4 device rows updated", output.getvalue())
