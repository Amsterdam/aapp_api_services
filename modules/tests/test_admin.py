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
from modules.services.notification import (
    MaintenanceNotificationService,
    NotificationService,
)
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
        self.client.force_login(self.user)
        self.future_date = timezone.localtime(
            timezone.now() + timedelta(days=2)
        ).replace(hour=12, minute=0, second=0, microsecond=0)
        self.admin = admin.site.get_model_admin(Maintenance)
        self.devices = baker.make(Device, _quantity=2)
        self.maintenance = baker.make(
            Maintenance,
            module=baker.make(Module, slug="city-pass"),
            notification_center_at=self.future_date,
            notification_body="Onderhoud",
        )
        self.admin.save_model(self.request, self.maintenance, None, change=True)

    def test_change_page_does_not_offer_delete(self):
        response = self.client.get(
            reverse("admin:modules_maintenance_change", args=[self.maintenance.pk])
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(
            self.admin.has_delete_permission(self.request, self.maintenance)
        )
        self.assertNotContains(
            response,
            reverse("admin:modules_maintenance_delete", args=[self.maintenance.pk]),
        )

    def post(self, view="change", expected_status=302, **changes):
        data = {
            "module": self.maintenance.module_id,
            "notification_center_at_0": self.future_date.strftime("%Y-%m-%d"),
            "notification_center_at_1": self.future_date.strftime("%H:%M"),
            "notification_title": self.maintenance.notification_title,
            "notification_body": self.maintenance.notification_body,
            "button_label": self.maintenance.button_label,
            **changes,
        }
        url = reverse(
            f"admin:modules_maintenance_{view}",
            args=[self.maintenance.pk] if view == "change" else [],
        )
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, expected_status)
        return response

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
        self.assertEqual(len(form.non_field_errors()), 2)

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
            data[f"{field}_1"] = "13:37"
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

    def test_schedule_lifecycle_preserves_unrelated_edits_and_recipients(self):
        scheduled = ScheduledNotification.objects.get()
        self.assertFalse(scheduled.make_push)
        self.assertEqual(scheduled.notification_type, "city-pass:maintenance")
        baker.make(Device)
        self.post(app_reason="Updated reason")
        self.assertCountEqual(scheduled.devices.all(), self.devices)
        self.post(notification_body="Changed", notification_center_at_1="14:37")
        scheduled.refresh_from_db()
        self.assertEqual(scheduled.body, "Changed")
        rescheduled_at = self.future_date.replace(hour=14, minute=37)
        self.assertEqual(scheduled.scheduled_for, rescheduled_at)
        for action in ("clear", "restore", "soft-delete"):
            changes = (
                {"notification_center_at_0": "", "notification_center_at_1": ""}
                if action == "clear"
                else {"is_deleted": action == "soft-delete"}
            )
            self.post(**changes)
            self.assertEqual(
                ScheduledNotification.objects.exists(), action == "restore"
            )

    def test_missing_schedule_is_repaired_only_before_lock_and_deletes_cancel(self):
        for seconds in (61, 30, -30):
            with (
                self.subTest(seconds=seconds),
                freeze_time(self.future_date - timedelta(seconds=seconds)),
            ):
                ScheduledNotification.objects.all().delete()
                self.post(app_reason="Updated reason")
                self.assertEqual(ScheduledNotification.objects.exists(), seconds > 60)
        MaintenanceNotificationService("city-pass").send(self.maintenance)
        self.admin.delete_model(self.request, self.maintenance)
        self.assertFalse(ScheduledNotification.objects.exists())
        for _ in range(2):
            self.maintenance.pk = None
            self.maintenance.save()
            MaintenanceNotificationService("city-pass").send(self.maintenance)
        self.admin.delete_queryset(self.request, Maintenance.objects.all())
        self.assertFalse(Maintenance.objects.exists())
        self.assertFalse(ScheduledNotification.objects.exists())

    def test_stale_forms_reject_locked_changes_but_allow_other_edits(self):
        with freeze_time(self.future_date - timedelta(seconds=30)):
            for changes in (
                {"module": baker.make(Module).pk},
                {"notification_title": "Changed"},
                {"notification_body": "Changed"},
                {"notification_center_at_1": "00:00"},
                {"notification_center_at_0": "", "notification_center_at_1": ""},
            ):
                with self.subTest(changes=changes):
                    changes["app_reason"] = "Rejected reason"
                    response = self.post(expected_status=200, **changes)
                    form = response.context["adminform"].form
                    self.assertTrue(form.non_field_errors())
                    self.maintenance.refresh_from_db()
                    self.assertNotEqual(self.maintenance.app_reason, "Rejected reason")
            self.post(app_reason="Allowed reason")
        self.maintenance.refresh_from_db()
        self.assertEqual(self.maintenance.app_reason, "Allowed reason")
        self.assertEqual(ScheduledNotification.objects.get().body, "Onderhoud")

    def test_cutoff_crossed_during_save_keeps_bound_form_and_saved_state(self):
        original_save_form = self.admin.save_form
        for hours, view in ((0, "change"), (1, "change"), (1, "add")):
            target = self.future_date - timedelta(hours=hours)
            with (
                self.subTest(hours=hours, view=view),
                freeze_time(target - timedelta(seconds=61)) as clock,
            ):

                def save_at_cutoff(*args, **kwargs):
                    clock.tick(timedelta(seconds=1))
                    return original_save_form(*args, **kwargs)

                with patch.object(self.admin, "save_form", side_effect=save_at_cutoff):
                    response = self.post(
                        view,
                        expected_status=200,
                        notification_body="Changed",
                        notification_center_at_1=target.strftime("%H:%M"),
                        app_reason="Unsaved",
                    )
                form = response.context["adminform"].form
                self.assertTrue(form.errors)
                self.assertEqual(form["app_reason"].value(), "Unsaved")
                if hours:
                    self.assertIn("notification_center_at", form.errors)
                    self.assertIn("notification_center_at", form.fields)
                self.maintenance.refresh_from_db()
                self.assertNotEqual(self.maintenance.app_reason, "Unsaved")
                self.assertEqual(Maintenance.objects.count(), 1)
                self.assertEqual(
                    ScheduledNotification.objects.get().scheduled_for, self.future_date
                )
                self.assertFalse(LogEntry.objects.exists())
        with (
            patch.object(
                MaintenanceNotificationService,
                "sync",
                side_effect=ValidationError("Failed sync"),
            ),
            self.assertRaisesMessage(ValidationError, "Failed sync"),
        ):
            self.post()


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
