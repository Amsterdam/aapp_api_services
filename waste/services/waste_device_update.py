import logging

from django.conf import settings

from waste.services.waste_collection_abstract import WasteCollectionAbstractService

logger = logging.getLogger(__name__)


class WasteDeviceUpdateService(WasteCollectionAbstractService):
    def get_validated_data_for_bag_ids(
        self, bag_ids: list[str], records_by_bag_id: dict
    ) -> dict:
        """
        Get all records for a specific waste type from waste guide API

        Args:
            bag_ids (list[str]): List of bag IDs to fetch data for.
            records_by_bag_id (dict): Dictionary to store records by bag ID.

        Returns:
            dict: A dictionary containing the validated records keyed by bag ID.
        """

        params = {
            "bagNummeraanduidingId[in]": ",".join(bag_ids),
            "_pageSize": 1000,
        }
        next_link = settings.WASTE_GUIDE_URL

        while next_link:
            waste_data_batch, next_link = self.get_validated_data(
                url=next_link, params=params
            )
            params = None

            for record in waste_data_batch:
                bag_id = record.get("bag_id")
                if bag_id not in records_by_bag_id:
                    logger.warning(
                        "Ignoring unrequested waste address record",
                        extra={"bag_id": bag_id},
                    )
                    continue
                records_by_bag_id[bag_id].append(
                    {
                        "bag_id": bag_id,
                        "code": record.get("code", "").lower(),
                        "route_name": record.get("route_name"),
                        "postal_code": record.get("postal_code"),
                    }
                )

        return records_by_bag_id
