from django.db import IntegrityError, transaction
from django.test import TestCase

from contact.models import MapDatasetSyncState, MapMarker


class MapMarkerModelTest(TestCase):
    def test_marker_stores_source_data_and_timestamps(self):
        marker = MapMarker.objects.create(
            dataset_label="toilets",
            source_id="12",
            source_url="https://example.test/data.json",
            geometry={"type": "Point", "coordinates": [4.9, 52.3]},
            properties={"name": "Public toilet"},
        )

        self.assertIsNotNone(marker.created_at)
        self.assertIsNotNone(marker.updated_at)
        self.assertFalse(marker.deleted)
        self.assertEqual(marker.geometry["type"], "Point")
        self.assertEqual(marker.properties["name"], "Public toilet")
        self.assertEqual(marker.source_url, "https://example.test/data.json")

    def test_source_identity_is_unique_within_dataset(self):
        values = {
            "dataset_label": "toilets",
            "source_id": "12",
            "source_url": "https://example.test/data.json",
            "geometry": {"type": "Point", "coordinates": [4.9, 52.3]},
            "properties": {},
        }
        MapMarker.objects.create(**values)

        with self.assertRaises(IntegrityError), transaction.atomic():
            MapMarker.objects.create(**values)

        MapMarker.objects.create(**{**values, "dataset_label": "other"})

    def test_dataset_sync_state_stores_last_successful_sync(self):
        state = MapDatasetSyncState.objects.create(dataset_label="toilets")

        self.assertIsNone(state.last_successful_sync)
