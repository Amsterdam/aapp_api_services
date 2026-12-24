import responses

from contact.services.service_abstract import ServiceAbstract
from contact.tests.mock_data import toilets
from core.tests.test_authentication import ResponsesActivatedAPITestCase


class MockService(ServiceAbstract):
    data_url = "https://example.test/data.json"

    def __init__(self) -> None:
        super().__init__()


class ServiceAbstractTest(ResponsesActivatedAPITestCase):
    def setUp(self):
        self.service = MockService()

    def test_make_request_succeeds_after_retry(self):
        responses.get(
            self.service.data_url,
            json={"status": "ERROR", "message": "Internal Server Error"},
            status=500,
        )
        responses.get(
            self.service.data_url,
            json={"content": toilets.MOCK_DATA, "status": "SUCCESS"},
            status=200,
        )

        resp = self.service._make_request()

        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(responses.calls), 2)

    def test_assert_data_url_defined(self):
        with self.assertRaises(NotImplementedError):

            class InvalidService(ServiceAbstract):
                pass

            InvalidService()

    def test_get_geojson_items_preserves_non_strict_feature_behavior(self):
        responses.get(self.service.data_url, json={"features": [{"id": "1"}]})
        responses.get(self.service.data_url, json={})

        self.assertEqual(self.service.get_geojson_items(), [{"id": "1"}])
        self.assertEqual(self.service.get_geojson_items(), [])
        self.assertEqual(len(responses.calls), 2)

    def test_complete_geojson_fetch_returns_complete_features(self):
        responses.get(
            self.service.data_url,
            json={"type": "FeatureCollection", "features": [{"id": "1"}]},
        )

        self.assertEqual(self.service.get_complete_geojson_items(), [{"id": "1"}])

    def test_complete_geojson_fetch_rejects_incomplete_collection_generically(self):
        responses.get(self.service.data_url, json={"features": []})

        with self.assertRaisesRegex(ValueError, "complete FeatureCollection") as error:
            self.service.get_complete_geojson_items()

        self.assertNotIn("toilet", str(error.exception).lower())

    def test_complete_geojson_fetch_rejects_invalid_json(self):
        responses.get(
            self.service.data_url,
            body="not json",
            content_type="application/json",
        )

        with self.assertRaisesRegex(ValueError, "valid JSON"):
            self.service.get_complete_geojson_items()

    def test_complete_geojson_fetch_accepts_empty_collection(self):
        responses.get(
            self.service.data_url,
            json={"type": "FeatureCollection", "features": []},
        )

        self.assertEqual(self.service.get_complete_geojson_items(), [])
