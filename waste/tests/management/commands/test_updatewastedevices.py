from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase
from model_bakery import baker

from notification.models.waste_guide_models import WasteDevice
from waste.exceptions import WasteGuideException


class UpdateWasteDevicesCommandTest(TestCase):
    databases = {"default", "notification"}

    def test_success(self):
        baker.make(WasteDevice, bag_nummeraanduiding_id="bag-1")

        with patch(
            "waste.management.commands.updatewastedevices.WasteDeviceUpdateService"
        ) as update_service_class:
            update_service_class.return_value.get_validated_data_for_bag_ids.return_value = {
                "bag-1": [
                    {
                        "code": "rest",
                        "route_name": "Route 1",
                        "postal_code": "1011AA",
                    }
                ]
            }

            with self.assertLogs(
                "waste.management.commands.updatewastedevices", level="INFO"
            ) as logs:
                call_command("updatewastedevices")

        self.assertIn("'successful': 1", logs.output[-1])
        self.assertIn("'failed': 0", logs.output[-1])
        self.assertIn("'processed': 1", logs.output[-1])

    def test_command_continues_after_a_batch_fetch_failure(self):
        baker.make(WasteDevice, bag_nummeraanduiding_id="bag-1")
        baker.make(WasteDevice, bag_nummeraanduiding_id="bag-2")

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
                "waste.management.commands.updatewastedevices.WasteDeviceUpdateService"
            ) as update_service_class,
            patch(
                "waste.management.commands.updatewastedevices.WasteDeviceService.update_rows_by_bag_nummeraanduiding_id",
                return_value=1,
            ) as update_rows,
        ):
            update_service_class.return_value.get_validated_data_for_bag_ids.side_effect = [
                WasteGuideException(),
                second_batch_records,
            ]
            with self.assertLogs(
                "waste.management.commands.updatewastedevices", level="INFO"
            ) as logs:
                call_command("updatewastedevices")

        self.assertEqual(
            update_service_class.return_value.get_validated_data_for_bag_ids.call_count,
            2,
        )
        update_rows.assert_called_once()
        self.assertIn("'successful': 1", logs.output[-1])
        self.assertIn("'failed': 1", logs.output[-1])
        self.assertIn("'processed': 2", logs.output[-1])
