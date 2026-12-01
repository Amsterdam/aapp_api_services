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

    def test_registered_with_editable_create_and_change_fields(self):
        self.assertTrue(admin.site.is_registered(Maintenance))
        admin_instance = admin.site.get_model_admin(Maintenance)
        expected_fields = {
            "module",
            "notification_center_at",
            "module_notice_at",
            "module_offline_at",
            "notification_message",
            "module_notice_text",
            "fallback_url",
            "app_reason",
            "button_label",
        }
        for instance in (None, baker.make(Maintenance)):
            with self.subTest(instance=instance):
                form = admin_instance.get_form(self.request, obj=instance)()
                self.assertEqual(set(form.fields), expected_fields)
                self.assertFalse(any(field.disabled for field in form.fields.values()))
                for field in (
                    "notification_center_at",
                    "module_notice_at",
                    "module_offline_at",
                    "module",
                    "notification_message",
                    "module_notice_text",
                ):
                    self.assertTrue(form.fields[field].required)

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
        now = timezone.localtime()
        for field in (
            "notification_center_at",
            "module_notice_at",
            "module_offline_at",
        ):
            data[f"{field}_0"] = now.strftime("%Y-%m-%d")
            data[f"{field}_1"] = now.strftime("%H:%M:%S")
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
