from typing import Any
from unittest.mock import patch

import responses
from django.conf import settings
from django.core.management import call_command
from django.utils import timezone
from model_bakery import baker

from core.tests.test_authentication import ResponsesActivatedAPITestCase
from notification.models.waste_guide_models import WasteDevice
from waste.exceptions import WasteGuideException
from waste.tests.mock_data.frequency_weekly import MOCK_DATA


class UpdateWasteDevicesCommandTest(ResponsesActivatedAPITestCase):
    databases = {"default", "notification"}

    def setUp(self):
        super().setUp()
        self.refreshed_at = timezone.now()
        self.device = baker.make(
            WasteDevice,
            bag_nummeraanduiding_id="1234",
            route_name_organic="Old organic route",
            route_name_glas="Stored glass route",
            route_name_residual="Stored residual route",
            postal_area="1000",
            routes_updated_at=self.refreshed_at,
        )

    def test_updates_routes_and_postal_area_from_api_fields(self):
        baker.make(
            WasteDevice, bag_nummeraanduiding_id="1234"
        )  # two devices for same bag_id
        baker.make(WasteDevice, bag_nummeraanduiding_id="missing")
        baker.make(WasteDevice, bag_nummeraanduiding_id=None)
        self._mock_api(
            self._record(
                afvalwijzerFractieCode="GFET", afvalwijzerRoutenaam="Organic route"
            ),
            self._record(
                afvalwijzerFractieCode="Grof", afvalwijzerRoutenaam="Bulk route"
            ),
        )

        with self.assertLogs(
            "waste.management.commands.updatewastedevices", level="INFO"
        ) as logs:
            call_command("updatewastedevices")

        self.device.refresh_from_db()
        self.assertEqual(self.device.route_name_organic, "Organic route")
        self.assertEqual(self.device.route_name_bulk, "Bulk route")
        self.assertIsNone(self.device.route_name_glas)
        self.assertEqual(self.device.postal_area, "1023")
        self.assertGreater(self.device.routes_updated_at, self.refreshed_at)
        self.assertIn(
            str(
                {
                    "devices": {"total": 4, "updated": 2},
                    "bag_ids": {"total": 3, "updated": 1, "skipped": 2, "failed": 0},
                }
            ),
            logs.output[-1],
        )

    def test_preserves_stored_values_when_no_usable_data_is_returned(self):
        cases = [
            ([], "No valid records found"),
            (
                [self._record(afvalwijzerRoutenaam=None, postcode=None)],
                "No updates to apply",
            ),
            (
                [self._record(afvalwijzerRoutenaam="", postcode="")],
                "No updates to apply",
            ),
        ]
        for records, warning in cases:
            with self.subTest(records=records):
                self._mock_api(*records)

                with self.assertLogs(
                    "waste.management.commands.updatewastedevices", level="INFO"
                ) as logs:
                    call_command("updatewastedevices")

                self.device.refresh_from_db()
                self.assertEqual(self.device.route_name_glas, "Stored glass route")
                self.assertEqual(
                    self.device.route_name_residual, "Stored residual route"
                )
                self.assertEqual(self.device.postal_area, "1000")
                self.assertEqual(self.device.routes_updated_at, self.refreshed_at)
                self.assertTrue(
                    any(
                        f"{warning} for bag ID: 1234" in message
                        for message in logs.output
                    )
                )
                self.assertIn(
                    str(
                        {
                            "devices": {"total": 1, "updated": 0},
                            "bag_ids": {
                                "total": 1,
                                "updated": 0,
                                "skipped": 1,
                                "failed": 0,
                            },
                        }
                    ),
                    logs.output[-1],
                )

    def test_refreshes_when_only_route_or_postal_data_is_usable(self):
        for route_name, postal_code in (("New route", None), (None, "1091AB")):
            with self.subTest(route_name=route_name, postal_code=postal_code):
                self.device.route_name_glas = "Stored glass route"
                self.device.save(update_fields=["route_name_glas"])
                self._mock_api(
                    self._record(afvalwijzerRoutenaam=route_name, postcode=postal_code)
                )

                call_command("updatewastedevices")

                self.device.refresh_from_db()
                self.assertIsNone(self.device.route_name_glas)
                self.assertEqual(self.device.route_name_residual, route_name)
                self.assertEqual(
                    self.device.postal_area, "1091" if postal_code else "1000"
                )
                self.assertGreater(self.device.routes_updated_at, self.refreshed_at)

    def test_command_continues_after_a_batch_fetch_failure(self):
        later_device = baker.make(WasteDevice, bag_nummeraanduiding_id="bag-2")
        second_batch_records = {
            "bag-2": [
                {"code": "rest", "route_name": "Route 2", "postal_code": "1011AA"}
            ]
        }

        with (
            patch("waste.management.commands.updatewastedevices.BATCH_SIZE", 1),
            patch(
                "waste.management.commands.updatewastedevices.WasteDeviceUpdateService.get_validated_data_for_bag_ids",
                side_effect=[WasteGuideException(), second_batch_records],
            ) as fetch,
            self.assertLogs(
                "waste.management.commands.updatewastedevices", level="INFO"
            ) as logs,
        ):
            call_command("updatewastedevices")

        self.assertEqual(fetch.call_count, 2)
        self.device.refresh_from_db()
        later_device.refresh_from_db()
        self.assertEqual(self.device.route_name_glas, "Stored glass route")
        self.assertEqual(self.device.routes_updated_at, self.refreshed_at)
        self.assertEqual(later_device.route_name_residual, "Route 2")
        self.assertIn(
            str(
                {
                    "devices": {"total": 2, "updated": 1},
                    "bag_ids": {"total": 2, "updated": 1, "skipped": 0, "failed": 1},
                }
            ),
            logs.output[-1],
        )

    def _mock_api(self, *records: dict[str, Any]) -> None:
        responses.reset()
        responses.get(
            settings.WASTE_GUIDE_URL,
            json={"_embedded": {"afvalwijzer": list(records)}},
        )

    @staticmethod
    def _record(**fields: Any) -> dict[str, Any]:
        return {**MOCK_DATA["_embedded"]["afvalwijzer"][0], **fields}
