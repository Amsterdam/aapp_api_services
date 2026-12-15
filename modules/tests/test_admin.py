from datetime import timedelta
from unittest.mock import patch

from django.contrib import admin
from django.contrib.admin.widgets import BaseAdminDateWidget
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from freezegun import freeze_time
from model_bakery import baker

from modules.admin.notification_admin import NotificationAdmin
from modules.models import Maintenance, Module, Notification
from modules.services.notification import NotificationService
from notification.models.notification_models import Device, ScheduledNotification


@override_settings(
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
        },
    }
)
class TestMaintenanceAdmin(TestCase):
    databases = {"default", "notification"}

    def setUp(self):
        self.user = baker.make(User, is_staff=True, is_superuser=True)
        self.request = RequestFactory().get("/admin/modules/maintenance/add/")
        self.request.user = self.user
        self.future_date = timezone.localtime(
            timezone.now() + timedelta(days=2)
        ).replace(second=0, microsecond=0)

    def test_scheduled_messages_show_errors_on_missing_body_fields(self):
        module = baker.make(Module)
        admin_instance = admin.site.get_model_admin(Maintenance)
        form = admin_instance.get_form(self.request)(
            data={
                "module": module.pk,
                "button_label": "Bekijk op Amsterdam.nl",
                "notification_center_at_0": self.future_date.strftime("%Y-%m-%d"),
                "notification_center_at_1": "13:37",
                "module_alert_title": "Maintenance alert",
                "module_alert_at_0": self.future_date.strftime("%Y-%m-%d"),
                "module_alert_at_1": "14:37",
            }
        )
        self.assertFalse(form.is_valid())
        self.assertEqual(set(form.errors), {"notification_body", "module_alert_body"})

    def test_admin_form_creates_and_edits_without_module_side_effects(
        self,
    ):
        module = baker.make(Module)
        original = Module.objects.values().get(pk=module.pk)
        admin_instance = admin.site.get_model_admin(Maintenance)
        data = {
            "module": module.pk,
            "notification_body": "Planned maintenance",
            "module_alert_body": "Unavailable soon",
            "module_alert_title": "Maintenance alert",
            "fallback_url": "https://amsterdam.nl/maintenance",
            "app_reason": "Maintenance",
            "button_label": "Read more",
        }
        for field in (
            "notification_center_at",
            "module_alert_at",
            "module_offline_at",
        ):
            data[f"{field}_0"] = self.future_date.strftime("%Y-%m-%d")
            data[f"{field}_1"] = self.future_date.strftime("%H:%M")
        form = admin_instance.get_form(self.request)(data=data)
        self.assertTrue(form.is_valid(), form.errors)
        maintenance = form.save(commit=False)
        admin_instance.save_model(self.request, maintenance, form, change=False)
        self.assertIsNotNone(maintenance.pk)
        self.assertEqual(Module.objects.values().get(pk=module.pk), original)

        data["module_alert_body"] = "Updated alert"
        form = admin_instance.get_form(self.request, obj=maintenance)(
            data=data, instance=maintenance
        )
        self.assertTrue(form.is_valid(), form.errors)
        admin_instance.save_model(
            self.request, form.save(commit=False), form, change=True
        )
        maintenance.refresh_from_db()
        self.assertEqual(maintenance.module_alert_body, "Updated alert")
        self.assertEqual(Module.objects.values().get(pk=module.pk), original)

    def save_maintenance(self, maintenance, change=True):
        admin_instance = admin.site.get_model_admin(Maintenance)
        maintenance.full_clean()
        admin_instance.save_model(self.request, maintenance, None, change=change)

    def test_schedule_update_and_clear_notification(self):
        devices = baker.make(Device, _quantity=2)
        maintenance = baker.prepare(
            Maintenance,
            module=baker.make(Module, slug="city-pass"),
            notification_center_at=self.future_date,
            notification_body="Onderhoud aangekondigd",
        )
        self.save_maintenance(maintenance, change=False)
        scheduled = ScheduledNotification.objects.get()
        self.assertEqual(scheduled.title, "Gepland onderhoud")
        self.assertEqual(scheduled.body, maintenance.notification_body)
        self.assertEqual(scheduled.module_slug, "city-pass")
        self.assertEqual(scheduled.notification_type, "city-pass:maintenance")
        self.assertEqual(
            scheduled.context,
            {"type": "city-pass:maintenance", "module_slug": "city-pass"},
        )
        self.assertFalse(scheduled.make_push)
        self.assertTrue(scheduled.is_ready)
        self.assertCountEqual(scheduled.devices.all(), devices)

        maintenance.notification_center_at += timedelta(days=1)
        maintenance.notification_body = "Gewijzigd onderhoud"
        self.save_maintenance(maintenance)
        scheduled.refresh_from_db()
        self.assertEqual(ScheduledNotification.objects.count(), 1)
        self.assertEqual(scheduled.scheduled_for, maintenance.notification_center_at)
        self.assertEqual(scheduled.body, maintenance.notification_body)
        self.assertFalse(scheduled.make_push)

        maintenance.notification_center_at = None
        self.save_maintenance(maintenance)
        self.assertFalse(ScheduledNotification.objects.exists())

    def test_module_cannot_be_changed_after_creation(self):
        maintenance = baker.make(
            Maintenance,
            notification_center_at=self.future_date,
            notification_body="Onderhoud",
        )
        self.save_maintenance(maintenance)
        scheduled = ScheduledNotification.objects.get()
        original_module_id = maintenance.module_id
        maintenance.module = baker.make(Module, slug="parking")
        with self.assertRaisesMessage(
            ValidationError, "De module kan na het aanmaken niet worden gewijzigd."
        ):
            self.save_maintenance(maintenance)
        maintenance.refresh_from_db()
        scheduled.refresh_from_db()
        self.assertEqual(maintenance.module_id, original_module_id)
        self.assertEqual(scheduled.module_slug, maintenance.module.slug)
        self.assertEqual(scheduled.context["module_slug"], maintenance.module.slug)

    def test_schedule_is_saved_when_deadline_passes_during_save(self):
        """
        Validate one second before the deadline, then advance the clock by two
        seconds during the base admin save. For both creation and an unlocked
        edit, assert that a ready schedule exists at the newly requested time:
        creation must not skip scheduling, and editing must not keep the old time.
        """
        admin_instance = admin.site.get_model_admin(Maintenance)
        original_save_model = admin.ModelAdmin.save_model
        for change in (False, True):
            with self.subTest(change=change):
                maintenance = baker.prepare(
                    Maintenance,
                    module=baker.make(Module),
                    notification_center_at=self.future_date + timedelta(days=1),
                    notification_body="Onderhoud",
                )
                if change:
                    self.save_maintenance(maintenance, change=False)
                maintenance.notification_center_at = self.future_date

                with freeze_time(self.future_date - timedelta(seconds=1)) as clock:
                    maintenance.full_clean()

                    def save_after_deadline(*args):
                        clock.tick(timedelta(seconds=2))
                        original_save_model(*args)

                    with patch.object(
                        admin.ModelAdmin,
                        "save_model",
                        autospec=True,
                        side_effect=save_after_deadline,
                    ):
                        admin_instance.save_model(
                            self.request, maintenance, None, change=change
                        )

                scheduled = ScheduledNotification.objects.get(
                    identifier=f"{maintenance.module.slug}_maintenance_{maintenance.pk}"
                )
                self.assertEqual(scheduled.scheduled_for, self.future_date)
                self.assertEqual(scheduled.body, "Onderhoud")
                self.assertTrue(scheduled.is_ready)

    def test_missing_schedule_is_not_recreated_within_lock_window(self):
        """
        Remove an existing schedule, then save an unrelated change thirty seconds
        before delivery, inside the one-minute lock window. Assert that the change
        persists but the missing schedule is not recreated, since its absence
        alone cannot establish whether the announcement was already processed.
        """
        maintenance = baker.make(
            Maintenance,
            notification_center_at=self.future_date,
            notification_body="Onderhoud",
        )
        self.save_maintenance(maintenance)
        ScheduledNotification.objects.get().delete()

        with freeze_time(self.future_date - timedelta(seconds=30)):
            maintenance.app_reason = "Updated reason"
            self.save_maintenance(maintenance)

        maintenance.refresh_from_db()
        self.assertEqual(maintenance.app_reason, "Updated reason")
        self.assertFalse(ScheduledNotification.objects.exists())

    def test_delete_single_and_bulk_remove_schedules(self):
        admin_instance = admin.site.get_model_admin(Maintenance)
        records = baker.make(
            Maintenance,
            notification_center_at=self.future_date,
            notification_body="Onderhoud",
            _quantity=3,
        )
        for maintenance in records:
            self.save_maintenance(maintenance)
        admin_instance.delete_model(self.request, records[0])
        self.assertEqual(ScheduledNotification.objects.count(), 2)
        admin_instance.delete_queryset(self.request, Maintenance.objects.all())
        self.assertFalse(ScheduledNotification.objects.exists())
        self.assertFalse(Maintenance.objects.exists())

    def test_edit_after_delivery_preserves_notification_and_does_not_reschedule(self):
        maintenance = baker.make(
            Maintenance,
            notification_center_at=self.future_date,
            notification_body="Onderhoud",
        )
        self.save_maintenance(maintenance)
        ScheduledNotification.objects.get().delete()
        original_module_id = maintenance.module_id
        with freeze_time(self.future_date + timedelta(seconds=30)):
            readonly = admin.site.get_model_admin(Maintenance).get_readonly_fields(
                self.request, maintenance
            )
            self.assertIn("notification_center_at", readonly)
            self.assertIn("notification_title", readonly)
            self.assertIn("notification_body", readonly)
            self.assertNotIn("app_reason", readonly)
            maintenance.app_reason = "Gewijzigde reden"
            self.save_maintenance(maintenance)
            maintenance.refresh_from_db()
            self.assertEqual(maintenance.app_reason, "Gewijzigde reden")
            self.assertEqual(maintenance.module_id, original_module_id)
            self.assertEqual(maintenance.notification_center_at, self.future_date)
            self.assertEqual(maintenance.notification_title, "Gepland onderhoud")
            self.assertEqual(maintenance.notification_body, "Onderhoud")
            self.assertFalse(ScheduledNotification.objects.exists())

    def test_admin_rejects_changes_to_readonly_fields(self):
        maintenance = baker.make(
            Maintenance,
            notification_center_at=self.future_date,
            notification_body="Onderhoud",
        )
        self.save_maintenance(maintenance)
        self.client.force_login(self.user)
        url = reverse("admin:modules_maintenance_change", args=[maintenance.pk])
        other_module = baker.make(Module)
        cases = [
            (
                {"module": other_module.pk},
                "De module kan na het aanmaken niet worden gewijzigd.",
            ),
            (
                {"notification_title": "Gewijzigde titel"},
                "De notificatie kan vanaf een minuut voor verzending niet worden gewijzigd.",
            ),
            (
                {"notification_body": "Gewijzigd bericht"},
                "De notificatie kan vanaf een minuut voor verzending niet worden gewijzigd.",
            ),
            (
                {
                    "notification_center_at_0": "",
                    "notification_center_at_1": "",
                },
                "De notificatie kan vanaf een minuut voor verzending niet worden gewijzigd.",
            ),
            (
                {
                    "notification_center_at_0": (
                        self.future_date + timedelta(days=1)
                    ).strftime("%Y-%m-%d"),
                    "notification_center_at_1": self.future_date.strftime("%H:%M"),
                },
                "De notificatie kan vanaf een minuut voor verzending niet worden gewijzigd.",
            ),
        ]
        with freeze_time(self.future_date - timedelta(seconds=30)):
            for changes, message in cases:
                with self.subTest(changes=changes):
                    response = self.client.post(
                        url,
                        {
                            "button_label": maintenance.button_label,
                            "app_reason": "Must not be saved",
                            **changes,
                        },
                    )
                    self.assertEqual(response.status_code, 200)
                    form = response.context["adminform"].form
                    self.assertIn(message, form.non_field_errors())
                    maintenance.refresh_from_db()
                    self.assertNotEqual(maintenance.app_reason, "Must not be saved")
                    self.assertEqual(
                        ScheduledNotification.objects.get().body, "Onderhoud"
                    )

    def test_stale_admin_form_allows_unchanged_locked_notification(self):
        maintenance = baker.make(
            Maintenance,
            notification_center_at=self.future_date,
            notification_body="Onderhoud",
        )
        self.save_maintenance(maintenance)
        self.client.force_login(self.user)
        url = reverse("admin:modules_maintenance_change", args=[maintenance.pk])
        response = self.client.get(url)
        self.assertIn(
            "notification_center_at", response.context["adminform"].form.fields
        )

        with freeze_time(self.future_date - timedelta(seconds=30)):
            response = self.client.post(
                url,
                {
                    "module": maintenance.module_id,
                    "notification_center_at_0": self.future_date.strftime("%Y-%m-%d"),
                    "notification_center_at_1": self.future_date.strftime("%H:%M"),
                    "notification_title": maintenance.notification_title,
                    "notification_body": maintenance.notification_body,
                    "button_label": maintenance.button_label,
                    "app_reason": "Updated reason",
                },
            )
        self.assertEqual(response.status_code, 302)
        maintenance.refresh_from_db()
        self.assertEqual(maintenance.app_reason, "Updated reason")
        self.assertEqual(ScheduledNotification.objects.count(), 1)

    def test_save_rejects_locked_notification_changes(self):
        maintenance = baker.make(
            Maintenance,
            notification_center_at=self.future_date,
            notification_body="Onderhoud",
        )
        self.save_maintenance(maintenance)
        with freeze_time(self.future_date - timedelta(seconds=30)):
            maintenance.notification_body = "Changed"
            with self.assertRaisesMessage(
                ValidationError,
                "De notificatie kan vanaf een minuut voor verzending niet worden gewijzigd.",
            ):
                self.save_maintenance(maintenance)
        maintenance.refresh_from_db()
        self.assertEqual(maintenance.notification_body, "Onderhoud")
        self.assertEqual(ScheduledNotification.objects.get().body, "Onderhoud")

    def test_notification_fields_lock_one_minute_before_delivery(self):
        maintenance = baker.make(
            Maintenance,
            notification_center_at=self.future_date,
            notification_body="Onderhoud",
        )
        admin_instance = admin.site.get_model_admin(Maintenance)
        with freeze_time(self.future_date - timedelta(seconds=30)):
            readonly = admin_instance.get_readonly_fields(self.request, maintenance)

        self.assertIn("notification_center_at", readonly)
        self.assertIn("notification_title", readonly)
        self.assertIn("notification_body", readonly)
        self.assertNotIn("app_reason", readonly)


class TestNotificationAdmin(TestCase):
    databases = {"default", "notification"}

    def setUp(self):
        self.user = baker.make(User, username="mockuser")
        self.notification_service = NotificationService()
        self.factory = RequestFactory()

    def test_delete_removes_scheduled_notification(self):
        # create timestamps
        created_at = timezone.now()
        send_at = created_at + timedelta(hours=2)

        # create notification that should match the scheduled identifier
        notif = baker.make(
            Notification, created_by=self.user, created_at=created_at, send_at=send_at
        )

        self.notification_service.send(notif)

        identifier = self.notification_service._create_identifier(notif.id)

        # sanity check
        self.assertTrue(
            ScheduledNotification.objects.filter(identifier=identifier).exists()
        )

        # call admin delete
        admin_instance = NotificationAdmin(Notification, admin.site)
        request = self.factory.post(
            "/admin/modules/notification/{}/delete/".format(notif.pk)
        )
        request.user = self.user

        admin_instance.delete_model(request, notif)

        # scheduled notification should be deleted and the notification object removed
        self.assertFalse(
            ScheduledNotification.objects.filter(identifier=identifier).exists()
        )
        self.assertFalse(Notification.objects.filter(pk=notif.pk).exists())

    def test_send_at_uses_time_picker_on_time_subwidget(self):
        admin_instance = NotificationAdmin(Notification, admin.site)
        request = self.factory.get("/admin/modules/notification/add/")
        request.user = self.user

        form_class = admin_instance.get_form(request)
        form = form_class()
        widget = form.fields["send_at"].widget

        self.assertIsInstance(widget.widgets[0], BaseAdminDateWidget)
        self.assertEqual(widget.widgets[1].input_type, "time")
        self.assertEqual(widget.widgets[1].format, "%H:%M")
