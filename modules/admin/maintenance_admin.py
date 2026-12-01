from django.contrib import admin


class MaintenanceAdmin(admin.ModelAdmin):
    list_display = [
        "module",
        "notification_center_at",
        "module_notice_at",
        "module_offline_at",
    ]
    fields = [
        "module",
        "notification_center_at",
        "module_notice_at",
        "module_offline_at",
        "notification_message",
        "module_notice_text",
        "fallback_url",
        "app_reason",
        "button_label",
    ]
