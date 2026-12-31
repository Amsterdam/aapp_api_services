from django import forms
from django.contrib import admin
from django.test import RequestFactory, TestCase

from contact.models import MapDatasetAlertConfig
from contact.services.map_data_sync import DEFAULT_DATASETS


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

    def test_dataset_label_is_a_selection_of_supported_datasets(self):
        registered_admin = admin.site._registry[MapDatasetAlertConfig]
        form = registered_admin.get_form(RequestFactory().get("/"))()
        field = form.fields["dataset_label"]

        self.assertIsInstance(field, forms.ChoiceField)
        self.assertIsInstance(field.widget, forms.Select)
        self.assertCountEqual(
            [(value, label) for value, label in field.choices if value],
            [(dataset.label, dataset.label) for dataset in DEFAULT_DATASETS],
        )

    def test_admin_rejects_unsupported_dataset_labels(self):
        registered_admin = admin.site._registry[MapDatasetAlertConfig]
        form = registered_admin.get_form(RequestFactory().get("/"))(
            data={
                "dataset_label": "unsupported",
                "alerting_enabled": True,
                "alert_days": 14,
            }
        )

        self.assertFalse(form.is_valid())
        self.assertIn("dataset_label", form.errors)

    def test_admin_can_edit_supported_dataset_alert_settings(self):
        config = MapDatasetAlertConfig.objects.create(
            dataset_label=DEFAULT_DATASETS[0].label
        )
        registered_admin = admin.site._registry[MapDatasetAlertConfig]
        form = registered_admin.get_form(RequestFactory().get("/"), obj=config)(
            instance=config,
            data={"dataset_label": config.dataset_label, "alert_days": 14},
        )

        self.assertTrue(form.is_valid(), form.errors)
        form.save()
        config.refresh_from_db()
        self.assertFalse(config.alerting_enabled)
        self.assertEqual(config.alert_days, 14)
