from datetime import timedelta

from django.core.cache import cache
from django.urls import reverse
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from freezegun import freeze_time
from model_bakery import baker

from core.tests.test_authentication import BasicAPITestCase, BasicInternalAPITestCase
from modules.icons import ModuleIconPath
from modules.models import (
    Announcement,
    AppRelease,
    Maintenance,
    Module,
    ReleaseModuleStatus,
)


class TestReleaseDetailView(BasicAPITestCase):
    def setUp(self):
        super().setUp()
        cache.clear()

        self.module_1 = baker.make(Module, slug="module-1", is_new=True)
        self.module_2 = baker.make(Module, slug="module-2", is_new=False)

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

        response = self.client.get(url, headers=self.api_headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["version"], "2.10.0")
        self.assertIs(response.data["modules"][0]["isNew"], True)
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
        self.assertIs(response.data["modules"][0]["isNew"], True)
        self.assertEqual(response.data["modules"][1]["moduleSlug"], "module-2")
        self.assertEqual(response.data["modules"][1]["status"], 1)
        self.assertIs(response.data["modules"][1]["isNew"], False)

    def test_release_includes_active_announcements_for_release_and_all_versions(self):
        now = timezone.now()
        all_versions = baker.make(
            Announcement,
            title="All versions",
            icon=None,
            deeplink="amsterdam://home",
            link_label="Open",
            announcement_active_at=now - timedelta(days=1),
            announcement_deactive_at=now + timedelta(days=1),
            sort_order=5,
        )
        release_specific = baker.make(
            Announcement,
            title="Release specific",
            release=self.release_2,
            deeplink="amsterdam://new-feature",
            link_label="Discover",
            html="<p>New feature</p>",
            announcement_active_at=now - timedelta(days=1),
            announcement_deactive_at=now + timedelta(days=1),
            sort_order=-1,
        )
        baker.make(
            Announcement,
            title="Other release",
            release=self.release_1,
            deeplink="amsterdam://home",
            link_label="Open",
            announcement_active_at=now - timedelta(days=1),
            announcement_deactive_at=now + timedelta(days=1),
        )
        baker.make(
            Announcement,
            title="Not active yet",
            deeplink="amsterdam://home",
            link_label="Open",
            announcement_active_at=now + timedelta(days=1),
            announcement_deactive_at=now + timedelta(days=2),
        )
        baker.make(
            Announcement,
            title="No longer active",
            deeplink="amsterdam://home",
            link_label="Open",
            announcement_active_at=now - timedelta(days=2),
            announcement_deactive_at=now - timedelta(days=1),
        )

        response = self.client.get(
            reverse("modules-release-detail", kwargs={"version": "2.0.0"})
        )

        self.assertEqual(response.status_code, 200)
        announcements = response.data["announcements"]
        self.assertEqual(
            [announcement["id"] for announcement in announcements],
            [release_specific.pk, all_versions.pk],
        )
        self.assertEqual(announcements[0]["title"], "Release specific")
        self.assertEqual(announcements[0]["deeplink"], "amsterdam://new-feature")
        self.assertEqual(announcements[0]["linkLabel"], "Discover")
        self.assertEqual(announcements[0]["html"], "<p>New feature</p>")
        self.assertEqual(
            parse_datetime(announcements[0]["announcementActiveAt"]),
            release_specific.announcement_active_at,
        )
        self.assertEqual(
            parse_datetime(announcements[0]["announcementDeactiveAt"]),
            release_specific.announcement_deactive_at,
        )
        self.assertEqual(announcements[0]["sortOrder"], -1)
        self.assertNotIn("order", announcements[0])
        self.assertIsNone(announcements[1]["icon"])
        self.assertEqual(announcements[1]["sortOrder"], 5)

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

    def test_maintenance_stages_override_only_response_fields(self):
        now = timezone.now()
        original_module = Module.objects.values().get(pk=self.module_1.pk)
        maintenance = baker.make(
            Maintenance,
            module=self.module_1,
            module_alert_at=now + timedelta(days=1),
            module_alert_type="warning",
            module_alert_title="Planned maintenance",
            module_alert_body="Maintenance announced",
            module_offline_at=now + timedelta(days=2),
            app_reason="Planned maintenance",
            fallback_url="https://amsterdam.nl/maintenance",
            button_label="Maintenance details",
        )
        for version in ("2.10.0", "latest"):
            url = reverse("modules-release-detail", kwargs={"version": version})
            maintenance.is_deleted = False
            maintenance.save()
            cache.clear()
            baseline = self.client.get(url).data["modules"][0]
            self.assertEqual(baseline["status"], original_module["status"])
            self.assertEqual(baseline["moduleAppReason"], original_module["app_reason"])
            self.assertEqual(baseline["alerts"], [])
            for days, deleted in ((1, False), (2, False), (2, True)):
                with self.subTest(version=version, days=days, deleted=deleted):
                    maintenance.is_deleted = deleted
                    maintenance.save()
                    cache.clear()
                    with freeze_time(now + timedelta(days=days)):
                        result = self.client.get(url).data["modules"][0]
                    expected = dict(baseline)
                    if not deleted:
                        expected.update(
                            alerts=[
                                {
                                    "type": "warning",
                                    "title": "Planned maintenance",
                                    "body": "Maintenance announced",
                                    "url": "",
                                    "urlLabel": "",
                                }
                            ],
                        )
                        if days == 2:
                            expected.update(
                                status=0,
                                moduleStatus=0,
                                moduleAppReason=maintenance.app_reason,
                                moduleFallbackUrl=maintenance.fallback_url,
                                moduleButtonLabel=maintenance.button_label,
                            )
                    self.assertEqual(result, expected)
                    self.assertEqual(
                        Module.objects.values().get(pk=self.module_1.pk),
                        original_module,
                    )

    def test_multiple_maintenance_records_show_all_due_alerts(self):
        now = timezone.now()
        for title in ("First maintenance", "Second maintenance"):
            baker.make(
                Maintenance,
                module=self.module_1,
                module_alert_at=now - timedelta(minutes=1),
                module_alert_type="warning",
                module_alert_title=title,
                module_alert_body="Maintenance announced",
                module_offline_at=now + timedelta(days=1),
            )
        baker.make(
            Maintenance,
            module=self.module_1,
            module_alert_at=now - timedelta(minutes=1),
            module_alert_title="Cancelled maintenance",
            module_alert_body="Cancelled announcement",
            module_offline_at=now - timedelta(minutes=1),
            is_deleted=True,
        )
        baker.make(
            Maintenance,
            module=self.module_1,
            module_alert_at=now + timedelta(days=1),
            module_alert_title="Future maintenance",
            module_alert_body="Future announcement",
        )

        response = self.client.get(
            reverse("modules-release-detail", kwargs={"version": "latest"})
        )

        self.assertEqual(response.status_code, 200)
        result = response.data["modules"][0]
        self.assertEqual(result["status"], Module.Status.ACTIVE)
        self.assertEqual(result["moduleStatus"], Module.Status.ACTIVE)
        self.assertEqual(
            result["alerts"],
            [
                {
                    "type": "warning",
                    "title": title,
                    "body": "Maintenance announced",
                    "url": "",
                    "urlLabel": "",
                }
                for title in ("First maintenance", "Second maintenance")
            ],
        )

    def test_offline_maintenance_takes_priority_over_newer_alert(self):
        now = timezone.now()
        baker.make(
            Maintenance,
            module=self.module_1,
            module_offline_at=now - timedelta(minutes=1),
            app_reason="Ongoing outage",
            fallback_url="https://amsterdam.nl/outage",
            button_label="Outage details",
        )
        baker.make(
            Maintenance,
            module=self.module_1,
            module_alert_at=now - timedelta(minutes=1),
            module_alert_title="Upcoming maintenance",
            module_alert_body="Maintenance announced",
            module_offline_at=now + timedelta(days=1),
            app_reason="Upcoming outage",
            fallback_url="https://amsterdam.nl/upcoming",
            button_label="Upcoming details",
        )

        response = self.client.get(
            reverse("modules-release-detail", kwargs={"version": "latest"})
        )

        self.assertEqual(response.status_code, 200)
        result = response.data["modules"][0]
        self.assertEqual(result["status"], Module.Status.INACTIVE)
        self.assertEqual(result["moduleStatus"], Module.Status.INACTIVE)
        self.assertEqual(result["moduleAppReason"], "Ongoing outage")
        self.assertEqual(result["moduleFallbackUrl"], "https://amsterdam.nl/outage")
        self.assertEqual(result["moduleButtonLabel"], "Outage details")

    def test_multiple_offline_maintenance_records_use_one_records_details(self):
        now = timezone.now()
        for reason, url in (
            ("First outage", "https://amsterdam.nl/first"),
            ("Second outage", "https://amsterdam.nl/second"),
        ):
            baker.make(
                Maintenance,
                module=self.module_1,
                module_offline_at=now - timedelta(minutes=1),
                app_reason=reason,
                fallback_url=url,
                button_label=reason,
            )

        response = self.client.get(
            reverse("modules-release-detail", kwargs={"version": "latest"})
        )

        self.assertEqual(response.status_code, 200)
        result = response.data["modules"][0]
        self.assertEqual(result["status"], Module.Status.INACTIVE)
        self.assertEqual(result["moduleStatus"], Module.Status.INACTIVE)
        self.assertIn(
            (
                result["moduleAppReason"],
                result["moduleFallbackUrl"],
                result["moduleButtonLabel"],
            ),
            [
                ("First outage", "https://amsterdam.nl/first", "First outage"),
                ("Second outage", "https://amsterdam.nl/second", "Second outage"),
            ],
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
            module_offline_at=timezone.now() - timedelta(minutes=1),
            app_reason="",
            fallback_url=None,
            button_label="",
        )
        response = self.client.get(
            reverse("modules-release-detail", kwargs={"version": "latest"}),
            headers=self.api_headers,
        )

        result = response.data["modules"][0]
        self.assertEqual(result["moduleAppReason"], "Existing reason")
        self.assertEqual(result["moduleFallbackUrl"], "https://amsterdam.nl/existing")
        self.assertEqual(result["moduleButtonLabel"], "Existing button")

    def test_maintenance_does_not_override_inactive_module(self):
        self.module_1.status = Module.Status.INACTIVE
        self.module_1.app_reason = "Already inactive"
        self.module_1.save()
        url = reverse("modules-release-detail", kwargs={"version": "latest"})
        response_without_maintenance = self.client.get(url)
        self.assertEqual(response_without_maintenance.status_code, 200)

        baker.make(
            Maintenance,
            module=self.module_1,
            module_offline_at=timezone.now(),
            app_reason="Maintenance reason",
        )
        cache.clear()

        response_with_maintenance = self.client.get(url)

        self.assertEqual(
            response_with_maintenance.data, response_without_maintenance.data
        )

    def test_maintenance_does_not_override_inactive_release_entry(self):
        release_entry = self.release_2_10.releasemodulestatus_set.get()
        release_entry.status = ReleaseModuleStatus.Status.INACTIVE
        release_entry.app_reason = "Already inactive"
        release_entry.save()
        url = reverse("modules-release-detail", kwargs={"version": "latest"})
        response_without_maintenance = self.client.get(url)
        self.assertEqual(response_without_maintenance.status_code, 200)

        baker.make(
            Maintenance,
            module=self.module_1,
            module_offline_at=timezone.now(),
            app_reason="Maintenance reason",
        )
        cache.clear()

        response_with_maintenance = self.client.get(url)

        self.assertEqual(
            response_with_maintenance.data, response_without_maintenance.data
        )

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
