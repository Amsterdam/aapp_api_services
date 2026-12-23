from django.contrib import admin
from django.db import models

from modules.admin.widgets import MinuteDateTimeWidget


class AnnouncementAdmin(admin.ModelAdmin):
    formfield_overrides = {
        models.DateTimeField: {"widget": MinuteDateTimeWidget},
    }
    list_display = [
        "title",
        "release",
        "announcement_active_at",
        "announcement_deactive_at",
        "sort_order",
    ]
    fields = [
        "release",
        "title",
        "icon",
        "deeplink",
        "link_label",
        "html",
        "announcement_active_at",
        "announcement_deactive_at",
        "sort_order",
    ]

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "release":
            kwargs["empty_label"] = "Alle versies"
        return super().formfield_for_foreignkey(db_field, request, **kwargs)
