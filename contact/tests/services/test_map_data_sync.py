from datetime import timedelta
from unittest.mock import Mock, patch

from django.test import TestCase
from django.utils import timezone

from contact.models import MapDatasetAlertConfig, MapDatasetSyncState, MapMarker
from contact.services.map_data_sync import (
    DEFAULT_DATASETS,
    DatasetConfig,
    sync_map_data,
)


def feature(source_id: str) -> dict:
    return {
        "id": source_id,
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [4.9, 52.3]},
        "properties": {"name": source_id},
    }


def dataset(label: str, features: list[dict]) -> DatasetConfig:
    return DatasetConfig(
        label=label,
        source_url=f"https://example.test/{label}.json",
        fetch_features=lambda: features,
    )


class MapDataSyncTest(TestCase):
    def test_success(self):
        now = timezone.now()
        datasets = [
            dataset("toilets", [feature("1")]),
            dataset("taps", [feature("1"), feature("2")]),
        ]
        sync_map_data(datasets, now=now)
        self.assertTrue(
            MapMarker.objects.filter(dataset_label="toilets", source_id="1").exists()
        )
        self.assertTrue(
            MapMarker.objects.filter(dataset_label="taps", source_id="1").exists()
        )
        self.assertTrue(
            MapMarker.objects.filter(dataset_label="taps", source_id="2").exists()
        )

    def test_inserts_and_updates_markers_and_refreshes_timestamp(self):
        first_run = timezone.now() - timedelta(days=2)
        sync_map_data([dataset("toilets", [feature("1")])], now=first_run)
        marker = MapMarker.objects.get(dataset_label="toilets", source_id="1")
        original_created_at = marker.created_at
        marker.properties = {"name": "old"}
        marker.updated_at = first_run - timedelta(days=2)
        marker.deleted = True
        marker.save()

        update_time = timezone.now()
        sync_map_data(
            [dataset("toilets", [{**feature("1"), "properties": {"name": "new"}}])],
            now=update_time,
        )

        marker.refresh_from_db()
        self.assertEqual(marker.properties, {"name": "new"})
        self.assertEqual(marker.updated_at, update_time)
        self.assertEqual(marker.created_at, original_created_at)
        self.assertFalse(marker.deleted)

    def test_marks_only_absent_markers_at_least_one_week_old_deleted(self):
        now = timezone.now()
        MapDatasetAlertConfig.objects.update_or_create(
            dataset_label="toilets", defaults={"alert_days": 30}
        )
        old = MapMarker.objects.create(
            dataset_label="toilets",
            source_id="old",
            source_url="https://example.test/toilets.json",
            geometry={"type": "Point", "coordinates": [4.9, 52.3]},
            properties={},
            updated_at=now - timedelta(days=7),
        )
        recent = MapMarker.objects.create(
            dataset_label="toilets",
            source_id="recent",
            source_url="https://example.test/toilets.json",
            geometry={"type": "Point", "coordinates": [4.9, 52.3]},
            properties={},
            updated_at=now - timedelta(days=6),
        )

        sync_map_data([dataset("toilets", [])], now=now)

        old.refresh_from_db()
        recent.refresh_from_db()
        self.assertTrue(old.deleted)
        self.assertFalse(recent.deleted)
        self.assertTrue(MapMarker.objects.filter(pk=old.pk).exists())

    def test_default_alert_configuration_uses_seven_day_threshold(self):
        now = timezone.now()
        config = MapDatasetAlertConfig.objects.create(dataset_label="stale")
        MapDatasetSyncState.objects.create(
            dataset_label="stale", last_successful_sync=now - timedelta(days=8)
        )
        stale_dataset = DatasetConfig(
            "stale",
            "https://example.test/stale",
            Mock(side_effect=ValueError("offline")),
        )

        self.assertTrue(config.alerting_enabled)
        self.assertEqual(config.alert_days, 7)
        with self.assertLogs("contact.services.map_data_sync", level="ERROR") as logs:
            sync_map_data([stale_dataset], now=now)

        self.assertTrue(
            any("No successful update" in record.message for record in logs.records)
        )

    def test_custom_alert_days_are_read_on_each_check(self):
        now = timezone.now()
        config = MapDatasetAlertConfig.objects.create(
            dataset_label="custom", alert_days=14
        )
        MapDatasetSyncState.objects.create(
            dataset_label="custom", last_successful_sync=now - timedelta(days=10)
        )
        stale_dataset = DatasetConfig(
            "custom",
            "https://example.test/custom",
            Mock(side_effect=ValueError("offline")),
        )

        with self.assertLogs("contact.services.map_data_sync", level="ERROR") as logs:
            sync_map_data([stale_dataset], now=now)
        self.assertFalse(
            any("No successful update" in record.message for record in logs.records)
        )

        config.alert_days = 9
        config.save(update_fields=["alert_days"])
        with self.assertLogs("contact.services.map_data_sync", level="ERROR") as logs:
            sync_map_data([stale_dataset], now=now)
        self.assertTrue(
            any("No successful update" in record.message for record in logs.records)
        )

    def test_disabled_alerting_suppresses_stale_and_never_synced_alerts(self):
        now = timezone.now()
        MapDatasetAlertConfig.objects.create(
            dataset_label="stale", alerting_enabled=False
        )
        MapDatasetAlertConfig.objects.create(
            dataset_label="never", alerting_enabled=False
        )
        MapDatasetSyncState.objects.create(
            dataset_label="stale", last_successful_sync=now - timedelta(days=30)
        )
        datasets = [
            DatasetConfig(
                label,
                f"https://example.test/{label}",
                Mock(side_effect=ValueError("offline")),
            )
            for label in ("stale", "never")
        ]

        with self.assertLogs("contact.services.map_data_sync", level="ERROR") as logs:
            sync_map_data(datasets, now=now)

        self.assertFalse(
            any("No successful update" in record.message for record in logs.records)
        )

    def test_empty_collection_is_a_successful_sync_and_cleans_old_records(self):
        now = timezone.now()
        marker = MapMarker.objects.create(
            dataset_label="toilets",
            source_id="old",
            source_url="https://example.test/toilets.json",
            geometry={"type": "Point", "coordinates": [4.9, 52.3]},
            properties={},
            updated_at=now - timedelta(days=8),
        )

        sync_map_data([dataset("toilets", [])], now=now)

        marker.refresh_from_db()
        self.assertTrue(marker.deleted)
        self.assertEqual(
            MapDatasetSyncState.objects.get(
                dataset_label="toilets"
            ).last_successful_sync,
            now,
        )

    def test_failed_dataset_rolls_back_while_later_dataset_succeeds(self):
        now = timezone.now()
        original = MapMarker.objects.create(
            dataset_label="broken",
            source_id="existing",
            source_url="https://example.test/broken.json",
            geometry={"type": "Point", "coordinates": [4.9, 52.3]},
            properties={"name": "unchanged"},
            updated_at=now - timedelta(days=8),
        )
        failing_dataset = dataset("broken", [feature("new")])
        successful_dataset = dataset("good", [feature("good-marker")])
        MapDatasetSyncState.objects.create(dataset_label="broken")
        original_state_save = MapDatasetSyncState.save

        def fail_after_broken_write(state, *args, **kwargs):
            if state.dataset_label == "broken":
                raise RuntimeError("failed to record dataset success")
            return original_state_save(state, *args, **kwargs)

        with (
            self.assertLogs("contact.services.map_data_sync", level="ERROR") as logs,
            patch.object(
                MapDatasetSyncState,
                "save",
                new=fail_after_broken_write,
            ),
        ):
            failed = sync_map_data(
                [failing_dataset, successful_dataset],
                now=now,
            )

        self.assertEqual(failed, ["broken"])
        self.assertTrue(any("broken" in message for message in logs.output))
        original.refresh_from_db()
        self.assertEqual(original.properties, {"name": "unchanged"})
        self.assertFalse(
            MapMarker.objects.filter(dataset_label="broken", source_id="new").exists()
        )
        self.assertFalse(original.deleted)
        self.assertIsNone(
            MapDatasetSyncState.objects.get(dataset_label="broken").last_successful_sync
        )
        self.assertTrue(
            MapMarker.objects.filter(
                dataset_label="good", source_id="good-marker"
            ).exists()
        )
        self.assertTrue(
            MapDatasetSyncState.objects.filter(dataset_label="good").exists()
        )

    def test_failed_extraction_does_not_change_dataset(self):
        now = timezone.now()
        marker = MapMarker.objects.create(
            dataset_label="toilets",
            source_id="old",
            source_url="https://example.test/toilets.json",
            geometry={"type": "Point", "coordinates": [4.9, 52.3]},
            properties={"name": "unchanged"},
            updated_at=now - timedelta(days=8),
        )

        with self.assertLogs("contact.services.map_data_sync", level="ERROR"):
            sync_map_data(
                [
                    DatasetConfig(
                        label="toilets",
                        source_url="https://example.test/toilets.json",
                        fetch_features=Mock(side_effect=ValueError("incomplete")),
                    )
                ],
                now=now,
            )

        marker.refresh_from_db()
        self.assertEqual(marker.properties, {"name": "unchanged"})
        self.assertFalse(marker.deleted)
        self.assertFalse(
            MapDatasetSyncState.objects.filter(dataset_label="toilets").exists()
        )

    def test_invalid_feature_does_not_modify_existing_dataset_data(self):
        now = timezone.now()
        marker = MapMarker.objects.create(
            dataset_label="toilets",
            source_id="old",
            source_url="https://example.test/toilets.json",
            geometry={"type": "Point", "coordinates": [4.9, 52.3]},
            properties={"name": "unchanged"},
            updated_at=now - timedelta(days=8),
        )

        with self.assertLogs("contact.services.map_data_sync", level="ERROR"):
            sync_map_data(
                [dataset("toilets", [{**feature("new"), "geometry": None}])],
                now=now,
            )

        marker.refresh_from_db()
        self.assertEqual(marker.properties, {"name": "unchanged"})
        self.assertFalse(marker.deleted)
        self.assertFalse(MapMarker.objects.filter(source_id="new").exists())
        self.assertFalse(
            MapDatasetSyncState.objects.filter(dataset_label="toilets").exists()
        )

    def test_stale_success_checks_log_error_for_each_dataset(self):
        now = timezone.now()
        MapDatasetSyncState.objects.create(
            dataset_label="stale", last_successful_sync=now - timedelta(days=8)
        )
        MapDatasetSyncState.objects.create(
            dataset_label="fresh", last_successful_sync=now - timedelta(days=1)
        )
        MapDatasetSyncState.objects.create(dataset_label="null")
        datasets = [
            DatasetConfig(
                label,
                f"https://example.test/{label}",
                Mock(side_effect=ValueError("offline")),
            )
            for label in ("stale", "fresh", "null", "never")
        ]

        with self.assertLogs("contact.services.map_data_sync", level="ERROR") as logs:
            sync_map_data(datasets, now=now)

        stale_errors = [
            record.dataset
            for record in logs.records
            if "No successful update" in record.message
        ]
        self.assertEqual(len(stale_errors), 3)
        self.assertCountEqual(stale_errors, ["stale", "null", "never"])

    def test_default_configuration_contains_toilets_and_taps(self):

        self.assertEqual(
            [configured.label for configured in DEFAULT_DATASETS], ["toilets", "taps"]
        )
