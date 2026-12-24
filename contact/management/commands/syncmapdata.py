from django.core.management.base import BaseCommand

from contact.services.map_data_sync import sync_map_data


class Command(BaseCommand):
    help = "Synchronize configured map datasets"

    def handle(self, *args, **options):
        sync_map_data()
