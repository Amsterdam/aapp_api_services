from datetime import timedelta

from django.contrib import admin
from django.contrib.admin.widgets import BaseAdminDateWidget
from django.contrib.auth.models import User
from django.test import RequestFactory, TestCase
from django.utils import timezone
from model_bakery import baker

from modules.admin.notification_admin import NotificationAdmin
from modules.models import Maintenance, Module, Notification
from modules.services.notification import NotificationService
from notification.models.notification_models import ScheduledNotification


class TestMaintenanceAdmin(TestCase):
    def setUp(self):
        self.user = baker.make(User, is_staff=True, is_superuser=True)
        self.request = RequestFactory().get("/admin/modules/maintenance/add/")
        self.request.user = self.user

    def test_scheduled_messages_show_errors_on_missing_text_fields(self):
        module = baker.make(Module)
        admin_instance = admin.site.get_model_admin(Maintenance)
        form = admin_instance.get_form(self.request)(
            data={
                "module": module.pk,
                "button_label": "Bekijk op Amsterdam.nl",
                "notification_center_at_0": "2026-12-01",
                "notification_center_at_1": "13:37",
                "module_notice_at_0": "2026-12-01",
                "module_notice_at_1": "14:37",
            }
        )
        self.assertFalse(form.is_valid())
        self.assertEqual(
            set(form.errors), {"notification_message", "module_notice_text"}
        )

    def test_admin_form_creates_and_edits_without_module_side_effects(
        self,
    ):
        module = baker.make(Module)
        original = Module.objects.values().get(pk=module.pk)
        admin_instance = admin.site.get_model_admin(Maintenance)
        data = {
            "module": module.pk,
            "notification_message": "Planned maintenance",
            "module_notice_text": "Unavailable soon",
            "fallback_url": "https://amsterdam.nl/maintenance",
            "app_reason": "Maintenance",
            "button_label": "Read more",
        }
        for field in (
            "notification_center_at",
            "module_notice_at",
            "module_offline_at",
        ):
            data[f"{field}_0"] = "2026-12-01"
            data[f"{field}_1"] = "13:37"
        form = admin_instance.get_form(self.request)(data=data)
        self.assertTrue(form.is_valid(), form.errors)
        maintenance = form.save(commit=False)
        admin_instance.save_model(self.request, maintenance, form, change=False)
        self.assertIsNotNone(maintenance.pk)
        self.assertEqual(Module.objects.values().get(pk=module.pk), original)

        data["module_notice_text"] = "Updated notice"
        form = admin_instance.get_form(self.request, obj=maintenance)(
            data=data, instance=maintenance
        )
        self.assertTrue(form.is_valid(), form.errors)
        admin_instance.save_model(
            self.request, form.save(commit=False), form, change=True
        )
        maintenance.refresh_from_db()
        self.assertEqual(maintenance.module_notice_text, "Updated notice")
        self.assertEqual(Module.objects.values().get(pk=module.pk), original)

    def test_admin_form_rejects_overlapping_maintenance_for_module(self):
        module = baker.make(Module)
        baker.make(
            Maintenance,
            module=module,
            notification_center_at=timezone.now() + timedelta(days=1),
            notification_message="Existing announcement",
        )
        tomorrow = timezone.localtime() + timedelta(days=2)
        form = admin.site.get_model_admin(Maintenance).get_form(self.request)(
            data={
                "module": module.pk,
                "button_label": "Bekijk op Amsterdam.nl",
                "module_notice_text": "Another notice",
                "module_notice_at_0": tomorrow.strftime("%Y-%m-%d"),
                "module_notice_at_1": tomorrow.strftime("%H:%M"),
            }
        )

        self.assertFalse(form.is_valid())
        self.assertIn("module", form.errors)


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
