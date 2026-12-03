from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.db.models.deletion import ProtectedError
from django.test import TestCase
from django.utils import timezone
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
            "notification_message": "Maintenance announcement",
            "module_notice_text": "Temporarily unavailable",
        }

    def test_new_and_changed_notification_dates_cannot_be_in_the_past(self):
        maintenance = baker.prepare(
            Maintenance,
            module=self.module,
            **self.content,
            notification_center_at=timezone.now() - timedelta(hours=1),
        )
        with self.assertRaises(ValidationError) as error:
            maintenance.full_clean()
        self.assertEqual(set(error.exception.message_dict), {"notification_center_at"})

        maintenance.notification_center_at = timezone.now() + timedelta(days=1)
        maintenance.save()
        maintenance.notification_center_at = timezone.now() - timedelta(hours=1)
        with self.assertRaises(ValidationError) as error:
            maintenance.full_clean()
        self.assertEqual(set(error.exception.message_dict), {"notification_center_at"})

    def test_sent_notification_date_and_message_cannot_be_changed(self):
        past_date = timezone.now() - timedelta(days=1)
        maintenance = baker.make(
            Maintenance,
            module=self.module,
            **self.content,
            notification_center_at=past_date,
        )
        for field, value in (
            ("notification_center_at", timezone.now() + timedelta(days=1)),
            ("notification_center_at", past_date - timedelta(hours=1)),
            ("notification_center_at", None),
            ("notification_message", "Changed announcement"),
            ("notification_message", ""),
        ):
            with self.subTest(field=field, value=value):
                maintenance.refresh_from_db()
                setattr(maintenance, field, value)
                with self.assertRaises(ValidationError) as error:
                    maintenance.full_clean()
                self.assertEqual(set(error.exception.message_dict), {field})

    def test_persists_all_fields_and_protects_linked_module(self):
        now = timezone.now()
        values = {
            **self.content,
            "notification_center_at": now,
            "module_notice_at": now + timedelta(hours=1),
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

    def test_dates_are_independently_optional(self):
        date_fields = (
            "notification_center_at",
            "module_notice_at",
            "module_offline_at",
        )
        for populated_field in (None, *date_fields):
            with self.subTest(populated_field=populated_field):
                dates = {
                    field: timezone.now() if field == populated_field else None
                    for field in date_fields
                }
                maintenance = baker.make(
                    Maintenance, module=self.module, **self.content, **dates
                )
                maintenance.full_clean()
                maintenance.refresh_from_db()
                for field, value in dates.items():
                    self.assertEqual(getattr(maintenance, field), value)

    def test_scheduled_messages_require_nonblank_text(self):
        for date_field, text_field in (
            ("notification_center_at", "notification_message"),
            ("module_notice_at", "module_notice_text"),
        ):
            for text in ("", "   "):
                with self.subTest(date_field=date_field, text=text):
                    values = {
                        **self.content,
                        "notification_center_at": timezone.now() + timedelta(days=1),
                        "module_notice_at": timezone.now(),
                        text_field: text,
                    }
                    maintenance = baker.prepare(
                        Maintenance, module=self.module, **values
                    )
                    with self.assertRaises(ValidationError) as error:
                        maintenance.full_clean()
                    self.assertEqual(set(error.exception.message_dict), {text_field})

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

    def test_create_and_update_do_not_change_module(self):
        original = Module.objects.values().get(pk=self.module.pk)
        maintenance = baker.make(Maintenance, module=self.module, **self.content)
        self.assertEqual(Module.objects.values().get(pk=self.module.pk), original)

        maintenance.module_offline_at = timezone.now()
        maintenance.fallback_url = "https://amsterdam.nl/maintenance"
        maintenance.app_reason = "New reason"
        maintenance.button_label = "New label"
        maintenance.save()

        self.assertEqual(Module.objects.values().get(pk=self.module.pk), original)


class TestModuleModel(TestCase):
    def test_slug_must_be_unqiue(self):
        """Test if unique slug is being checked"""
        same_slug = "foobar"
        module_1 = Module(slug=same_slug)
        module_2 = Module(slug=same_slug)

        module_1.save()

        with self.assertRaises(IntegrityError):
            module_2.save()

    def test_default_status_being_active(self):
        """Check if default status of a Module is active"""
        module = Module(slug="foobar")
        module.save()
        self.assertEqual(module.status, Module.Status.ACTIVE)

    def test_clean_active(self):
        module = Module(
            slug="foobar",
            status=Module.Status.ACTIVE,
            fallback_url="http://google.com/",
            app_reason="because",
            note="foobar",
        )
        module.save()
        module.clean()

        self.assertIsNone(module.fallback_url)
        self.assertIsNone(module.app_reason)
        self.assertIsNone(module.note)

    def test_clean_inactive_no_reason(self):
        module = Module(
            slug="foobar",
            status=Module.Status.INACTIVE,
            app_reason=None,
        )
        module.save()
        with self.assertRaises(ValidationError):
            module.clean()


class TestModuleVersionModel(TestCase):
    def setUp(self):
        self.parent_module = Module(slug="foobar")
        self.parent_module.save()

    def test_cascade_on_module_delete(self):
        """Check if ModuleVersion is deleted, when a related Module is deleted"""
        for i in range(0, 2):
            new_module_version = ModuleVersion(
                module=self.parent_module,
                version=str(i + 1),
                title="foobar_title",
                icon="foobar_icon",
                description="foobar_desc",
            )
            new_module_version.save()

        all_module_versions = ModuleVersion.objects.all()
        self.assertEqual(len(all_module_versions), 2)

        # Deleting parent Module not allowed since it has ModuleVersions
        with self.assertRaises(ProtectedError):
            self.parent_module.delete()

    def test_created_date_set_on_create_and_not_updated(self):
        """Test if created date is set on save but never updated"""

        new_module_version = ModuleVersion(
            module=self.parent_module,
            version="1",
            title="foobar_title",
            icon="foobar_icon",
            description="foobar_desc",
        )
        new_module_version.save()

        created_date_after_save = new_module_version.created
        self.assertIsNotNone(created_date_after_save)

        new_module_version.title = "updated_title"
        new_module_version.save()
        created_date_after_update = new_module_version.created
        self.assertEqual(created_date_after_save, created_date_after_update)

    def test_modified_date_set_on_create_and_updated_on_save(self):
        """Test if created date is set on save but never updated"""

        new_module_version = ModuleVersion(
            module=self.parent_module,
            version="1",
            title="foobar_title",
            icon="foobar_icon",
            description="foobar_desc",
        )
        new_module_version.save()

        modified_date_after_save = new_module_version.modified
        self.assertIsNotNone(modified_date_after_save)

        new_module_version.title = "updated_title"
        new_module_version.save()
        modified_date_after_update = new_module_version.modified
        self.assertNotEqual(modified_date_after_save, modified_date_after_update)

    def test_unique_constraint_between_module_and_version(self):
        module_version_1 = ModuleVersion(
            module=self.parent_module,
            version="1",
            title="foobar_title",
            icon="foobar_icon",
            description="foobar_desc",
        )
        module_version_1.save()

        module_version_1_again = ModuleVersion(
            module=self.parent_module,
            version="1",
            title="foobar_title",
            icon="foobar_icon",
            description="foobar_desc",
        )

        with self.assertRaises(IntegrityError):
            module_version_1_again.save()

    def test_on_delete_for_module_versions(self):
        module_version_1 = ModuleVersion(
            module=self.parent_module,
            version="1",
            title="foobar_title",
            icon="foobar_icon",
            description="foobar_desc",
        )
        module_version_1.save()

        # REVIEW: idem andere reviews

        module_version_1.delete()

        # The module should still exist since it is protected. A module can only be deleted if all module_versions referring to it are deleted.
        parent_module_of_version = Module.objects.filter(
            pk=self.parent_module.pk
        ).first()
        self.assertIsNotNone(parent_module_of_version)


class TestReleaseModuleStatusModel(TestCase):
    def setUp(self):
        self.module = baker.make(Module, slug="foo")
        self.module.save()

        self.module_version = baker.make(
            ModuleVersion,
            module=self.module,
            version="1",
            title="foobar_title",
        )

        self.app_release = baker.make(
            AppRelease,
            version="1.0",
            modules=[],  # No modules initially
        )

    def test_default_status_being_active(self):
        """Check if default status of a ReleaseModuleStatus is active"""
        rms = ReleaseModuleStatus(
            app_release=self.app_release,
            module_version=self.module_version,
            sort_order=1,
        )
        rms.save()
        self.assertEqual(rms.status, ReleaseModuleStatus.Status.ACTIVE)

    def test_unique_app_release_module_version_constraint(self):
        rms_1 = ReleaseModuleStatus(
            app_release=self.app_release,
            module_version=self.module_version,
            sort_order=1,
        )
        rms_1.save()

        # Create a new RMS with the same app_release and module_version
        # Which is not allowed
        rms_2 = ReleaseModuleStatus(
            app_release=self.app_release,
            module_version=self.module_version,
            sort_order=2,
        )
        with self.assertRaises(ValidationError):
            rms_2.save()

    def test_on_delete_on_app_release(self):
        """
        Test the on_delete function in case the referred app_release is deleted.
        """
        rms = ReleaseModuleStatus(
            app_release=self.app_release,
            module_version=self.module_version,
            sort_order=1,
        )
        rms.save()

        with self.assertRaises(ProtectedError):
            # Deleting the module_version is not allowed since it has a ReleaseModuleStatus
            self.module_version.delete()

    def test_on_delete_on_module_version(self):
        """
        Test the on_delete function in case the referred module_version is deleted
        """
        rms = ReleaseModuleStatus(
            app_release=self.app_release,
            module_version=self.module_version,
            sort_order=1,
        )
        rms.save()

        with self.assertRaises(ProtectedError):
            # Deleting the module_version is not allowed since it has a ReleaseModuleStatus
            self.module_version.delete()

    def test_sort_order_required(self):
        """
        Test the on_delete function in case the referred module_version is deleted
        """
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
