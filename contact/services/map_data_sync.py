import logging
import math
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Callable

from django.db import transaction
from django.db.models import QuerySet
from django.utils import timezone

from contact.models import MapDatasetSyncState, MapMarker
from contact.services.toilets import ToiletService

logger = logging.getLogger(__name__)

STALE_AFTER = timedelta(days=7)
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
    return ToiletService().get_sync_features()


DEFAULT_DATASETS = (
    DatasetConfig(
        label="toilets",
        source_url=ToiletService.data_url,
        fetch_features=_fetch_toilet_features,
    ),
)


def _is_position(value: object) -> bool:
    return (
        isinstance(value, list)
        and len(value) >= 2
        and all(
            isinstance(coordinate, (int, float))
            and not isinstance(coordinate, bool)
            and math.isfinite(coordinate)
            for coordinate in value
        )
    )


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


def sync_map_data(
    datasets: tuple[DatasetConfig, ...] | list[DatasetConfig] = DEFAULT_DATASETS,
    now: datetime | None = None,
) -> None:
    """Synchronize each configured dataset in an isolated transaction."""
    sync_time = now or timezone.now()
    for dataset in datasets:
        _sync_dataset(dataset, sync_time)
    _log_stale_datasets(datasets, sync_time)


def _sync_dataset(dataset: DatasetConfig, sync_time: datetime) -> None:
    try:
        features = validate_features(dataset.fetch_features())
        _apply_dataset(dataset, features, sync_time)
    except Exception:
        logger.exception(
            "Failed to synchronize map dataset",
            extra={"dataset": dataset.label},
        )


def _apply_dataset(
    dataset: DatasetConfig, features: list[dict], sync_time: datetime
) -> None:
    source_ids = []
    with transaction.atomic():
        for feature in features:
            source_id = feature["source_id"]
            source_ids.append(source_id)
            MapMarker.objects.update_or_create(
                dataset_label=dataset.label,
                source_id=source_id,
                defaults={
                    "source_url": dataset.source_url,
                    "geometry": feature["geometry"],
                    "properties": feature["properties"],
                    "updated_at": sync_time,
                    "deleted": False,
                },
            )

        stale_markers: QuerySet[MapMarker] = MapMarker.objects.filter(
            dataset_label=dataset.label,
            deleted=False,
            updated_at__lte=sync_time - STALE_AFTER,
        )
        if source_ids:
            stale_markers = stale_markers.exclude(source_id__in=source_ids)
        stale_markers.update(deleted=True)

        MapDatasetSyncState.objects.update_or_create(
            dataset_label=dataset.label,
            defaults={"last_successful_sync": sync_time},
        )


def _log_stale_datasets(
    datasets: tuple[DatasetConfig, ...] | list[DatasetConfig], sync_time: datetime
) -> None:
    stale_before = sync_time - STALE_AFTER
    for dataset in datasets:
        state = MapDatasetSyncState.objects.filter(dataset_label=dataset.label).first()
        if state is None or state.last_successful_sync is None:
            last_successful_sync = None
        else:
            last_successful_sync = state.last_successful_sync

        if last_successful_sync is None or last_successful_sync < stale_before:
            logger.error(
                "No successful update for configured map dataset in over a week",
                extra={
                    "dataset": dataset.label,
                    "last_successful_sync": last_successful_sync,
                },
            )
