from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.db.models.deletion import ProtectedError
from django.test import TestCase
from django.utils import timezone
from freezegun import freeze_time
from model_bakery import baker

from modules.models import (
    AppRelease,
    Maintenance,
    Module,
    ModuleVersion,
    Notification,
    ReleaseModuleStatus,
)


class TestMaintenanceModel(TestCase):
    def setUp(self):
        self.module = baker.make(
            Module,
            status=Module.Status.INACTIVE,
            fallback_url="https://amsterdam.nl/original",
            app_reason="Original reason",
            button_label="Original label",
        )
        self.content = {
            "notification_body": "Maintenance announcement",
            "module_alert_body": "Temporarily unavailable",
            "module_alert_title": "Maintenance notice",
        }

    def prepare_maintenance(self, **values):
        return baker.prepare(
            Maintenance, module=self.module, **{**self.content, **values}
        )

    def assert_invalid_fields(self, maintenance, *fields):
        with self.assertRaises(ValidationError) as error:
            maintenance.full_clean()
        self.assertEqual(set(error.exception.message_dict), set(fields))

    def test_new_and_changed_notification_dates_cannot_be_in_the_past(self):
        maintenance = self.prepare_maintenance(
            notification_center_at=timezone.now() - timedelta(hours=1),
        )
        self.assert_invalid_fields(maintenance, "notification_center_at")

        maintenance.notification_center_at = timezone.now() + timedelta(days=1)
        maintenance.save()
        maintenance.notification_center_at = timezone.now() - timedelta(hours=1)
        self.assert_invalid_fields(maintenance, "notification_center_at")

    def test_new_and_changed_notification_dates_must_be_outside_lock_window(self):
        with freeze_time("2026-12-15 12:00:00"):
            for seconds in (0, 30, 60, 61):
                for existing in (False, True):
                    with self.subTest(seconds=seconds, existing=existing):
                        maintenance = self.prepare_maintenance(
                            notification_center_at=timezone.now() + timedelta(days=1)
                        )
                        if existing:
                            maintenance.save()
                        maintenance.notification_center_at = timezone.now() + timedelta(
                            seconds=seconds
                        )
                        if seconds <= 60:
                            self.assert_invalid_fields(
                                maintenance, "notification_center_at"
                            )
                        else:
                            maintenance.full_clean()

    def test_persists_all_fields_and_protects_linked_module(self):
        now = timezone.now()
        values = {
            **self.content,
            "notification_center_at": now,
            "module_alert_at": now + timedelta(hours=1),
            "module_offline_at": now + timedelta(hours=2),
            "fallback_url": "https://amsterdam.nl/maintenance",
            "app_reason": "Planned maintenance",
            "button_label": "More information",
        }
        maintenance = baker.make(Maintenance, module=self.module, **values)

        self.assertEqual(maintenance.module, self.module)
        for field, value in values.items():
            with self.subTest(field=field):
                self.assertEqual(getattr(maintenance, field), value)
        with self.assertRaises(ProtectedError):
            self.module.delete()

    def test_scheduled_messages_require_nonblank_text(self):
        future_date = timezone.now() + timedelta(days=1)
        for date_field, text_field in (
            ("notification_center_at", "notification_body"),
            ("notification_center_at", "notification_title"),
            ("module_alert_at", "module_alert_body"),
            ("module_alert_at", "module_alert_title"),
        ):
            for text in ("", "   "):
                with self.subTest(
                    date_field=date_field, text_field=text_field, text=text
                ):
                    maintenance = self.prepare_maintenance(
                        notification_center_at=future_date,
                        module_alert_at=future_date,
                        **{text_field: text},
                    )
                    self.assert_invalid_fields(maintenance, text_field)

    def test_module_can_have_multiple_records(self):
        records = baker.make(
            Maintenance, module=self.module, **self.content, _quantity=2
        )
        for maintenance in records:
            with self.subTest(maintenance=maintenance):
                maintenance.full_clean()
                maintenance.refresh_from_db()
                self.assertEqual(maintenance.button_label, "Bekijk op Amsterdam.nl")
                self.assertIsNone(maintenance.fallback_url)
                self.assertIsNone(maintenance.app_reason)

        self.assertEqual(Maintenance.objects.filter(module=self.module).count(), 2)


class TestModuleModel(TestCase):
    def test_slug_must_be_unqiue(self):
        Module.objects.create(slug="foobar")
        with self.assertRaises(IntegrityError):
            Module.objects.create(slug="foobar")

    def test_default_status_being_active(self):
        module = Module.objects.create(slug="foobar")
        self.assertEqual(module.status, Module.Status.ACTIVE)

    def test_clean_active(self):
        module = Module.objects.create(
            slug="foobar",
            status=Module.Status.ACTIVE,
            fallback_url="http://google.com/",
            app_reason="because",
            note="foobar",
        )
        module.clean()

        self.assertIsNone(module.fallback_url)
        self.assertIsNone(module.app_reason)
        self.assertIsNone(module.note)

    def test_clean_inactive_no_reason(self):
        module = Module.objects.create(
            slug="foobar",
            status=Module.Status.INACTIVE,
            app_reason=None,
        )
        with self.assertRaises(ValidationError):
            module.clean()


class TestModuleVersionModel(TestCase):
    def setUp(self):
        self.parent_module = Module.objects.create(slug="foobar")

    def make_version(self, **values):
        return ModuleVersion.objects.create(
            **{
                "module": self.parent_module,
                "version": "1",
                "title": "foobar_title",
                "icon": "foobar_icon",
                "description": "foobar_desc",
                **values,
            }
        )

    def test_cascade_on_module_delete(self):
        for version in ("1", "2"):
            self.make_version(version=version)

        self.assertEqual(ModuleVersion.objects.count(), 2)

        with self.assertRaises(ProtectedError):
            self.parent_module.delete()

    def test_created_date_set_on_create_and_not_updated(self):
        new_module_version = self.make_version()
        created_date_after_save = new_module_version.created
        self.assertIsNotNone(created_date_after_save)

        new_module_version.title = "updated_title"
        new_module_version.save()
        self.assertEqual(created_date_after_save, new_module_version.created)

    def test_modified_date_set_on_create_and_updated_on_save(self):
        new_module_version = self.make_version()
        modified_date_after_save = new_module_version.modified
        self.assertIsNotNone(modified_date_after_save)

        new_module_version.title = "updated_title"
        new_module_version.save()
        self.assertNotEqual(modified_date_after_save, new_module_version.modified)

    def test_unique_constraint_between_module_and_version(self):
        self.make_version()
        with self.assertRaises(IntegrityError):
            self.make_version()

    def test_on_delete_for_module_versions(self):
        module_version_1 = self.make_version()
        module_version_1.delete()

        self.assertTrue(Module.objects.filter(pk=self.parent_module.pk).exists())


class TestReleaseModuleStatusModel(TestCase):
    def setUp(self):
        self.module = baker.make(Module, slug="foo")

        self.module_version = baker.make(
            ModuleVersion,
            module=self.module,
            version="1",
            title="foobar_title",
        )

        self.app_release = baker.make(
            AppRelease,
            version="1.0",
            modules=[],
        )

    def make_status(self, **values):
        return ReleaseModuleStatus.objects.create(
            app_release=self.app_release,
            module_version=self.module_version,
            **{"sort_order": 1, **values},
        )

    def test_default_status_being_active(self):
        rms = self.make_status()
        self.assertEqual(rms.status, ReleaseModuleStatus.Status.ACTIVE)

    def test_unique_app_release_module_version_constraint(self):
        self.make_status()
        with self.assertRaises(ValidationError):
            self.make_status(sort_order=2)

    def test_on_delete_on_app_release(self):
        self.make_status()

        with self.assertRaises(ProtectedError):
            self.module_version.delete()

    def test_on_delete_on_module_version(self):
        self.make_status()

        with self.assertRaises(ProtectedError):
            self.module_version.delete()

    def test_sort_order_required(self):
        rms = ReleaseModuleStatus(
            app_release=self.app_release,
            module_version=self.module_version,
        )

        with self.assertRaises(ValidationError):
            rms.save()


class TestNotificationModel(TestCase):
    def setUp(self):
        self.notification = baker.make(
            Notification,
            title="Egg",
        )

    def test_print_value(self):
        self.assertEqual(str(self.notification), "Notificatie: Egg")
