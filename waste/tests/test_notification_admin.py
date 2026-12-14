from datetime import timedelta
from unittest.mock import Mock, patch

from django.conf import settings
from django.contrib import admin
from django.contrib.admin.widgets import BaseAdminDateWidget
from django.contrib.auth.models import Group, User
from django.test import RequestFactory, SimpleTestCase, TestCase
from django.utils import timezone
from model_bakery import baker

from waste.admin.notification_admin import NotificationAdmin, NotificationAdminForm
from waste.models import ManualNotification
from waste.services.notification import ManualNotificationService


class TestNotificationAdmin(TestCase):
    databases = {"default", "notification"}

    def setUp(self):
        self.user = baker.make(User, username="mockuser")
        group = Group.objects.create(
            name=f"{settings.ENVIRONMENT_SLUG}-waste-notification-publisher"
        )
        self.user.groups.add(group)
        self.factory = RequestFactory()
        self.admin_instance = NotificationAdmin(ManualNotification, admin.site)
        self.notification_service = ManualNotificationService()

    def test_get_exclude_keeps_send_at_available_on_add(self):
        exclude = self.admin_instance.get_exclude(request=None)

        self.assertNotIn("send_at", exclude)
        self.assertIn("created_by", exclude)

    def test_send_at_uses_time_picker_on_time_subwidget(self):
        request = self.factory.get("/admin/waste/manualnotification/add/")
        request.user = self.user

        form_class = self.admin_instance.get_form(request)
        form = form_class()
        widget = form.fields["send_at"].widget

        self.assertIsInstance(widget.widgets[0], BaseAdminDateWidget)
        self.assertEqual(widget.widgets[1].input_type, "time")
        self.assertEqual(widget.widgets[1].format, "%H:%M")

    def test_destination_form_allows_no_destination_but_rejects_both(self):
        base_data = {
            "title": "Test",
            "message": "Keep this message",
            "created_by": self.user.pk,
        }
        deeplink = "amsterdam://afvalwijzer/GA"
        destination_error = "Vul óf een externe URL óf een deeplink in, niet beide."

        form = NotificationAdminForm(data={**base_data, "url": "", "deeplink": ""})
        self.assertTrue(form.is_valid(), form.errors)

        form = NotificationAdminForm(
            data={
                **base_data,
                "url": "https://example.com/path",
                "deeplink": deeplink,
            }
        )
        self.assertFalse(form.is_valid())
        self.assertEqual(list(form.non_field_errors()), [destination_error])

    def test_destination_form_accepts_fixed_fraction_deeplink(self):
        form = NotificationAdminForm(
            data={
                "title": "Test",
                "message": "Keep this message",
                "created_by": self.user.pk,
                "url": "",
                "deeplink": "amsterdam://afvalwijzer/GA",
            }
        )

        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["message"], "Keep this message")
        self.assertEqual(form.cleaned_data["deeplink"], "amsterdam://afvalwijzer/GA")
        choices = list(form.fields["deeplink"].choices)
        self.assertEqual(choices[0][0], "")
        self.assertEqual(
            choices[1:],
            [
                (f"amsterdam://afvalwijzer/{code}", code)
                for code in (
                    "GA",
                    "GFT",
                    "Glas",
                    "Kerstbomen",
                    "Papier",
                    "Plastic",
                    "Rest",
                    "Textiel",
                )
            ],
        )

    def test_destination_form_accepts_external_url(self):
        form = NotificationAdminForm(
            data={
                "title": "Test",
                "message": "Keep this message",
                "created_by": self.user.pk,
                "url": "https://example.com/path",
                "deeplink": "",
            }
        )

        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["url"], "https://example.com/path")

    def test_destination_form_rejects_malformed_url(self):
        form = NotificationAdminForm(
            data={
                "title": "Test",
                "message": "Keep this message",
                "created_by": self.user.pk,
                "url": "not a URL",
                "deeplink": "",
            }
        )

        self.assertFalse(form.is_valid())
        self.assertIn("url", form.errors)

    def test_delete_removes_scheduled_notification(self):
        notification = baker.make(
            ManualNotification,
            created_by=self.user,
            send_at=timezone.now() + timedelta(hours=2),
        )
        self.notification_service.send(notification)
        identifier = self.notification_service._create_identifier(notification.id)

        request = self.factory.post(
            f"/admin/waste/manualnotification/{notification.pk}/delete/"
        )
        request.user = self.user

        self.admin_instance.delete_model(request, notification)

        self.assertFalse(
            self.notification_service.get_scheduled_notification(identifier)
        )
        self.assertFalse(ManualNotification.objects.filter(pk=notification.pk).exists())


class TestNotificationPreparationContinuation(SimpleTestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.admin_instance = NotificationAdmin(ManualNotification, admin.site)
        self.request = self.factory.get(
            "/admin/waste/manualnotification/update-routename-data/"
        )
        self.request.user = User(is_staff=True, is_superuser=True)
        self.request.session = {
            NotificationAdmin.ROUTE_UPDATE_SESSION_KEY: {
                "version": 2,
                "total_addresses": 2,
                "attempted_addresses": 1,
                "total_devices": 5,
                "updated": 2,
                "skipped": 0,
                "failed": 0,
                "last_bag_id": "bag-1",
                "completed": False,
            }
        }

    def test_continuation_advances_address_cursor_without_sending(self):
        service = Mock()
        service.process_batch.return_value = {
            "attempted_addresses": 1,
            "updated": 3,
            "skipped": 0,
            "failed": 1,
            "last_bag_id": "bag-2",
            "has_more": False,
        }
        self.admin_instance.notification_service = service

        with (
            patch.object(
                self.admin_instance.admin_site, "each_context", return_value={}
            ),
            patch.object(self.admin_instance, "message_user") as message_user,
        ):
            response = self.admin_instance.update_routename_data(self.request)

        service.process_batch.assert_called_once()
        service.send.assert_not_called()
        service.upsert.assert_not_called()
        state = self.request.session[NotificationAdmin.ROUTE_UPDATE_SESSION_KEY]
        self.assertEqual(state["attempted_addresses"], 2)
        self.assertEqual(state["updated"], 5)
        self.assertEqual(state["failed"], 1)
        self.assertEqual(state["last_bag_id"], "bag-2")
        self.assertTrue(state["completed"])
        self.assertTrue(response.context_data["completed"])
        self.assertIn("voltooid met fouten", message_user.call_args.args[1])

    def test_completed_continuation_does_not_repeat_address_lookups(self):
        self.request.session[NotificationAdmin.ROUTE_UPDATE_SESSION_KEY][
            "completed"
        ] = True
        service = Mock()
        self.admin_instance.notification_service = service

        with patch.object(
            self.admin_instance.admin_site, "each_context", return_value={}
        ):
            self.admin_instance.update_routename_data(self.request)

        service.process_batch.assert_not_called()
