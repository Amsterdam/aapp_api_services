import asyncio
import logging

import aiohttp
from asgiref.sync import async_to_sync
from django.conf import settings

from waste.serializers.waste_guide_serializers import WasteDataSerializer

logger = logging.getLogger(__name__)


async def _load_addresses(
    addresses: list[str], timeout_total=30.0
) -> dict[str, list[dict] | Exception]:
    timeout = aiohttp.ClientTimeout(total=timeout_total)
    semaphore = asyncio.Semaphore(settings.WASTE_GUIDE_ADDRESS_CONCURRENCY)
    headers = {"User-Agent": "Mozilla/5.0"}
    if settings.ENVIRONMENT_SLUG in ["a", "p"]:
        headers["X-Api-Key"] = settings.WASTE_GUIDE_API_KEY

    async with aiohttp.ClientSession(timeout=timeout) as session:

        async def load_one(address: str) -> tuple[str, list[dict] | Exception]:
            try:
                async with semaphore:
                    async with session.get(
                        settings.WASTE_GUIDE_URL,
                        params={"bagNummeraanduidingId": address},
                        headers=headers,
                    ) as response:
                        response.raise_for_status()
                        payload = await response.json()

                data = payload.get("_embedded", {}).get("afvalwijzer", [])
                serializer = WasteDataSerializer(data=data, many=True)
                serializer.is_valid(raise_exception=True)
                validated = [
                    item for item in serializer.validated_data if item.get("code")
                ]
                return address, validated
            except Exception as error:
                logger.exception("Error fetching waste data for address %s", address)
                return address, error

        results = await asyncio.gather(*(load_one(address) for address in addresses))
    return dict(results)


def load_waste_addresses(
    addresses: list[str],
) -> dict[str, list[dict] | Exception]:
    """Fetch one validated waste-guide response for each distinct address."""
    return async_to_sync(_load_addresses)(addresses)
