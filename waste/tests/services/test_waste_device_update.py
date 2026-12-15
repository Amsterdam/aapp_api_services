from unittest.mock import patch
from urllib.parse import urljoin

import requests
from django.conf import settings
from django.test import TestCase, override_settings
from django.utils import timezone
from model_bakery import baker

from notification.models.notification_models import Device
from notification.models.waste_guide_models import WasteDevice
from waste.services.waste_device_update import WasteDeviceUpdateService


class WasteDeviceUpdateServiceTest(TestCase):
    databases = {"default", "notification"}

    def setUp(self):
        self.service = WasteDeviceUpdateService()

    def create_waste_device(self, device_id, bag_id, **kwargs):
        baker.make(Device, external_id=device_id, os="ios", firebase_token=None)
        return baker.make(
            WasteDevice,
            device_id=device_id,
            bag_nummeraanduiding_id=bag_id,
            **kwargs,
        )

    @staticmethod
    def record(bag_id, fraction, route, postcode):
        return {
            "bagNummeraanduidingId": bag_id,
            "afvalwijzerFractieCode": fraction,
            "afvalwijzerRoutenaam": route,
            "postcode": postcode,
        }

    @patch("waste.services.waste_device_update.requests.get")
    def test_fetches_unique_ids_and_updates_all_devices_across_pages(self, get):
        old_updated_at = timezone.now()
        first_device = self.create_waste_device(
            "device-1",
            "00123",
            route_name_organic="Old route",
            route_name_glas="Preserved route",
            postal_area="1000",
            routes_updated_at=old_updated_at,
            updated_at=old_updated_at,
        )
        second_device = self.create_waste_device(
            "device-2", "00123", route_name_organic="Another old route"
        )

        get.side_effect = [
            _json_response(
                {
                    "_embedded": {
                        "afvalwijzer": [
                            self.record("00123", "GFET", "Fresh route", "1091AB")
                            for _ in range(51)
                        ]
                    },
                    "_links": {"next": {"href": "page/2"}},
                },
                url=settings.WASTE_GUIDE_URL,
            ),
            _json_response(
                {
                    "_embedded": {
                        "afvalwijzer": [
                            self.record("00123", "Papier", "Paper route", "1091AB")
                        ]
                    },
                    "_links": {},
                },
                url=urljoin(settings.WASTE_GUIDE_URL, "page/2"),
            ),
        ]

        result = self.service.update_all()

        first_device.refresh_from_db()
        second_device.refresh_from_db()
        self.assertEqual(get.call_count, 2)
        self.assertEqual(
            get.call_args_list[0].kwargs["params"],
            {
                "bagNummeraanduidingId[in]": "00123",
                "_pageSize": 50,
            },
        )
        self.assertIsNone(get.call_args_list[1].kwargs["params"])
        self.assertEqual(get.call_args_list[0].args[0], settings.WASTE_GUIDE_URL)
        self.assertEqual(get.call_args_list[0].kwargs["timeout"], 30)
        self.assertEqual(
            get.call_args_list[0].kwargs["headers"]["User-Agent"], "Mozilla/5.0"
        )
        self.assertEqual(first_device.route_name_organic, "Fresh route")
        self.assertEqual(second_device.route_name_organic, "Fresh route")
        self.assertEqual(first_device.route_name_paper, "Paper route")
        self.assertEqual(first_device.route_name_glas, "Preserved route")
        self.assertEqual(first_device.postal_area, "1091")
        self.assertEqual(first_device.updated_at, old_updated_at)
        self.assertGreater(first_device.routes_updated_at, old_updated_at)
        self.assertEqual(result.successful, 1)

    @patch("waste.services.waste_device_update.requests.get")
    def test_api_key_is_sent_only_for_configured_production_environment(self, get):
        get.return_value = _json_response({"_embedded": {"afvalwijzer": []}})

        with override_settings(ENVIRONMENT_SLUG="p", WASTE_GUIDE_API_KEY="key"):
            self.service._fetch_batch(["bag-1"])

        self.assertEqual(
            get.call_args.kwargs["headers"]["X-Api-Key"],
            "key",
        )

    def test_maps_all_routes_and_fraction_aliases(self):
        records = [
            self.record("bag-1", "GA", "Bulk", None),
            self.record("bag-1", "Glas", "Glass", None),
            self.record("bag-1", "GFT", "Organic", None),
            self.record("bag-1", "Papier", "Paper", None),
            self.record("bag-1", "Plastic", "Plastic", None),
            self.record("bag-1", "Rest", "Residual", None),
            self.record("bag-1", "Textiel", "Textile", None),
        ]
        aliases = {
            "Grof": "route_name_bulk",
            "GFET": "route_name_organic",
            "GFE": "route_name_organic",
        }

        updates = self.service._build_updates("bag-1", records)

        self.assertEqual(
            updates,
            {
                "route_name_bulk": "Bulk",
                "route_name_glas": "Glass",
                "route_name_organic": "Organic",
                "route_name_paper": "Paper",
                "route_name_plastic": "Plastic",
                "route_name_residual": "Residual",
                "route_name_textile": "Textile",
            },
        )
        for alias, field_name in aliases.items():
            self.assertEqual(
                self.service._build_updates(
                    "bag-1", [self.record("bag-1", alias, "Mapped", None)]
                ),
                {field_name: "Mapped"},
            )

    @patch("waste.services.waste_device_update.requests.get")
    def test_fetches_unique_ids_in_sequential_batches(self, get):
        with patch("waste.services.waste_device_update.BAG_BATCH_SIZE", 2):
            for index in range(3):
                self.create_waste_device(f"device-{index}", f"bag-{index}")
            get.side_effect = [
                _json_response(
                    {
                        "_embedded": {
                            "afvalwijzer": [
                                self.record("bag-0", "Rest", "Route 0", "1011AA"),
                                self.record("bag-1", "Rest", "Route 1", "1012AA"),
                            ]
                        }
                    }
                ),
                _json_response(
                    {
                        "_embedded": {
                            "afvalwijzer": [
                                self.record("bag-2", "Rest", "Route 2", "1013AA")
                            ]
                        }
                    }
                ),
            ]

            result = self.service.update_all()

        self.assertEqual(get.call_count, 2)
        self.assertEqual(
            get.call_args_list[0].kwargs["params"]["bagNummeraanduidingId[in]"],
            "bag-0,bag-1",
        )
        self.assertEqual(
            get.call_args_list[1].kwargs["params"]["bagNummeraanduidingId[in]"],
            "bag-2",
        )
        self.assertEqual(result.unique_bags, 3)
        self.assertEqual(result.successful, 3)

    @patch("tenacity.nap.time.sleep")
    @patch("waste.services.waste_device_update.requests.get")
    def test_timeout_retries_four_times_then_continues_to_next_batch(self, get, sleep):
        with patch("waste.services.waste_device_update.BAG_BATCH_SIZE", 1):
            self.create_waste_device("device-1", "bag-1")
            later_device = self.create_waste_device("device-2", "bag-2")
            get.side_effect = [
                requests.Timeout("timeout"),
                requests.Timeout("timeout"),
                requests.Timeout("timeout"),
                requests.Timeout("timeout"),
                _json_response(
                    {
                        "_embedded": {
                            "afvalwijzer": [
                                self.record("bag-2", "Rest", "Route B", "1011AA")
                            ]
                        }
                    }
                ),
            ]

            with self.assertLogs("waste.services.waste_device_update", "ERROR"):
                result = self.service.update_all()

        later_device.refresh_from_db()
        self.assertEqual(get.call_count, 5)
        self.assertEqual(sleep.call_count, 3)
        self.assertEqual(later_device.route_name_residual, "Route B")
        self.assertEqual(result.failed, 1)
        self.assertEqual(result.successful, 1)

    @patch("tenacity.nap.time.sleep")
    @patch("waste.services.waste_device_update.requests.get")
    def test_three_timeouts_then_success_is_the_fourth_attempt(self, get, sleep):
        self.create_waste_device("device-1", "bag-1")
        get.side_effect = [
            requests.Timeout("timeout"),
            requests.Timeout("timeout"),
            requests.Timeout("timeout"),
            _json_response(
                {
                    "_embedded": {
                        "afvalwijzer": [self.record("bag-1", "Rest", "Route", "1011AA")]
                    }
                }
            ),
        ]

        result = self.service.update_all()

        self.assertEqual(get.call_count, 4)
        self.assertEqual(sleep.call_count, 3)
        self.assertEqual(result.successful, 1)

    @patch("tenacity.nap.time.sleep")
    @patch("waste.services.waste_device_update.requests.get")
    def test_failed_later_page_does_not_partially_update_batch(self, get, sleep):
        with patch("waste.services.waste_device_update.BAG_BATCH_SIZE", 1):
            first_device = self.create_waste_device(
                "device-1", "bag-1", route_name_residual="Stored route"
            )
            later_device = self.create_waste_device("device-2", "bag-2")
            get.side_effect = [
                _json_response(
                    {
                        "_embedded": {
                            "afvalwijzer": [
                                self.record("bag-1", "Rest", "Uncommitted", "1011AA")
                            ]
                        },
                        "_links": {"next": {"href": "next"}},
                    }
                ),
                requests.Timeout("timeout"),
                requests.Timeout("timeout"),
                requests.Timeout("timeout"),
                requests.Timeout("timeout"),
                _json_response(
                    {
                        "_embedded": {
                            "afvalwijzer": [
                                self.record("bag-2", "Rest", "Later route", "1012AA")
                            ]
                        }
                    }
                ),
            ]

            with self.assertLogs("waste.services.waste_device_update", "ERROR"):
                result = self.service.update_all()

        first_device.refresh_from_db()
        later_device.refresh_from_db()
        self.assertEqual(first_device.route_name_residual, "Stored route")
        self.assertIsNone(first_device.routes_updated_at)
        self.assertEqual(later_device.route_name_residual, "Later route")
        self.assertEqual(get.call_count, 6)
        self.assertEqual(sleep.call_count, 3)
        self.assertEqual(result.failed, 1)
        self.assertEqual(result.successful, 1)

    @patch("waste.services.waste_device_update.requests.get")
    def test_skips_missing_results_without_advancing_refresh_timestamp(self, get):
        device = self.create_waste_device("device-1", "bag-1")
        get.return_value = _json_response({"_embedded": {"afvalwijzer": []}})

        with self.assertLogs("waste.services.waste_device_update", "WARNING"):
            result = self.service.update_all()

        device.refresh_from_db()
        self.assertIsNone(device.routes_updated_at)
        self.assertEqual(result.failed, 1)

    @patch("waste.services.waste_device_update.requests.get")
    def test_conflicting_routes_fail_only_that_bag(self, get):
        device = self.create_waste_device(
            "device-1", "bag-1", route_name_organic="Keep me"
        )
        get.return_value = _json_response(
            {
                "_embedded": {
                    "afvalwijzer": [
                        self.record("bag-1", "GFT", "Route A", "1011AA"),
                        self.record("bag-1", "GFT", "Route B", "1011AA"),
                    ]
                }
            }
        )

        with self.assertLogs("waste.services.waste_device_update", "ERROR"):
            result = self.service.update_all()

        device.refresh_from_db()
        self.assertEqual(device.route_name_organic, "Keep me")
        self.assertIsNone(device.routes_updated_at)
        self.assertEqual(result.failed, 1)


def _json_response(payload, url=None):
    response = type("Response", (), {})()
    response.url = url or settings.WASTE_GUIDE_URL
    response.raise_for_status = lambda: None
    response.json = lambda: payload
    return response
