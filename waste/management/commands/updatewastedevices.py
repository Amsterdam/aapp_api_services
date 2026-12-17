import logging
from datetime import datetime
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
waste_device_update_service = WasteDeviceUpdateService()

BATCH_SIZE = 100


class Command(BaseCommand):
    help = "Refresh registered waste device routes and postal areas"

    def handle(self, *args, **options):

        result_counter = {
            "devices": {
                "total": 0,
                "updated": 0,
            },
            "bag_ids": {
                "total": 0,
                "updated": 0,
                "skipped": 0,
                "failed": 0,
            },
        }

        # get all unique bagids
        bag_ids = list(waste_device_service.get_unique_bag_nummeraanduiding_ids())
        total_devices = waste_device_service.get_total_rows()

        result_counter["bag_ids"]["total"] = len(bag_ids)
        result_counter["devices"]["total"] = total_devices

        # Process bag IDs in batches
        for batch_number, i in enumerate(range(0, len(bag_ids), BATCH_SIZE), start=1):
            logger.info(f"Processing batch: {batch_number}")
            batch_ids = bag_ids[i : i + BATCH_SIZE]

            result_counter = self.process_batch(
                batch_ids, result_counter=result_counter
            )

        logger.info(f"Processing complete. Result summary: {result_counter}")

    def process_batch(
        self, batch_ids: list[str | None], result_counter: dict[str, dict[str, int]]
    ) -> dict[str, dict[str, int]]:

        # filter out None bag IDs
        missing_ids = batch_ids.count(None)
        if missing_ids:
            logger.warning("Skipping waste devices without a BAG ID")
            result_counter["bag_ids"]["skipped"] += missing_ids
        valid_bag_ids = [bag_id for bag_id in batch_ids if bag_id is not None]
        if not valid_bag_ids:
            return result_counter

        records_by_bag: dict[str, list[dict[str, Any]]] = {
            bag_id: [] for bag_id in valid_bag_ids
        }

        try:
            records_by_bag = waste_device_update_service.get_validated_data_for_bag_ids(
                valid_bag_ids, records_by_bag
            )
        except WasteGuideException, ValidationError:
            logger.exception(
                "Unable to fetch waste address batch",
                extra={"bag_ids": valid_bag_ids},
            )
            result_counter["bag_ids"]["failed"] += len(valid_bag_ids)
            return result_counter

        for bag_id, bag_records in records_by_bag.items():
            if not bag_records:
                logger.warning(f"No valid records found for bag ID: {bag_id}")
                result_counter["bag_ids"]["skipped"] += 1
                continue

            # get updates
            updates = self._build_updates(bag_records)
            if not updates:
                logger.warning(f"No updates to apply for bag ID: {bag_id}")
                result_counter["bag_ids"]["skipped"] += 1
                continue

            # Apply updates
            try:
                updated = waste_device_service.update_rows_by_bag_nummeraanduiding_id(
                    bag_id, updates
                )
            except DatabaseError:
                logger.exception(
                    "Unable to persist waste address update",
                    extra={"bag_id": bag_id},
                )
                result_counter["bag_ids"]["failed"] += 1
                continue

            if updated:
                result_counter["bag_ids"]["updated"] += 1
                result_counter["devices"]["updated"] += updated
            else:
                result_counter["bag_ids"]["failed"] += 1

        return result_counter

    @staticmethod
    def _build_updates(
        records: list[dict[str, Any]],
    ) -> dict[str, str | datetime | None]:
        updates: dict[str, str | datetime | None] = {
            f"route_name_{column}": None for column in FRACTION_COLUMN_MAPPING.values()
        }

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
                if updates[field_name] is None:
                    updates[field_name] = route_name

        if postal_area:
            updates["postal_area"] = postal_area

        if not any(updates.values()):
            return {}

        updates["routes_updated_at"] = timezone.now()
        return updates
