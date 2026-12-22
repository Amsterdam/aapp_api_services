from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone
from model_bakery import baker

from modules.models import Announcement


class TestAnnouncementModel(TestCase):
    def make_announcement(self, **kwargs):
        now = timezone.now()
        values = {
            "title": "Announcement",
            "deeplink": "amsterdam://home",
            "link_label": "Open",
            "announcement_active_at": now,
            "announcement_deactive_at": now + timedelta(days=1),
            **kwargs,
        }
        return baker.prepare(Announcement, **values)

    def test_required_fields(self):
        announcement = baker.prepare(
            Announcement,
            title="",
            deeplink="",
            announcement_active_at=None,
            announcement_deactive_at=None,
        )

        with self.assertRaises(ValidationError) as error:
            announcement.full_clean()

        self.assertEqual(
            set(error.exception.message_dict),
            {"title", "deeplink", "announcement_active_at", "announcement_deactive_at"},
        )

    def test_end_date_cannot_be_before_start_date(self):
        now = timezone.now()
        announcement = self.make_announcement(
            announcement_active_at=now,
            announcement_deactive_at=now - timedelta(seconds=1),
        )

        with self.assertRaises(ValidationError) as error:
            announcement.full_clean()

        self.assertIn("announcement_deactive_at", error.exception.message_dict)

    def test_deeplink_requires_label_and_new_feature_requires_html(self):
        announcement = self.make_announcement(link_label=None)

        with self.assertRaises(ValidationError) as error:
            announcement.full_clean()

        self.assertIn("link_label", error.exception.message_dict)

        announcement.link_label = "Open"
        announcement.deeplink = "amsterdam://new-feature"
        with self.assertRaises(ValidationError) as error:
            announcement.full_clean()

        self.assertIn("html", error.exception.message_dict)

    def test_negative_sort_order_is_valid(self):
        announcement = self.make_announcement(sort_order=-2)

        announcement.full_clean()

        self.assertEqual(announcement.sort_order, -2)

    def test_missing_deeplink_is_rejected_by_validation(self):
        for deeplink in (None, ""):
            with self.subTest(deeplink=deeplink):
                announcement = self.make_announcement(deeplink=deeplink)

                with self.assertRaises(ValidationError) as error:
                    announcement.full_clean()
                self.assertIn("deeplink", error.exception.message_dict)

    def test_malformed_deeplink_is_rejected_by_validation(self):
        for deeplink in ("not-a-link", "https://amsterdam.nl", "amsterdam://"):
            with self.subTest(deeplink=deeplink):
                announcement = self.make_announcement(deeplink=deeplink)

                with self.assertRaises(ValidationError) as error:
                    announcement.full_clean()

                self.assertEqual(set(error.exception.message_dict), {"deeplink"})

    def test_valid_deeplinks_save_with_and_without_html(self):
        for deeplink, html in (
            ("amsterdam://home", None),
            ("amsterdam://new-feature", "<p>New feature</p>"),
        ):
            with self.subTest(deeplink=deeplink):
                announcement = self.make_announcement(deeplink=deeplink, html=html)

                announcement.full_clean()
                announcement.save()
                announcement.refresh_from_db()

                self.assertEqual(announcement.deeplink, deeplink)
                self.assertEqual(announcement.html, html)

    def test_direct_save_rejects_missing_link_label(self):
        for label in (None, ""):
            with self.subTest(link_label=label):
                announcement = self.make_announcement(
                    deeplink="amsterdam://home", link_label=label
                )

                with self.assertRaises(IntegrityError), transaction.atomic():
                    announcement.save()

    def test_direct_save_rejects_missing_new_feature_html(self):
        for html in (None, ""):
            with self.subTest(html=html):
                announcement = self.make_announcement(
                    deeplink="amsterdam://new-feature", link_label="Discover", html=html
                )

                with self.assertRaises(IntegrityError), transaction.atomic():
                    announcement.save()
