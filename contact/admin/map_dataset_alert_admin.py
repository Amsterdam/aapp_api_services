from django import forms
from django.contrib import admin

from contact.services.map_data_sync import DEFAULT_DATASETS


class MapDatasetAlertConfigAdmin(admin.ModelAdmin):
    list_display = ["dataset_label", "alerting_enabled", "alert_days"]
    list_editable = ["alerting_enabled", "alert_days"]
    search_fields = ["dataset_label"]

    def formfield_for_dbfield(self, db_field, request, **kwargs):
        if db_field.name == "dataset_label":
            return forms.ChoiceField(
                choices=[
                    (dataset.label, dataset.label) for dataset in DEFAULT_DATASETS
                ],
                label=db_field.verbose_name.capitalize(),
                required=not db_field.blank,
            )
        return super().formfield_for_dbfield(db_field, request, **kwargs)
