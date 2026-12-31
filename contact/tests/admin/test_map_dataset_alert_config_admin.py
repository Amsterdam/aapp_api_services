from django.contrib import admin
from django.test import TestCase

from contact.models import MapDatasetAlertConfig


class MapDatasetAlertConfigAdminTest(TestCase):
    def test_alert_settings_are_registered_and_editable_in_admin(self):
        registered_admin = admin.site._registry[MapDatasetAlertConfig]

        self.assertCountEqual(
            registered_admin.list_display,
            ["dataset_label", "alerting_enabled", "alert_days"],
        )
        self.assertCountEqual(
            registered_admin.list_editable, ["alerting_enabled", "alert_days"]
        )
