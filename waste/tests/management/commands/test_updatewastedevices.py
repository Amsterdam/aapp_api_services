from unittest.mock import patch

import responses
from django.conf import settings
from django.core.management import call_command
from model_bakery import baker

from core.tests.test_authentication import ResponsesActivatedAPITestCase
from notification.models.waste_guide_models import WasteDevice
from waste.exceptions import WasteGuideException
from waste.tests.mock_data.frequency_weekly import MOCK_DATA


class UpdateWasteDevicesCommandTest(ResponsesActivatedAPITestCase):
    databases = {"default", "notification"}

    def test_updates_routes_and_postal_area_from_api_fields(self):
        device = baker.make(
            WasteDevice,
            bag_nummeraanduiding_id="1234",
            route_name_organic="Old route",
            route_name_glas="Removed route",
            postal_area="1000",
            routes_updated_at=None,
        )
        record = MOCK_DATA["_embedded"]["afvalwijzer"][0]
        responses.get(
            settings.WASTE_GUIDE_URL,
            json={
                "_embedded": {
                    "afvalwijzer": [
                        {
                            **record,
                            "afvalwijzerFractieCode": "GFET",
                            "afvalwijzerRoutenaam": "Organic route",
                        },
                        {
                            **record,
                            "afvalwijzerFractieCode": "Grof",
                            "afvalwijzerRoutenaam": "Bulk route",
                        },
                    ]
                }
            },
        )

        call_command("updatewastedevices")

        device.refresh_from_db()
        self.assertEqual(device.route_name_organic, "Organic route")
        self.assertEqual(device.route_name_bulk, "Bulk route")
        self.assertIsNone(device.route_name_glas)
        self.assertEqual(device.postal_area, "1023")
        self.assertIsNotNone(device.routes_updated_at)

    def test_preserves_routes_when_no_address_records_are_returned(self):
        device = baker.make(
            WasteDevice,
            bag_nummeraanduiding_id="1234",
            route_name_glas="Stored glass route",
            postal_area="1023",
            routes_updated_at=None,
        )
        responses.get(
            settings.WASTE_GUIDE_URL,
            json={"_embedded": {"afvalwijzer": []}},
        )

        with self.assertLogs(
            "waste.management.commands.updatewastedevices", level="WARNING"
        ) as logs:
            call_command("updatewastedevices")

        device.refresh_from_db()
        self.assertEqual(device.route_name_glas, "Stored glass route")
        self.assertEqual(device.postal_area, "1023")
        self.assertIsNone(device.routes_updated_at)
        self.assertIn("No valid records found for bag ID: 1234", logs.output[0])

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
        failed_device = baker.make(
            WasteDevice,
            bag_nummeraanduiding_id="bag-1",
            route_name_glas="Stored glass route",
            routes_updated_at=None,
        )
        later_device = baker.make(WasteDevice, bag_nummeraanduiding_id="bag-2")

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
        failed_device.refresh_from_db()
        later_device.refresh_from_db()
        self.assertEqual(failed_device.route_name_glas, "Stored glass route")
        self.assertIsNone(failed_device.routes_updated_at)
        self.assertEqual(later_device.route_name_residual, "Route 2")
        self.assertIn("'successful': 1", logs.output[-1])
        self.assertIn("'failed': 1", logs.output[-1])
        self.assertIn("'processed': 2", logs.output[-1])
