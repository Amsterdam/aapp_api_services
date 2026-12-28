import logging

from django.core.management.base import BaseCommand

from contact.services.map_data_sync import sync_map_data

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Synchronize configured map datasets"

    def handle(self, *args, **options):
        failed_data_sets = sync_map_data()

        if failed_data_sets:
            for data_set in failed_data_sets:
                logger.error(f"Failed to sync data set: {data_set}")
        else:
            logger.info("All data sets synced successfully.")
