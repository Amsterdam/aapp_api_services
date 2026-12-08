from django.contrib import admin
from django.db import models

from modules.admin.widgets import MinuteDateTimeWidget


class MaintenanceAdmin(admin.ModelAdmin):
    formfield_overrides = {
        models.DateTimeField: {"widget": MinuteDateTimeWidget},
    }
    list_display = [
        "module",
        "notification_center_at",
        "module_notice_at",
        "module_offline_at",
    ]
    fields = [
        "module",
        "notification_center_at",
        "notification_title",
        "notification_message",
        "module_notice_at",
        "module_notice_text",
        "module_offline_at",
        "fallback_url",
        "app_reason",
        "button_label",
        "is_deleted",
    ]
