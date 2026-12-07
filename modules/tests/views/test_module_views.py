from datetime import timedelta

from django.core.cache import cache
from django.urls import reverse
from django.utils import timezone
from freezegun import freeze_time
from model_bakery import baker

from core.tests.test_authentication import BasicAPITestCase, BasicInternalAPITestCase
from modules.icons import ModuleIconPath
from modules.models import AppRelease, Maintenance, Module, ReleaseModuleStatus


class TestReleaseDetailView(BasicAPITestCase):
    def setUp(self):
        super().setUp()
        cache.clear()

        self.module_1 = baker.make(Module, slug="module-1")
        self.module_2 = baker.make(Module, slug="module-2")

        self.module_1_version_1 = baker.make(
            "modules.ModuleVersion",
            module=self.module_1,
            version="1.0.0",
        )
        self.module_1_version_2 = baker.make(
            "modules.ModuleVersion",
            module=self.module_1,
            version="1.2.0",
        )
        self.module_2_version_1 = baker.make(
            "modules.ModuleVersion",
            module=self.module_2,
            version="1.0.0",
        )

        self.release_1 = baker.make(
            AppRelease,
            version="1.0.0",
        )
        self.release_2 = baker.make(
            AppRelease,
            version="2.0.0",
        )
        self.release_2_2 = baker.make(
            AppRelease,
            version="2.2.0",
        )
        self.release_2_10 = baker.make(
            AppRelease,
            version="2.10.0",
            modules=[self.module_1_version_2],
        )

    def test_version_latest(self):
        url = reverse("modules-release-detail", kwargs={"version": "latest"})
        baker.make(
            Maintenance,
            module=self.module_1,
            notification_center_at=timezone.now() - timedelta(minutes=1),
            notification_message="Maintenance announced",
            app_reason="Upcoming maintenance",
        )

        response = self.client.get(url, headers=self.api_headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["version"], "2.10.0")
        self.assertEqual(
            response.data["modules"][0]["moduleAppReason"], "Upcoming maintenance"
        )
        self.assertEqual(
            response.data["modules"][0]["iconPath"],
            ModuleIconPath[self.module_1_version_2.icon],
        )

    def test_version_specific(self):
        url = reverse("modules-release-detail", kwargs={"version": "2.0.0"})

        baker.make(
            ReleaseModuleStatus,
            app_release=self.release_2,
            module_version=self.module_1_version_1,
            sort_order=1,
        )
        baker.make(
            ReleaseModuleStatus,
            app_release=self.release_2,
            module_version=self.module_2_version_1,
            sort_order=2,
        )

        response = self.client.get(url, headers=self.api_headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["version"], "2.0.0")
        self.assertEqual(len(response.data["modules"]), 2)
        self.assertEqual(response.data["modules"][0]["moduleSlug"], "module-1")
        self.assertEqual(response.data["modules"][0]["status"], 1)
        self.assertEqual(response.data["modules"][1]["moduleSlug"], "module-2")
        self.assertEqual(response.data["modules"][1]["status"], 1)

    def test_inactive_module(self):
        url = reverse("modules-release-detail", kwargs={"version": "2.0.0"})

        self.module_2.status = Module.Status.INACTIVE
        self.module_2.save()
        baker.make(
            ReleaseModuleStatus,
            app_release=self.release_2,
            module_version=self.module_2_version_1,
            sort_order=1,
        )

        response = self.client.get(url, headers=self.api_headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["modules"][0]["status"], 0)

    def test_maintenance_preannouncement_overrides_only_populated_module_fields(self):
        release_module = baker.make(
            ReleaseModuleStatus,
            app_release=self.release_2,
            module_version=self.module_1_version_1,
            status=ReleaseModuleStatus.Status.ACTIVE,
            sort_order=1,
        )
        ReleaseModuleStatus.objects.filter(pk=release_module.pk).update(
            app_reason="Release-specific reason",
            fallback_url="https://amsterdam.nl/release",
            button_label="Release information",
        )
        maintenance = baker.make(
            Maintenance,
            module=self.module_1,
            notification_center_at=timezone.now() - timedelta(minutes=1),
            notification_message="Maintenance announced",
            module_notice_at=timezone.now() + timedelta(days=1),
            module_offline_at=timezone.now() + timedelta(days=2),
            app_reason="Planned maintenance",
            fallback_url="https://amsterdam.nl/maintenance",
            button_label="Maintenance details",
        )
        original_module_values = Module.objects.values().get(pk=self.module_1.pk)

        response = self.client.get(
            reverse("modules-release-detail", kwargs={"version": "2.0.0"}),
            headers=self.api_headers,
        )

        result = response.data["modules"][0]
        self.assertEqual(result["status"], 1)
        self.assertEqual(result["moduleStatus"], Module.Status.ACTIVE)
        self.assertEqual(result["moduleAppReason"], maintenance.app_reason)
        self.assertEqual(result["moduleFallbackUrl"], maintenance.fallback_url)
        self.assertEqual(result["moduleButtonLabel"], maintenance.button_label)
        self.assertEqual(result["releaseStatus"], release_module.status)
        self.assertEqual(result["releaseAppReason"], "Release-specific reason")
        self.assertEqual(result["releaseFallbackUrl"], "https://amsterdam.nl/release")
        self.assertEqual(result["releaseButtonLabel"], "Release information")
        self.assertEqual(
            Module.objects.values().get(pk=self.module_1.pk), original_module_values
        )

    def test_empty_maintenance_fields_keep_existing_response_values(self):
        Module.objects.filter(pk=self.module_1.pk).update(
            app_reason="Existing reason",
            fallback_url="https://amsterdam.nl/existing",
            button_label="Existing button",
        )
        baker.make(
            Maintenance,
            module=self.module_1,
            notification_center_at=timezone.now() - timedelta(minutes=1),
            notification_message="Maintenance announced",
            app_reason="",
            fallback_url=None,
            button_label="",
        )
        baker.make(
            ReleaseModuleStatus,
            app_release=self.release_2,
            module_version=self.module_1_version_1,
            sort_order=1,
        )

        response = self.client.get(
            reverse("modules-release-detail", kwargs={"version": "2.0.0"}),
            headers=self.api_headers,
        )

        result = response.data["modules"][0]
        self.assertEqual(result["moduleAppReason"], "Existing reason")
        self.assertEqual(result["moduleFallbackUrl"], "https://amsterdam.nl/existing")
        self.assertEqual(result["moduleButtonLabel"], "Existing button")

    def test_future_maintenance_stages_are_not_yet_applied(self):
        baker.make(
            Maintenance,
            module=self.module_1,
            notification_center_at=timezone.now() + timedelta(days=1),
            notification_message="Future announcement",
            module_offline_at=timezone.now() + timedelta(days=2),
            app_reason="Future maintenance",
        )
        baker.make(
            ReleaseModuleStatus,
            app_release=self.release_2,
            module_version=self.module_1_version_1,
            sort_order=1,
        )

        response = self.client.get(
            reverse("modules-release-detail", kwargs={"version": "2.0.0"}),
            headers=self.api_headers,
        )

        result = response.data["modules"][0]
        self.assertEqual(result["status"], 1)
        self.assertIsNone(result["moduleAppReason"])

    @freeze_time("2026-01-01 12:00:00+00:00")
    def test_maintenance_offline_overrides_status_but_deleted_does_not(self):
        release_module = baker.make(
            ReleaseModuleStatus,
            app_release=self.release_2,
            module_version=self.module_1_version_1,
            sort_order=1,
        )
        maintenance = baker.make(
            Maintenance,
            module=self.module_1,
            module_offline_at=timezone.now(),
            app_reason="Offline for maintenance",
        )
        url = reverse("modules-release-detail", kwargs={"version": "2.0.0"})

        response = self.client.get(url, headers=self.api_headers)
        self.assertEqual(response.data["modules"][0]["status"], 0)
        self.assertEqual(response.data["modules"][0]["moduleStatus"], 0)
        self.assertEqual(
            response.data["modules"][0]["moduleAppReason"], maintenance.app_reason
        )
        self.assertEqual(
            response.data["modules"][0]["releaseStatus"], release_module.status
        )

        maintenance.deleted = True
        maintenance.save()
        cache.clear()
        response = self.client.get(url, headers=self.api_headers)
        self.assertEqual(response.data["modules"][0]["status"], 1)
        self.assertEqual(response.data["modules"][0]["moduleStatus"], 1)
        self.assertEqual(
            response.data["modules"][0]["moduleAppReason"], self.module_1.app_reason
        )

    def test_maintenance_does_not_override_genuinely_inactive_module(self):
        self.module_1.status = Module.Status.INACTIVE
        self.module_1.app_reason = "Already inactive"
        self.module_1.save()
        baker.make(
            ReleaseModuleStatus,
            app_release=self.release_2,
            module_version=self.module_1_version_1,
            sort_order=1,
        )
        baker.make(
            Maintenance,
            module=self.module_1,
            notification_center_at=timezone.now() - timedelta(minutes=1),
            notification_message="Maintenance announced",
            module_offline_at=timezone.now() - timedelta(minutes=1),
            app_reason="Maintenance reason",
            fallback_url="https://amsterdam.nl/maintenance",
            button_label="Maintenance details",
        )

        response = self.client.get(
            reverse("modules-release-detail", kwargs={"version": "2.0.0"}),
            headers=self.api_headers,
        )

        result = response.data["modules"][0]
        self.assertEqual(result["status"], 0)
        self.assertEqual(result["moduleStatus"], Module.Status.INACTIVE)
        self.assertEqual(result["moduleAppReason"], "Already inactive")
        self.assertIsNone(result["moduleFallbackUrl"])
        self.assertEqual(result["moduleButtonLabel"], self.module_1.button_label)

    def test_maintenance_does_not_override_release_inactive_module(self):
        baker.make(
            ReleaseModuleStatus,
            app_release=self.release_2,
            module_version=self.module_1_version_1,
            status=ReleaseModuleStatus.Status.INACTIVE,
            app_reason="Release-specific reason",
            sort_order=1,
        )
        baker.make(
            Maintenance,
            module=self.module_1,
            notification_center_at=timezone.now() - timedelta(minutes=1),
            notification_message="Maintenance announced",
            app_reason="Maintenance reason",
        )

        response = self.client.get(
            reverse("modules-release-detail", kwargs={"version": "2.0.0"}),
            headers=self.api_headers,
        )

        result = response.data["modules"][0]
        self.assertEqual(result["status"], 0)
        self.assertEqual(result["moduleAppReason"], self.module_1.app_reason)
        self.assertEqual(result["releaseAppReason"], "Release-specific reason")

    def test_inactive_release_version(self):
        url = reverse("modules-release-detail", kwargs={"version": "2.0.0"})

        baker.make(
            ReleaseModuleStatus,
            app_release=self.release_2,
            module_version=self.module_2_version_1,
            status=0,
            app_reason="Inactive release version",
            sort_order=1,
        )

        response = self.client.get(url, headers=self.api_headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["modules"][0]["status"], 0)

    def test_get_release_without_auth_headers(self):
        url = reverse("modules-release-detail", kwargs={"version": "2.0.0"})

        response = self.client.get(url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["version"], "2.0.0")

    def test_cache(self):
        url = reverse("modules-release-detail", kwargs={"version": "latest"})

        # First call
        response = self.client.get(url, headers=self.api_headers)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            len(cache.keys("*")), 2
        )  # The request and the headers are cached both as separate keys

        # Second call
        response = self.client.get(url, headers=self.api_headers)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(cache.keys("*")), 2)


class TestReleaseUpdateView(BasicInternalAPITestCase):
    def setUp(self):
        super().setUp()
        self.release = baker.make(
            AppRelease,
            version="1.0.0",
            published=None,
            deprecated=None,
            unpublished=None,
            release_notes="Some notes",
        )

    def test_patch_release_dates(self):
        url = reverse(
            "modules-release-detail", kwargs={"version": self.release.version}
        )

        payload = {
            "published": "2025-01-01T00:00:00Z",
            "deprecated": "2025-02-01T00:00:00Z",
            "unpublished": "2025-03-01T00:00:00Z",
            "release_notes": "ignored",
        }

        response = self.client.patch(
            url, payload, format="json", headers=self.api_headers
        )

        self.assertEqual(response.status_code, 200)
        self.release.refresh_from_db()
        self.assertIsNotNone(self.release.published)
        self.assertIsNotNone(self.release.deprecated)
        self.assertIsNotNone(self.release.unpublished)
        self.assertEqual(self.release.release_notes, "Some notes")

    def test_patch_non_existing_release(self):
        url = reverse("modules-release-detail", kwargs={"version": "9.9.9"})
        response = self.client.patch(url, {}, format="json", headers=self.api_headers)
        self.assertEqual(response.status_code, 404)

    def test_patch_requires_internal_api_key(self):
        url = reverse(
            "modules-release-detail", kwargs={"version": self.release.version}
        )

        response = self.client.patch(
            url,
            {"published": "2025-01-01T00:00:00Z"},
            format="json",
        )

        self.assertEqual(response.status_code, 401)


class TestAppReleaseListView(BasicInternalAPITestCase):
    def setUp(self):
        super().setUp()

        self.release_1 = baker.make(
            AppRelease,
            version="1.0.0",
        )
        self.release_2 = baker.make(
            AppRelease,
            version="2.0.0",
        )

    def test_get_releases(self):
        url = reverse("modules-release-list")

        response = self.client.get(url, headers=self.api_headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 2)
        self.assertEqual(response.data[0]["version"], "2.0.0")
        self.assertEqual(response.data[1]["version"], "1.0.0")
