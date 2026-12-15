import logging
import re
from dataclasses import dataclass
from typing import Any
from urllib.parse import urljoin

import requests
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db import DatabaseError
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_fixed

from core.services.waste_device import FRACTION_COLUMN_MAPPING
from notification.models.waste_guide_models import WasteDevice
from waste.constants import WASTE_TYPES_MAPPING
from waste.serializers.waste_device_update_serializers import (
    WasteDeviceUpdateRecordSerializer,
)

logger = logging.getLogger(__name__)

BAG_BATCH_SIZE = 50
API_PAGE_SIZE = 50
REQUEST_TIMEOUT_SECONDS = 30
TIMEOUT_ATTEMPTS = 4
RETRY_DELAY_SECONDS = 1
POSTCODE_PATTERN = re.compile(r"^\d{4}(?:\s?[A-Za-z]{2})?$")


@dataclass
class WasteDeviceUpdateResult:
    unique_bags: int = 0
    successful: int = 0
    failed: int = 0
    skipped: int = 0
    devices_updated: int = 0


class ConflictingWasteDataError(ValueError):
    """Raised when one address has incompatible values for a single model field."""


class WasteDeviceUpdateService:
    def update_all(self) -> WasteDeviceUpdateResult:
        self._validate_configuration()
        result = WasteDeviceUpdateResult()
        batch: list[str] = []

        bag_ids = (
            WasteDevice.objects.order_by("bag_nummeraanduiding_id")
            .values_list("bag_nummeraanduiding_id", flat=True)
            .distinct()
            .iterator(chunk_size=BAG_BATCH_SIZE)
        )
        for bag_id in bag_ids:
            if bag_id is None or not bag_id.strip():
                result.skipped += 1
                logger.warning("Skipping waste device with a blank BAG ID")
                continue
            batch.append(bag_id)
            if len(batch) == BAG_BATCH_SIZE:
                self._process_batch(batch, result)
                batch = []

        if batch:
            self._process_batch(batch, result)

        logger.info(
            "Waste address refresh finished",
            extra={
                "unique_bags": result.unique_bags,
                "successful_bags": result.successful,
                "failed_bags": result.failed,
                "skipped_blank_ids": result.skipped,
                "devices_updated": result.devices_updated,
            },
        )
        return result

    def _process_batch(
        self, bag_ids: list[str], result: WasteDeviceUpdateResult
    ) -> None:
        result.unique_bags += len(bag_ids)
        try:
            records = self._fetch_batch(bag_ids)
        except (
            requests.RequestException,
            ValueError,
            ValidationError,
        ):
            result.failed += len(bag_ids)
            logger.exception(
                "Unable to fetch waste address batch",
                extra={"bag_ids": bag_ids},
            )
            return

        records_by_bag: dict[str, list[dict[str, Any]]] = {
            bag_id: [] for bag_id in bag_ids
        }
        requested_ids = set(bag_ids)
        for record in records:
            bag_id = record["bagNummeraanduidingId"]
            if bag_id not in requested_ids:
                logger.warning(
                    "Ignoring unrequested waste address record",
                    extra={"bag_id": bag_id},
                )
                continue
            records_by_bag[bag_id].append(record)

        for bag_id, bag_records in records_by_bag.items():
            if not bag_records:
                result.failed += 1
                logger.warning(
                    "No waste address records returned",
                    extra={"bag_id": bag_id},
                )
                continue
            try:
                updates = self._build_updates(bag_id, bag_records)
            except ConflictingWasteDataError:
                result.failed += 1
                logger.exception(
                    "Conflicting waste address data; preserving stored values",
                    extra={"bag_id": bag_id},
                )
                continue
            if not updates:
                result.failed += 1
                logger.warning(
                    "Waste address response has no usable route or postcode",
                    extra={"bag_id": bag_id},
                )
                continue

            updates["routes_updated_at"] = timezone.now()
            try:
                updated_rows = WasteDevice.objects.filter(
                    bag_nummeraanduiding_id=bag_id
                ).update(**updates)
            except DatabaseError:
                result.failed += 1
                logger.exception(
                    "Unable to persist waste address update",
                    extra={"bag_id": bag_id},
                )
                continue

            if not updated_rows:
                result.failed += 1
                logger.warning(
                    "No devices still match waste address",
                    extra={"bag_id": bag_id},
                )
                continue
            result.successful += 1
            result.devices_updated += updated_rows

    def _fetch_batch(self, bag_ids: list[str]) -> list[dict[str, Any]]:
        url = settings.WASTE_GUIDE_URL
        params = {
            "bagNummeraanduidingId[in]": ",".join(bag_ids),
            "_pageSize": API_PAGE_SIZE,
        }
        headers = {"User-Agent": "Mozilla/5.0"}
        if settings.ENVIRONMENT_SLUG in ("a", "p"):
            headers["X-Api-Key"] = settings.WASTE_GUIDE_API_KEY

        records = []
        seen_urls = set()
        while url:
            if url in seen_urls:
                raise ValueError(f"Repeated waste API pagination link: {url}")
            seen_urls.add(url)
            payload = self._get_page(url, headers=headers, params=params)
            params = None
            if not isinstance(payload, dict):
                raise ValueError("Waste API response must be an object")
            embedded = payload.get("_embedded", {})
            if not isinstance(embedded, dict):
                raise ValueError("Waste API _embedded field must be an object")
            page_records = embedded.get("afvalwijzer", [])
            if not isinstance(page_records, list):
                raise ValueError("Waste API afvalwijzer field must be a list")
            serializer = WasteDeviceUpdateRecordSerializer(data=page_records, many=True)
            serializer.is_valid(raise_exception=True)
            records.extend(serializer.validated_data)

            links = payload.get("_links", {})
            if not isinstance(links, dict):
                raise ValueError("Waste API _links field must be an object")
            next_page = links.get("next", {})
            if not isinstance(next_page, dict):
                raise ValueError("Waste API next link must be an object")
            next_link = next_page.get("href")
            if next_link is None:
                url = None
            elif isinstance(next_link, str) and next_link:
                url = urljoin(url, next_link)
            else:
                raise ValueError("Waste API next link must be a non-empty URL")
        return records

    def _build_updates(
        self, bag_id: str, records: list[dict[str, Any]]
    ) -> dict[str, str]:
        updates: dict[str, str] = {}
        values_by_field: dict[str, set[str]] = {}
        for record in records:
            fraction = record.get("afvalwijzerFractieCode")
            route_name = record.get("afvalwijzerRoutenaam")
            if fraction:
                normalized_fraction = WASTE_TYPES_MAPPING.get(fraction, fraction)
                column = FRACTION_COLUMN_MAPPING.get(normalized_fraction.lower())
                if column is None:
                    logger.warning(
                        "Unmapped waste fraction code",
                        extra={"bag_id": bag_id, "fraction": fraction},
                    )
                elif route_name:
                    field_name = f"route_name_{column}"
                    values_by_field.setdefault(field_name, set()).add(route_name)

            postcode = record.get("postcode")
            if postcode:
                match = POSTCODE_PATTERN.fullmatch(postcode)
                if match:
                    values_by_field.setdefault("postal_area", set()).add(
                        match.group(0)[:4]
                    )
                else:
                    logger.warning(
                        "Ignoring unusable waste postcode",
                        extra={"bag_id": bag_id},
                    )

        for field_name, values in values_by_field.items():
            if len(values) > 1:
                raise ConflictingWasteDataError(f"Conflicting values for {field_name}")
            updates[field_name] = values.pop()
        return updates

    @staticmethod
    def _validate_configuration() -> None:
        if not settings.WASTE_GUIDE_URL:
            raise ImproperlyConfigured("WASTE_GUIDE_URL must be configured")
        if settings.ENVIRONMENT_SLUG in ("a", "p") and not settings.WASTE_GUIDE_API_KEY:
            raise ImproperlyConfigured(
                "WASTE_GUIDE_API_KEY must be configured for this environment"
            )

    @retry(
        stop=stop_after_attempt(TIMEOUT_ATTEMPTS),
        wait=wait_fixed(RETRY_DELAY_SECONDS),
        retry=retry_if_exception_type(requests.exceptions.Timeout),
        reraise=True,
    )
    def _get_page(
        self, url: str, *, headers: dict[str, str], params: dict | None
    ) -> dict[str, Any]:
        response = requests.get(
            url,
            headers=headers,
            params=params,
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        return response.json()
