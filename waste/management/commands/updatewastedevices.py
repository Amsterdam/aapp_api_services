import logging
from typing import Any

from django.core.management.base import BaseCommand
from django.db import DatabaseError
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from core.services.waste_device import WasteDeviceService
from notification.models.waste_guide_models import FRACTION_COLUMN_MAPPING
from waste.exceptions import WasteGuideException
from waste.services.waste_device_update import WasteDeviceUpdateService

logger = logging.getLogger(__name__)

waste_device_service = WasteDeviceService()

BATCH_SIZE = 10


class Command(BaseCommand):
    help = "Refresh registered waste device routes and postal areas"

    def handle(self, *args, **options):

        result_counter = {
            "total_waste_devices": 0,
            "unique_bag_ids": 0,
            "successful": 0,
            "failed": 0,
            "skipped": 0,
            "processed": 0,
        }

        # get all unique bagids
        bag_ids = waste_device_service.get_unique_bag_nummeraanduiding_ids()
        total_devices = waste_device_service.get_rows_queryset().count()

        result_counter["unique_bag_ids"] = len(bag_ids)
        result_counter["total_waste_devices"] = total_devices

        # Process bag IDs in batches
        for i in range(0, len(bag_ids), BATCH_SIZE):
            logger.info(f"Processing batch: {i}")
            batch_ids = bag_ids[i : i + BATCH_SIZE]

            result_counter = self.process_batch(
                batch_ids, result_counter=result_counter
            )

        logger.info(f"Processing complete. Result summary: {result_counter}")

    def process_batch(self, batch_ids: list[str], result_counter: dict[str, int]):

        # filter out None bag IDs
        batch_ids = [bag_id for bag_id in batch_ids if bag_id is not None]
        if not batch_ids:
            return result_counter

        records_by_bag: dict[str, list[dict[str, Any]]] = {
            bag_id: [] for bag_id in batch_ids
        }

        try:
            records_by_bag = WasteDeviceUpdateService().get_validated_data_for_bag_ids(
                batch_ids, records_by_bag
            )
        except WasteGuideException, ValidationError:
            logger.exception(
                "Unable to fetch waste address batch",
                extra={"bag_ids": batch_ids},
            )
            result_counter["processed"] += len(batch_ids)
            result_counter["failed"] += len(batch_ids)
            return result_counter

        for bag_id, bag_records in records_by_bag.items():
            result_counter["processed"] += 1
            if not bag_records:
                logger.warning(f"No valid records found for bag ID: {bag_id}")
                result_counter["skipped"] += 1
                continue

            # get updates
            updates = self._build_updates(bag_records)
            if not updates:
                logger.warning(f"No updates to apply for bag ID: {bag_id}")
                result_counter["skipped"] += 1
                continue

            # Apply updates
            try:
                updated = WasteDeviceService().update_rows_by_bag_nummeraanduiding_id(
                    bag_id, updates
                )
            except DatabaseError:
                logger.exception(
                    "Unable to persist waste address update",
                    extra={"bag_id": bag_id},
                )
                result_counter["failed"] += 1
                continue

            if updated:
                result_counter["successful"] += updated
            else:
                result_counter["failed"] += 1

        return result_counter

    @staticmethod
    def _build_updates(records: list[dict[str, Any]]) -> dict[str, str] | bool:
        updates = {}

        postal_area = None
        for fraction_data in records:
            route_code = fraction_data.get("code")
            route_name = fraction_data.get("route_name")
            postal_code = fraction_data.get("postal_code")

            if postal_code and not postal_area:
                postal_area = postal_code[:4]

            column_name = FRACTION_COLUMN_MAPPING.get(route_code)
            if not column_name:
                logger.warning(f"Unmapped route code '{route_code}'")
            if column_name and route_name:
                field_name = f"route_name_{column_name}"
                if field_name not in updates:
                    updates[field_name] = route_name

        if postal_area:
            updates["postal_area"] = postal_area

        if not updates:
            return False

        updates["routes_updated_at"] = timezone.now()
        return updates
