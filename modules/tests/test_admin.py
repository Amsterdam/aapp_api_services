from datetime import timedelta
from unittest.mock import patch

from django.contrib import admin
from django.contrib.admin.models import LogEntry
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


def datetime_data(field, value):
    return {
        f"{field}_0": value.strftime("%Y-%m-%d") if value else "",
        f"{field}_1": value.strftime("%H:%M") if value else "",
    }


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
        self.admin = admin.site.get_model_admin(Maintenance)
        self.maintenance_values = {
            "notification_center_at": self.future_date,
            "notification_body": "Onderhoud",
        }

    def save_maintenance(self, maintenance, change=True):
        maintenance.full_clean()
        self.admin.save_model(self.request, maintenance, None, change=change)

    def schedule_maintenance(self):
        maintenance = baker.make(Maintenance, **self.maintenance_values)
        self.save_maintenance(maintenance)
        return maintenance

    def save_form(self, data, instance=None):
        form = self.admin.get_form(self.request, obj=instance)(
            data=data, instance=instance
        )
        self.assertTrue(form.is_valid(), form.errors)
        maintenance = form.save(commit=False)
        self.admin.save_model(
            self.request, maintenance, form, change=instance is not None
        )
        return maintenance

    def notification_form_data(self, maintenance, **changes):
        return {
            "module": maintenance.module_id,
            **datetime_data(
                "notification_center_at", maintenance.notification_center_at
            ),
            "notification_title": maintenance.notification_title,
            "notification_body": maintenance.notification_body,
            "button_label": maintenance.button_label,
            **changes,
        }

    def post_crossing_cutoff(self, url, data, notification_time):
        """Validate at 61 seconds before delivery, then save at the 60-second lock."""
        original_save_form = self.admin.save_form
        with freeze_time(notification_time - timedelta(seconds=61)) as clock:

            def save_at_cutoff(*args, **kwargs):
                clock.tick(timedelta(seconds=1))
                return original_save_form(*args, **kwargs)

            with patch.object(self.admin, "save_form", side_effect=save_at_cutoff):
                return self.client.post(url, data)

    def assert_scheduled_time(self, maintenance, expected):
        maintenance.refresh_from_db()
        self.assertEqual(maintenance.notification_center_at, expected)
        self.assertEqual(ScheduledNotification.objects.get().scheduled_for, expected)

    def test_scheduled_messages_show_errors_on_missing_body_fields(self):
        module = baker.make(Module)
        form = self.admin.get_form(self.request)(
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

    def test_admin_form_creates_and_edits_without_module_side_effects(self):
        module = baker.make(Module)
        original = Module.objects.values().get(pk=module.pk)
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
            data.update(datetime_data(field, self.future_date))
        maintenance = self.save_form(data)
        self.assertIsNotNone(maintenance.pk)
        self.assertEqual(Module.objects.values().get(pk=module.pk), original)

        data["module_alert_body"] = "Updated alert"
        self.save_form(data, instance=maintenance)
        maintenance.refresh_from_db()
        self.assertEqual(maintenance.module_alert_body, "Updated alert")
        self.assertEqual(Module.objects.values().get(pk=module.pk), original)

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
        maintenance = self.schedule_maintenance()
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

    def test_missing_schedule_is_not_recreated_within_lock_window(self):
        """A missing schedule may already have been processed; do not recreate it."""
        maintenance = self.schedule_maintenance()
        ScheduledNotification.objects.get().delete()

        with freeze_time(self.future_date - timedelta(seconds=30)):
            maintenance.app_reason = "Updated reason"
            self.save_maintenance(maintenance)

        maintenance.refresh_from_db()
        self.assertEqual(maintenance.app_reason, "Updated reason")
        self.assertFalse(ScheduledNotification.objects.exists())

    def test_delete_single_and_bulk_remove_schedules(self):
        records = baker.make(Maintenance, **self.maintenance_values, _quantity=3)
        for maintenance in records:
            self.save_maintenance(maintenance)
        self.admin.delete_model(self.request, records[0])
        self.assertEqual(ScheduledNotification.objects.count(), 2)
        self.admin.delete_queryset(self.request, Maintenance.objects.all())
        self.assertFalse(ScheduledNotification.objects.exists())
        self.assertFalse(Maintenance.objects.exists())

    def test_edit_after_delivery_preserves_notification_and_does_not_reschedule(self):
        maintenance = self.schedule_maintenance()
        ScheduledNotification.objects.get().delete()
        original_module_id = maintenance.module_id
        with freeze_time(self.future_date + timedelta(seconds=30)):
            readonly = self.admin.get_readonly_fields(self.request, maintenance)
            self.assertLessEqual(
                {"notification_center_at", "notification_title", "notification_body"},
                set(readonly),
            )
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
        maintenance = self.schedule_maintenance()
        self.client.force_login(self.user)
        url = reverse("admin:modules_maintenance_change", args=[maintenance.pk])
        other_module = baker.make(Module)
        locked_error = (
            "De notificatie kan vanaf een minuut voor verzending niet worden gewijzigd."
        )
        cases = [
            (
                {"module": other_module.pk},
                "De module kan na het aanmaken niet worden gewijzigd.",
            ),
            ({"notification_title": "Gewijzigde titel"}, locked_error),
            ({"notification_body": "Gewijzigd bericht"}, locked_error),
            (datetime_data("notification_center_at", None), locked_error),
            (
                datetime_data(
                    "notification_center_at", self.future_date + timedelta(days=1)
                ),
                locked_error,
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
        maintenance = self.schedule_maintenance()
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
                    **datetime_data("notification_center_at", self.future_date),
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
        maintenance = self.schedule_maintenance()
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

    def test_invalid_notification_time_stays_editable_and_does_not_change_schedule(
        self,
    ):
        """Reject 'now', then correct the same form without reloading it."""
        maintenance = self.schedule_maintenance()
        self.client.force_login(self.user)
        url = reverse("admin:modules_maintenance_change", args=[maintenance.pk])
        with freeze_time(self.future_date - timedelta(hours=2)):
            data = self.notification_form_data(
                maintenance,
                **datetime_data("notification_center_at", timezone.localtime()),
            )
            response = self.client.post(url, data)
            self.assertEqual(response.status_code, 200)
            form = response.context["adminform"].form
            self.assertIn("notification_center_at", form.errors)
            self.assertContains(response, form.errors["notification_center_at"][0])
            self.assertNotIn(
                "notification_center_at", response.context["adminform"].readonly_fields
            )
            for field in (
                "notification_center_at",
                "notification_title",
                "notification_body",
            ):
                self.assertIn(field, form.fields)
            self.assert_scheduled_time(maintenance, self.future_date)

            corrected_time = self.future_date + timedelta(hours=1)
            data.update(datetime_data("notification_center_at", corrected_time))
            self.assertEqual(self.client.post(url, data).status_code, 302)
            self.assert_scheduled_time(maintenance, corrected_time)

    def test_cutoff_crossed_after_form_validation_returns_form_error(self):
        """The existing schedule locks after validation; reject the whole edit."""
        maintenance = self.schedule_maintenance()
        self.client.force_login(self.user)
        url = reverse("admin:modules_maintenance_change", args=[maintenance.pk])
        data = self.notification_form_data(
            maintenance,
            notification_body="Changed announcement",
            app_reason="Unsaved reason",
        )
        response = self.post_crossing_cutoff(url, data, self.future_date)

        self.assertEqual(response.status_code, 200)
        form = response.context["adminform"].form
        self.assertTrue(form.is_bound)
        self.assertIn(
            "De notificatie kan vanaf een minuut voor verzending niet worden gewijzigd.",
            form.non_field_errors(),
        )
        self.assertEqual(form["app_reason"].value(), "Unsaved reason")
        self.assertEqual(form.data["notification_body"], "Changed announcement")
        maintenance.refresh_from_db()
        self.assertEqual(maintenance.notification_body, "Onderhoud")
        self.assertNotEqual(maintenance.app_reason, "Unsaved reason")
        self.assertEqual(ScheduledNotification.objects.get().body, "Onderhoud")
        self.assertFalse(
            LogEntry.objects.filter(object_id=str(maintenance.pk)).exists()
        )

    def test_new_notification_time_is_rechecked_before_save(self):
        """Both adding and rescheduling reject a requested time that becomes locked."""
        maintenance = self.schedule_maintenance()
        self.client.force_login(self.user)
        target = self.future_date - timedelta(hours=1)
        data = self.notification_form_data(
            maintenance,
            notification_body="Changed announcement",
            **datetime_data("notification_center_at", target),
        )
        for change in (False, True):
            with self.subTest(change=change):
                url = (
                    reverse("admin:modules_maintenance_change", args=[maintenance.pk])
                    if change
                    else reverse("admin:modules_maintenance_add")
                )
                response = self.post_crossing_cutoff(url, data, target)
                self.assertEqual(response.status_code, 200)
                form = response.context["adminform"].form
                self.assertIn("notification_center_at", form.errors)
                self.assertContains(response, form.errors["notification_center_at"][0])
                self.assertNotIn(
                    "notification_center_at",
                    response.context["adminform"].readonly_fields,
                )
                self.assertEqual(Maintenance.objects.count(), 1)
                self.assert_scheduled_time(maintenance, self.future_date)

    def test_unrelated_save_validation_errors_are_not_rebound(self):
        """Only update-validation failures become form errors, not sync failures."""
        maintenance = self.schedule_maintenance()
        self.client.force_login(self.user)
        url = reverse("admin:modules_maintenance_change", args=[maintenance.pk])
        with (
            patch.object(
                self.admin,
                "_sync_notification",
                side_effect=ValidationError("Failed sync"),
            ),
            self.assertRaisesMessage(ValidationError, "Failed sync"),
        ):
            self.client.post(url, {"button_label": maintenance.button_label})

    def test_notification_fields_lock_one_minute_before_delivery(self):
        maintenance = baker.make(Maintenance, **self.maintenance_values)
        with freeze_time(self.future_date - timedelta(seconds=30)):
            readonly = self.admin.get_readonly_fields(self.request, maintenance)

        self.assertLessEqual(
            {"notification_center_at", "notification_title", "notification_body"},
            set(readonly),
        )
        self.assertNotIn("app_reason", readonly)


class TestNotificationAdmin(TestCase):
    databases = {"default", "notification"}

    def setUp(self):
        self.user = baker.make(User, username="mockuser")
        self.notification_service = NotificationService()
        self.factory = RequestFactory()

    def test_delete_removes_scheduled_notification(self):
        created_at = timezone.now()
        notif = baker.make(
            Notification,
            created_by=self.user,
            created_at=created_at,
            send_at=created_at + timedelta(hours=2),
        )

        self.notification_service.send(notif)

        identifier = self.notification_service._create_identifier(notif.id)

        self.assertTrue(
            ScheduledNotification.objects.filter(identifier=identifier).exists()
        )

        admin_instance = NotificationAdmin(Notification, admin.site)
        request = self.factory.post(
            "/admin/modules/notification/{}/delete/".format(notif.pk)
        )
        request.user = self.user

        admin_instance.delete_model(request, notif)

        self.assertFalse(
            ScheduledNotification.objects.filter(identifier=identifier).exists()
        )
        self.assertFalse(Notification.objects.filter(pk=notif.pk).exists())

    def test_send_at_uses_time_picker_on_time_subwidget(self):
        admin_instance = NotificationAdmin(Notification, admin.site)
        request = self.factory.get("/admin/modules/notification/add/")
        request.user = self.user

        form = admin_instance.get_form(request)()
        widget = form.fields["send_at"].widget

        self.assertIsInstance(widget.widgets[0], BaseAdminDateWidget)
        self.assertEqual(widget.widgets[1].input_type, "time")
        self.assertEqual(widget.widgets[1].format, "%H:%M")
