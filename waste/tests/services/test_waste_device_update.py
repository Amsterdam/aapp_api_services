import responses
from django.conf import settings
from django.test import SimpleTestCase
from responses import matchers

from waste.services.waste_device_update import WasteDeviceUpdateService
from waste.tests.mock_data.frequency_weekly import MOCK_DATA


class WasteDeviceUpdateServiceTest(SimpleTestCase):
    @responses.activate
    def test_fetches_all_pages_and_returns_normalized_fields(self):
        record = MOCK_DATA["_embedded"]["afvalwijzer"][0]
        next_url = "https://waste.example.test/afvalwijzer/?_page=2"
        responses.get(
            settings.WASTE_GUIDE_URL,
            match=[
                matchers.query_param_matcher(
                    {"bagNummeraanduidingId[in]": "1234", "_pageSize": "1000"}
                )
            ],
            json={
                "_embedded": {
                    "afvalwijzer": [
                        {
                            **record,
                            "afvalwijzerFractieCode": "GFET",
                            "afvalwijzerRoutenaam": "Organic route",
                        }
                    ]
                },
                "_links": {"next": {"href": next_url}},
            },
        )
        responses.get(
            next_url,
            match=[matchers.query_param_matcher({"_page": "2"})],
            json={
                "_embedded": {
                    "afvalwijzer": [
                        {
                            **record,
                            "afvalwijzerFractieCode": "Grof",
                            "afvalwijzerRoutenaam": "Bulk route",
                            "postcode": None,
                        }
                    ]
                }
            },
        )

        result = WasteDeviceUpdateService().get_validated_data_for_bag_ids(
            ["1234"], {"1234": []}
        )

        self.assertEqual(len(responses.calls), 2)
        self.assertEqual(
            result,
            {
                "1234": [
                    {
                        "bag_id": "1234",
                        "code": "gft",
                        "route_name": "Organic route",
                        "postal_code": "1023AB",
                    },
                    {
                        "bag_id": "1234",
                        "code": "ga",
                        "route_name": "Bulk route",
                        "postal_code": None,
                    },
                ]
            },
        )

    @responses.activate
    def test_ignores_records_for_unrequested_bag_ids(self):
        responses.get(settings.WASTE_GUIDE_URL, json=MOCK_DATA)

        with self.assertLogs(
            "waste.services.waste_device_update", level="WARNING"
        ) as logs:
            result = WasteDeviceUpdateService().get_validated_data_for_bag_ids(
                ["1234", "missing"], {"1234": [], "missing": []}
            )

        self.assertEqual(
            result,
            {
                "1234": [
                    {
                        "bag_id": "1234",
                        "code": "rest",
                        "route_name": "Met_Uitzondering_Rest",
                        "postal_code": "1023AB",
                    }
                ],
                "missing": [],
            },
        )
        self.assertEqual(logs.records[0].bag_id, "123")
