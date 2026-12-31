import logging
import math
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Callable

from django.db import transaction
from django.utils import timezone

from contact.models import (
    DEFAULT_MAP_DATASET_ALERT_DAYS,
    MapDatasetAlertConfig,
    MapDatasetSyncState,
    MapMarker,
)
from contact.services.taps import TapService
from contact.services.toilets import ToiletService

logger = logging.getLogger(__name__)

MARKER_DELETION_DELAY = timedelta(days=7)
_GEOMETRY_COORDINATE_DEPTHS = {
    "Point": 0,
    "MultiPoint": 1,
    "LineString": 1,
    "MultiLineString": 2,
    "Polygon": 2,
    "MultiPolygon": 3,
}


@dataclass(frozen=True)
class DatasetConfig:
    """Fetch configuration for one independently synchronized dataset."""

    label: str
    source_url: str
    fetch_features: Callable[[], list[dict]]


def _fetch_toilet_features() -> list[dict]:
    return ToiletService().get_items()


def _fetch_tap_features() -> list[dict]:
    return TapService().get_items()


DEFAULT_DATASETS = (
    DatasetConfig(
        label="toilets",
        source_url=ToiletService.data_url,
        fetch_features=_fetch_toilet_features,
    ),
    DatasetConfig(
        label="taps",
        source_url=TapService.data_url,
        fetch_features=_fetch_tap_features,
    ),
)


def sync_map_data(
    datasets: tuple[DatasetConfig, ...] | list[DatasetConfig] = DEFAULT_DATASETS,
    now: datetime | None = None,
) -> list[str]:
    """Synchronize every dataset and return the labels that failed."""
    sync_time = now or timezone.now()
    failed_datasets = []
    for dataset in datasets:
        logger.info(f"Synchronizing dataset: {dataset.label}")
        if not _sync_dataset(dataset, sync_time):
            failed_datasets.append(dataset.label)
    _log_stale_datasets(datasets, sync_time)
    return failed_datasets


def _sync_dataset(dataset: DatasetConfig, sync_time: datetime) -> bool:
    try:
        features = validate_features(dataset.fetch_features())
        _apply_dataset(dataset, features, sync_time)
    except Exception:
        logger.exception(
            "Failed to synchronize map dataset",
            extra={"dataset": dataset.label},
        )
        return False
    return True


def validate_features(features: object) -> list[dict]:
    """Reject incomplete feature data before any dataset writes begin."""
    if not isinstance(features, list):
        raise ValueError("Dataset features must be a list")

    validated = []
    seen_ids = set()
    for feature in features:
        if not isinstance(feature, dict) or feature.get("type") != "Feature":
            raise ValueError("Each dataset item must be a GeoJSON Feature")
        source_id = feature.get("id")
        if (
            isinstance(source_id, bool)
            or not isinstance(source_id, (str, int, float))
            or not str(source_id).strip()
            or isinstance(source_id, float)
            and not math.isfinite(source_id)
        ):
            raise ValueError("Each GeoJSON Feature must have a non-empty id")
        source_id = str(source_id)
        if source_id in seen_ids:
            raise ValueError(f"Duplicate GeoJSON Feature id: {source_id}")
        seen_ids.add(source_id)

        geometry = feature.get("geometry")
        properties = feature.get("properties")
        if not _valid_geometry(geometry):
            raise ValueError(f"Invalid geometry for GeoJSON Feature {source_id}")
        if not isinstance(properties, dict):
            raise ValueError(f"Invalid properties for GeoJSON Feature {source_id}")
        validated.append(
            {
                "source_id": source_id,
                "geometry": geometry,
                "properties": properties,
            }
        )
    return validated


def _is_position(value: object) -> bool:
    if not isinstance(value, list) or not 2 <= len(value) <= 3:
        return False
    longitude, latitude = value[:2]
    if not all(
        isinstance(coordinate, (int, float))
        and not isinstance(coordinate, bool)
        and math.isfinite(coordinate)
        for coordinate in value
    ):
        return False
    return -180 <= longitude <= 180 and -90 <= latitude <= 90


def _valid_coordinates(coordinates: object, depth: int) -> bool:
    if depth == 0:
        return _is_position(coordinates)
    return (
        isinstance(coordinates, list)
        and bool(coordinates)
        and all(_valid_coordinates(item, depth - 1) for item in coordinates)
    )


def _valid_geometry(geometry: object) -> bool:
    if not isinstance(geometry, dict):
        return False
    geometry_type = geometry.get("type")
    if geometry_type == "GeometryCollection":
        geometries = geometry.get("geometries")
        return isinstance(geometries, list) and all(
            _valid_geometry(item) for item in geometries
        )

    depth = _GEOMETRY_COORDINATE_DEPTHS.get(geometry_type)
    if depth is None:
        return False
    coordinates = geometry.get("coordinates")
    if not _valid_coordinates(coordinates, depth):
        return False
    if geometry_type == "LineString":
        return len(coordinates) >= 2
    if geometry_type == "MultiLineString":
        return all(len(line) >= 2 for line in coordinates)
    if geometry_type == "Polygon":
        return all(len(ring) >= 4 and ring[0] == ring[-1] for ring in coordinates)
    if geometry_type == "MultiPolygon":
        return all(
            len(ring) >= 4 and ring[0] == ring[-1]
            for polygon in coordinates
            for ring in polygon
        )
    return True


def _apply_dataset(
    dataset: DatasetConfig, features: list[dict], sync_time: datetime
) -> None:
    with transaction.atomic():
        sync_state, _ = MapDatasetSyncState.objects.get_or_create(
            dataset_label=dataset.label,
            defaults={"last_successful_sync": None},
        )
        sync_state = MapDatasetSyncState.objects.select_for_update().get(
            pk=sync_state.pk
        )
        if (
            sync_state.last_successful_sync is not None
            and sync_time < sync_state.last_successful_sync
        ):
            raise ValueError(
                f"Fetched snapshot for {dataset.label} predates its last successful sync"
            )

        MapMarker.objects.bulk_create(
            [
                MapMarker(
                    dataset_label=dataset.label,
                    source_id=feature["source_id"],
                    source_url=dataset.source_url,
                    geometry=feature["geometry"],
                    properties=feature["properties"],
                    updated_at=sync_time,
                    deleted=False,
                )
                for feature in features
            ],
            update_conflicts=True,
            update_fields=[
                "source_url",
                "geometry",
                "properties",
                "updated_at",
                "deleted",
            ],
            unique_fields=["dataset_label", "source_id"],
        )

        MapMarker.objects.filter(
            dataset_label=dataset.label,
            deleted=False,
            updated_at__lte=sync_time - MARKER_DELETION_DELAY,
        ).update(deleted=True)
        sync_state.last_successful_sync = sync_time
        sync_state.save(update_fields=["last_successful_sync"])


def _log_stale_datasets(
    datasets: tuple[DatasetConfig, ...] | list[DatasetConfig], sync_time: datetime
) -> None:
    dataset_labels = [dataset.label for dataset in datasets]
    alert_configs = MapDatasetAlertConfig.objects.filter(
        dataset_label__in=dataset_labels
    ).in_bulk(field_name="dataset_label")
    last_successful_syncs = dict(
        MapDatasetSyncState.objects.filter(
            dataset_label__in=dataset_labels
        ).values_list("dataset_label", "last_successful_sync")
    )

    for dataset in datasets:
        config = alert_configs.get(dataset.label)
        if config is not None and not config.alerting_enabled:
            continue

        alert_days = (
            config.alert_days if config is not None else DEFAULT_MAP_DATASET_ALERT_DAYS
        )
        last_successful_sync = last_successful_syncs.get(dataset.label)

        if last_successful_sync is None or last_successful_sync < (
            sync_time - timedelta(days=alert_days)
        ):
            age_description = "a week" if alert_days == 7 else f"{alert_days} days"
            logger.error(
                f"No successful update for configured map dataset in over {age_description}",
                extra={
                    "dataset": dataset.label,
                    "last_successful_sync": last_successful_sync,
                },
            )
