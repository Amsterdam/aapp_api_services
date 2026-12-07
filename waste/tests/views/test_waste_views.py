import responses
from django.conf import settings
from django.test import override_settings
from django.urls import reverse
from freezegun import freeze_time
from model_bakery import baker

from core.tests.test_authentication import ResponsesActivatedAPITestCase
from waste.models import WasteCollectionException, WasteCollectionRouteName
from waste.tests.mock_data import (
    frequency_none,
    no_result,
)


class TestWasteCalendarView(ResponsesActivatedAPITestCase):
    @freeze_time("2025-12-14")
    def test_seasonal_kerstbomen_in_guide_without_source_data(self):
        responses.get(settings.WASTE_GUIDE_URL, json=no_result.MOCK_DATA)

        response = self.client.get(
            reverse("waste-guide-calendar"),
            data={"bag_nummeraanduiding_id": "12345"},
            headers=self.api_headers,
        )

        self.assertEqual(response.status_code, 200)
        result = response.json()
        self.assertEqual(result["calendar"], [])
        self.assertEqual(
            result["waste_types"],
            [
                {
                    "label": "Kerstboom",
                    "code": "Kerstbomen",
                    "curb_rules": "",
                    "alert": "Zet op 31 december en 1 januari <b>geen</b> kerstbomen op straat",
                    "note": "<p><b>Wanneer:</b> 28 december tot en met 17 januari. <b>Niet</b> op 31 december en 1 januari</p><p><b>Eerder of later inleveren:</b> Breng uw boom naar een recyclepunt</p><p><b>Kunstkerstbomen:</b> Naar de kringloop, een recyclepunt of bij het grof afval</p>",
                    "days_array": None,
                    "how": "Zonder versiering, lampjes en pot",
                    "where": "Op een inleverplek voor kerstbomen",
                    "button_text": None,
                    "url": None,
                    "frequency": None,
                    "next_date": None,
                    "info_link": None,
                    "service_map_id": 7,
                }
            ],
        )

    @freeze_time("2025-12-14")
    def test_seasonal_kerstbomen_is_first_in_guide_with_source_data(self):
        responses.get(settings.WASTE_GUIDE_URL, json=frequency_none.MOCK_DATA)

        response = self.client.get(
            reverse("waste-guide-calendar"),
            data={"bag_nummeraanduiding_id": "12345"},
            headers=self.api_headers,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [item["code"] for item in response.json()["waste_types"]],
            ["Kerstbomen", "GFT", "Glas"],
        )
        waste_types = response.json()["waste_types"]
        self.assertEqual(waste_types[0]["service_map_id"], 7)
        self.assertIsNone(waste_types[1]["service_map_id"])
        self.assertIsNone(waste_types[2]["service_map_id"])

    @freeze_time("2024-04-01")
    @override_settings(CALENDAR_LENGTH=14)
    def test_calendar_simple_success(self):
        # Mock the response from the external API
        responses.get(settings.WASTE_GUIDE_URL, json=frequency_none.MOCK_DATA)

        url = reverse("waste-guide-calendar")
        response = self.client.get(
            url,
            data={"bag_nummeraanduiding_id": "12345"},
            headers=self.api_headers,
        )
        self.assertEqual(response.status_code, 200)
        result = response.json()

        expected_calendar = [
            {
                "date": f"2024-04-{day}",
                "label": "Groente, fruit, etensresten en tuinafval",
                "code": "GFT",
                "curb_rules_from": None,
                "curb_rules_to": None,
                "alert": "Breng uw kerstboom naar een <a "
                "href=http://amsterdam.nl/recyclepunten>Recyclepunt.  </a>",
            }
            for day in ["01", "02", "03", "08", "09", "10"]
        ]
        self.assertEqual(result["calendar"], expected_calendar)
        for waste_type in result["waste_types"]:
            if waste_type["code"] == "GFT":
                self.assertEqual(waste_type["next_date"], "2024-04-01")

        self.assertEqual(result["waste_types"][0]["code"], "GFT")

        self.assertEqual(result["is_residential"], True)
        self.assertEqual(result["is_collection_by_appointment"], False)

    @freeze_time("2024-04-01")
    @override_settings(CALENDAR_LENGTH=14)
    def test_calendar_simple_success_with_exception(self):
        exception_route_name_instance = baker.make(
            WasteCollectionRouteName, name="Met_Uitzondering"
        )
        baker.make(
            WasteCollectionException,
            date="2024-04-01",
            affected_routes=[exception_route_name_instance],
        )
        # Mock the response from the external API
        responses.get(settings.WASTE_GUIDE_URL, json=frequency_none.MOCK_DATA)

        url = reverse("waste-guide-calendar")
        response = self.client.get(
            url,
            data={"bag_nummeraanduiding_id": "12345"},
            headers=self.api_headers,
        )
        self.assertEqual(response.status_code, 200)
        result = response.json()

        expected_calendar = [
            {
                "date": f"2024-04-{day}",
                "label": "Groente, fruit, etensresten en tuinafval",
                "code": "GFT",
                "curb_rules_from": None,
                "curb_rules_to": None,
                "alert": "Breng uw kerstboom naar een <a "
                "href=http://amsterdam.nl/recyclepunten>Recyclepunt.  </a>",
            }
            for day in ["02", "03", "08", "09", "10"]
        ]
        self.assertEqual(result["calendar"], expected_calendar)
        for waste_type in result["waste_types"]:
            if waste_type["code"] == "GFT":
                self.assertEqual(waste_type["next_date"], "2024-04-02")

        self.assertEqual(result["waste_types"][0]["code"], "GFT")

        self.assertEqual(result["is_residential"], True)
        self.assertEqual(result["is_collection_by_appointment"], False)

    @freeze_time("2024-04-01")
    def test_calendar_no_result(self):
        # Mock the response from the external API
        responses.get(settings.WASTE_GUIDE_URL, json=no_result.MOCK_DATA)

        url = reverse("waste-guide-calendar")
        response = self.client.get(
            url,
            data={"bag_nummeraanduiding_id": "12345"},
            headers=self.api_headers,
        )
        self.assertEqual(response.status_code, 200)
        result = response.json()

        self.assertEqual(result["calendar"], [])
        self.assertEqual(result["waste_types"], [])
        self.assertEqual(result["is_residential"], True)
        self.assertEqual(result["is_collection_by_appointment"], False)


class TestWasteGuideCalendarIcsView(ResponsesActivatedAPITestCase):
    @freeze_time("2024-04-01")
    @override_settings(CALENDAR_LENGTH=14)
    def test_calendar_simple_success(self):
        # Mock the response from the external API
        responses.get(settings.WASTE_GUIDE_URL, json=frequency_none.MOCK_DATA)

        url = reverse(
            "waste-guide-calendar-ics", kwargs={"bag_nummeraanduiding_id": "12345"}
        )
        response = self.client.get(
            url,
            headers=self.api_headers,
        )
        self.assertEqual(response.status_code, 200)
        result = str(response.content)

        self.assertIn("groentefruitetensrestenentuinafval-2024-04-08", result)
        self.assertIn("BEGIN:VEVENT", result)
        self.assertIn("END:VEVENT", result)

    @freeze_time("2024-04-01")
    @override_settings(CALENDAR_LENGTH=14)
    def test_calendar_simple_success_with_exception(self):
        exception_route_name_instance = baker.make(
            WasteCollectionRouteName, name="Met_Uitzondering"
        )
        baker.make(
            WasteCollectionException,
            date="2024-04-08",
            affected_routes=[exception_route_name_instance],
        )
        # Mock the response from the external API
        responses.get(settings.WASTE_GUIDE_URL, json=frequency_none.MOCK_DATA)

        url = reverse(
            "waste-guide-calendar-ics", kwargs={"bag_nummeraanduiding_id": "12345"}
        )
        response = self.client.get(
            url,
            headers=self.api_headers,
        )
        self.assertEqual(response.status_code, 200)
        result = str(response.content)

        self.assertNotIn("groentefruitetensrestenentuinafval-2024-04-08", result)
        self.assertIn("BEGIN:VEVENT", result)
        self.assertIn("END:VEVENT", result)

    @freeze_time("2024-04-01")
    def test_calendar_no_result(self):
        # Mock the response from the external API
        responses.get(settings.WASTE_GUIDE_URL, json=no_result.MOCK_DATA)

        url = reverse(
            "waste-guide-calendar-ics", kwargs={"bag_nummeraanduiding_id": "12345"}
        )
        response = self.client.get(
            url,
            headers=self.api_headers,
        )
        self.assertEqual(response.status_code, 200)
        result = str(response.content)

        self.assertIn("BEGIN:VCALENDAR", result)
        self.assertIn("END:VCALENDAR", result)


class TestWasteGuideCalendarPDFView(ResponsesActivatedAPITestCase):
    @freeze_time("2026-01-29")
    @override_settings(CALENDAR_LENGTH=14)
    def test_calendar_simple_success(self):
        # Mock the response from the external API
        responses.get(settings.WASTE_GUIDE_URL, json=frequency_none.MOCK_DATA)

        url = reverse("waste-guide-calendar-pdf")
        response = self.client.get(
            url,
            data={"bag_nummeraanduiding_id": "12345"},
            headers=self.api_headers,
        )
        self.assertEqual(response.status_code, 200)
        result = str(response.content)

        assert result.startswith("b'%PDF")
