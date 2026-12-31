from django.contrib import admin


class MapDatasetAlertConfigAdmin(admin.ModelAdmin):
    list_display = ["dataset_label", "alerting_enabled", "alert_days"]
    list_editable = ["alerting_enabled", "alert_days"]
    search_fields = ["dataset_label"]
