from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.test import SimpleTestCase

from waste.exceptions import WasteGuideException


class UpdateWasteDevicesCommandTest(SimpleTestCase):
    def test_command_continues_after_a_batch_fetch_failure(self):
        bag_ids = ["bag-1", "bag-2"]
        second_batch_records = {
            "bag-2": [
                {
                    "code": "rest",
                    "route_name": "Route 2",
                    "postal_code": "1011AA",
                }
            ]
        }

        with (
            patch("waste.management.commands.updatewastedevices.BATCH_SIZE", 1),
            patch(
                "waste.management.commands.updatewastedevices.waste_device_service"
            ) as device_service,
            patch(
                "waste.management.commands.updatewastedevices.WasteDeviceUpdateService"
            ) as update_service_class,
            patch(
                "waste.management.commands.updatewastedevices.WasteDeviceService.update_rows_by_bag_nummeraanduiding_id",
                return_value=1,
            ) as update_rows,
        ):
            device_service.get_unique_bag_nummeraanduiding_ids.return_value = bag_ids
            device_service.get_rows_queryset.return_value.count.return_value = 2
            update_service_class.return_value.get_validated_data_for_bag_ids.side_effect = [
                WasteGuideException(),
                second_batch_records,
            ]

            with self.assertLogs(
                "waste.management.commands.updatewastedevices", level="INFO"
            ) as logs:
                call_command("updatewastedevices", stdout=StringIO())

        self.assertEqual(
            update_service_class.return_value.get_validated_data_for_bag_ids.call_count,
            2,
        )
        update_rows.assert_called_once()
        self.assertIn("'successful': 1", logs.output[-1])
        self.assertIn("'failed': 1", logs.output[-1])
        self.assertIn("'processed': 2", logs.output[-1])
