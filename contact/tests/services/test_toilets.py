import responses
from django.conf import settings

from contact.enums.toilets import ToiletFilters, ToiletProperties
from contact.services.toilets import ToiletService
from contact.tests.mock_data import toilets
from core.tests.test_authentication import ResponsesActivatedAPITestCase


class ToiletServiceTest(ResponsesActivatedAPITestCase):
    def setUp(self):
        self.service = ToiletService()

    def test_get_full_data(self):
        responses.get(settings.PUBLIC_TOILET_URL, json=toilets.MOCK_DATA)

        full_data = self.service.get_full_data()

        self.assertEqual(full_data["filters"], ToiletFilters.choices_as_list())
        self.assertEqual(
            full_data["properties_to_include"], ToiletProperties.choices_as_list()
        )
        self.assertEqual(
            len(full_data["data"]["features"]), len(toilets.MOCK_DATA["features"])
        )
        self.assertEqual(full_data["icons_to_include"], None)
        self.assertEqual(full_data["data"]["type"], "FeatureCollection")

    def test_get_sync_features_returns_source_features(self):
        responses.get(settings.PUBLIC_TOILET_URL, json=toilets.MOCK_DATA)

        self.assertEqual(
            self.service.get_sync_features(), toilets.MOCK_DATA["features"]
        )

    def test_get_sync_features_accepts_empty_feature_collection(self):
        responses.get(
            settings.PUBLIC_TOILET_URL,
            json={"type": "FeatureCollection", "features": []},
        )

        self.assertEqual(self.service.get_sync_features(), [])

    def test_get_sync_features_rejects_missing_or_malformed_collection_data(self):
        for collection in (
            {},
            {"type": "FeatureCollection"},
            {"type": "FeatureCollection", "features": None},
            {"type": "Feature", "features": []},
        ):
            with self.subTest(collection=collection):
                responses.get(settings.PUBLIC_TOILET_URL, json=collection)
                with self.assertRaises(ValueError):
                    self.service.get_sync_features()

    def test_get_sync_features_rejects_invalid_json(self):
        responses.get(settings.PUBLIC_TOILET_URL, body="not json")

        with self.assertRaises(ValueError):
            self.service.get_sync_features()

    def test_construct_opening_hours_both(self):
        properties = {
            "Dagen_geopend": "ma - di - wo - do - vr - za - zo",
            "Openingstijden": "24 uur per dag",
        }
        opening_hours = self.service.construct_opening_hours(properties)
        self.assertEqual(
            opening_hours, "24 uur per dag\nma - di - wo - do - vr - za - zo"
        )

    def test_construct_opening_hours_only_days(self):
        properties = {
            "Dagen_geopend": "ma - di - wo - do - vr - za - zo",
            "Openingstijden": "",
        }
        opening_hours = self.service.construct_opening_hours(properties)
        self.assertEqual(opening_hours, "ma - di - wo - do - vr - za - zo")

    def test_construct_opening_hours_only_hours(self):
        properties = {
            "Dagen_geopend": "",
            "Openingstijden": "24 uur per dag",
        }
        opening_hours = self.service.construct_opening_hours(properties)
        self.assertEqual(opening_hours, "24 uur per dag")

    def test_construct_opening_hours_none(self):
        properties = {
            "Dagen_geopend": "",
            "Openingstijden": "",
        }
        opening_hours = self.service.construct_opening_hours(properties)
        self.assertEqual(opening_hours, None)

    def test_html_unescape_description(self):
        properties = {
            "Omschrijving": "Dit toilet is geschikt voor mensen die liggende verzorging nodig hebben \/ een ernstige motorische beperking hebben.\r\n\r\nHet zorgtoilet is mede bekend als &#096;Changing Places toilet&#096;."
        }
        custom_properties = self.service.get_custom_properties(properties)
        self.assertEqual(
            custom_properties[f"{self.service.properties_prefix}description"],
            "Dit toilet is geschikt voor mensen die liggende verzorging nodig hebben \/ een ernstige motorische beperking hebben.\r\n\r\nHet zorgtoilet is mede bekend als `Changing Places toilet`.",
        )

    def test_is_accessible_property(self):
        for property in ["ZORG", "TOEGANG"]:
            properties = {"SELECTIE": property}
            custom_properties = self.service.get_custom_properties(properties)
            self.assertTrue(
                custom_properties[f"{self.service.properties_prefix}is_accessible"]
            )
