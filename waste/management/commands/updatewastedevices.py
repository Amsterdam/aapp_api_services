from django.core.management.base import BaseCommand

from waste.services.waste_device_update import WasteDeviceUpdateService


class Command(BaseCommand):
    help = "Refresh registered waste device routes and postal areas"

    def handle(self, *args, **options):
        result = WasteDeviceUpdateService().update_all()
        self.stdout.write(
            self.style.SUCCESS(
                "Waste address refresh complete: "
                f"{result.unique_bags} unique BAG IDs, "
                f"{result.successful} updated, {result.failed} failed, "
                f"{result.skipped} skipped, "
                f"{result.devices_updated} device rows updated."
            )
        )
