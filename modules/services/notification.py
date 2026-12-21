import logging
from datetime import timedelta

from core.services.notification_service import (
    AbstractNotificationService,
    NotificationData,
)
from modules.models import Maintenance, Notification, TestDevice

logger = logging.getLogger(__name__)


class MaintenanceNotificationService(AbstractNotificationService):
    def __init__(self, module_slug: str):
        self.module_slug = module_slug
        self.notification_type = f"{self.module_slug}:maintenance"
        super().__init__()

    def sync(
        self,
        maintenance: Maintenance,
        previous: Maintenance | None,
        notification_locked: bool,
    ):
        if maintenance.is_deleted or maintenance.notification_center_at is None:
            self.delete_maintenance_notification(maintenance)
        elif not notification_locked and (
            maintenance.notification_changed(previous)
            or self.get_scheduled_notification(self._create_identifier(maintenance.pk))
            is None
        ):
            self.send(maintenance)

    def send(self, maintenance: Maintenance):
        if maintenance.notification_center_at is None:
            raise ValueError("Maintenance must have a notification date")
        self.upsert(
            notification=NotificationData(
                title=maintenance.notification_title,
                message=maintenance.notification_body,
                make_push=False,
            ),
            scheduled_for=maintenance.notification_center_at,
            identifier=self._create_identifier(maintenance.pk),
            send_all_devices=True,
        )

    def delete_maintenance_notification(self, maintenance: Maintenance):
        self.delete_scheduled_notification(self._create_identifier(maintenance.pk))

    def _create_identifier(self, maintenance_id: int) -> str:
        if not maintenance_id:
            raise ValueError("Maintenance must be saved before scheduling")
        return f"{self.module_slug}_maintenance_{maintenance_id}"


class NotificationService(AbstractNotificationService):
    module_slug = "modules"
    notification_type = "modules:general-notification"

    def send(self, notification: Notification, is_test_notification: bool = True):
        device_ids = (
            list(TestDevice.objects.values_list("device_id", flat=True))
            if is_test_notification
            else None
        )
        context = {
            "type": self.notification_type,
            "module_slug": self.module_slug,
        }
        if notification.deeplink:
            context["deeplink"] = notification.deeplink
        if notification.url:
            context["url"] = notification.url

        notification_data = NotificationData(
            title=notification.title,
            message=notification.message,
            link_source_id=str(notification.pk),
            device_ids=device_ids,
        )
        scheduled_notification = self.upsert(
            notification=notification_data,
            scheduled_for=notification.send_at,
            expires_at=notification.send_at + timedelta(minutes=30),
            identifier=self._create_identifier(notification.id),
            context=context,
            send_all_devices=not is_test_notification,
        )
        notification.nr_sessions = scheduled_notification.devices.count()
        notification.save()

    def delete_general_notification(self, notification: Notification):
        identifier = self._create_identifier(notification.id)
        self.delete_scheduled_notification(identifier)

    def _create_identifier(self, notification_id: int) -> str:
        if not notification_id:
            raise ValueError(
                "Notification must be saved and have an id to create an identifier"
            )
        return f"{self.module_slug}_app_notification_{notification_id}"
