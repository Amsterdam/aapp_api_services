import logging

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from notification.models.notification_models import Device

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Remove devices last seen before the device retention period"

    def handle(self, *args, **options) -> None:
        cutoff = timezone.now() - settings.DEVICE_RETENTION_PERIOD
        _, deleted_counts = Device.objects.filter(last_seen__lt=cutoff).delete()
        count = deleted_counts.get(Device._meta.label, 0)
        logger.info(
            "Done removing notification devices", extra={"count_deleted": count}
        )
