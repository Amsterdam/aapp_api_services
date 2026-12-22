from datetime import timedelta

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone
from model_bakery import baker

from modules.models import Announcement


class TestAnnouncementModel(TestCase):
    def make_announcement(self, **kwargs):
        now = timezone.now()
        values = {
            "title": "Announcement",
            "announcement_active_at": now,
            "announcement_deactive_at": now + timedelta(days=1),
            **kwargs,
        }
        return baker.prepare(Announcement, **values)

    def test_required_fields(self):
        announcement = baker.prepare(
            Announcement,
            title="",
            announcement_active_at=None,
            announcement_deactive_at=None,
        )

        with self.assertRaises(ValidationError) as error:
            announcement.full_clean()

        self.assertEqual(
            set(error.exception.message_dict),
            {"title", "announcement_active_at", "announcement_deactive_at"},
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
        announcement = self.make_announcement(deeplink="amsterdam://home")

        with self.assertRaises(ValidationError) as error:
            announcement.full_clean()

        self.assertIn("link_label", error.exception.message_dict)

        announcement.link_label = "Open"
        announcement.deeplink = "amsterdam://new-feature"
        with self.assertRaises(ValidationError) as error:
            announcement.full_clean()

        self.assertIn("html", error.exception.message_dict)

    def test_negative_order_is_valid(self):
        announcement = self.make_announcement(order=-2)

        announcement.full_clean()

        self.assertEqual(announcement.order, -2)
