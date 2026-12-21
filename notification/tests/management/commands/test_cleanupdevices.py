from datetime import timedelta

from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone
from freezegun import freeze_time
from model_bakery import baker

from notification.management.commands.cleanupdevices import logger
from notification.models.boat_charging_models import BoatChargingSession
from notification.models.burning_guide_models import BurningGuideDevice
from notification.models.notification_models import (
    Device,
    Notification,
    NotificationLast,
    NotificationPushModuleDisabled,
    NotificationPushTypeDisabled,
    ScheduledNotification,
)
from notification.models.waste_guide_models import WasteDevice


@freeze_time("2026-12-21 12:00:00")
class CleanupDevicesTest(TestCase):
    def test_only_devices_older_than_one_year_are_deleted(self):
        cutoff = timezone.now() - timedelta(days=365)
        old_device, boundary_device, recent_device = baker.make(Device, _quantity=3)
        Device.objects.filter(pk=old_device.pk).update(
            last_seen=cutoff - timedelta(microseconds=1)
        )
        Device.objects.filter(pk=boundary_device.pk).update(last_seen=cutoff)

        with self.assertLogs(logger, level="INFO") as log_context:
            call_command("cleanupdevices")

        self.assertSetEqual(
            set(Device.objects.values_list("pk", flat=True)),
            {boundary_device.pk, recent_device.pk},
        )
        self.assertEqual(
            log_context.records[0].getMessage(), "Done removing notification devices"
        )
        self.assertEqual(log_context.records[0].count_deleted, 1)

    @override_settings(DEVICE_RETENTION_PERIOD=timedelta(days=30))
    def test_retention_period_can_be_overridden(self):
        device = baker.make(Device)
        Device.objects.filter(pk=device.pk).update(
            last_seen=timezone.now() - timedelta(days=31)
        )

        call_command("cleanupdevices")

        self.assertFalse(Device.objects.exists())

    def test_related_records_are_deleted_without_affecting_other_devices(self):
        old_device, active_device = baker.make(Device, _quantity=2)
        Device.objects.filter(pk=old_device.pk).update(
            last_seen=timezone.now() - timedelta(days=366)
        )
        related_models = (
            Notification,
            NotificationLast,
            NotificationPushModuleDisabled,
            NotificationPushTypeDisabled,
            WasteDevice,
            BurningGuideDevice,
            BoatChargingSession,
        )
        for model in related_models:
            baker.make(model, device=old_device)
            baker.make(model, device=active_device)
        scheduled_notification = baker.make(
            ScheduledNotification, devices=[old_device, active_device]
        )

        with self.assertLogs(logger, level="INFO") as log_context:
            call_command("cleanupdevices")

        self.assertFalse(Device.objects.filter(pk=old_device.pk).exists())
        self.assertTrue(Device.objects.filter(pk=active_device.pk).exists())
        for model in related_models:
            with self.subTest(model=model.__name__):
                self.assertFalse(model.objects.filter(device=old_device).exists())
                self.assertTrue(model.objects.filter(device=active_device).exists())
        self.assertTrue(
            ScheduledNotification.objects.filter(pk=scheduled_notification.pk).exists()
        )
        self.assertSequenceEqual(
            list(scheduled_notification.devices.all()), [active_device]
        )
        self.assertEqual(log_context.records[0].count_deleted, 1)

    def test_no_matching_devices_is_a_no_op(self):
        device = baker.make(Device)

        with self.assertLogs(logger, level="INFO") as log_context:
            call_command("cleanupdevices")

        self.assertTrue(Device.objects.filter(pk=device.pk).exists())
        self.assertEqual(log_context.records[0].count_deleted, 0)
