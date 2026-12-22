import logging

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from notification.models.notification_models import Device, ScheduledNotification

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Remove devices last seen before the device retention period"

    def handle(self, *args, **options) -> None:
        cutoff = timezone.now() - settings.DEVICE_RETENTION_PERIOD
        with transaction.atomic():
            device_ids = list(
                Device.objects.select_for_update()
                .filter(last_seen__lt=cutoff)
                .values_list("pk", flat=True)
            )
            _, deleted_counts = Device.objects.filter(pk__in=device_ids).delete()
            # Remove scheduled notifications that no longer have any associated devices
            ScheduledNotification.objects.select_for_update().filter(
                devices__isnull=True
            ).delete()
        count = deleted_counts.get(Device._meta.label, 0)
        logger.info(
            "Done removing notification devices", extra={"count_deleted": count}
        )
