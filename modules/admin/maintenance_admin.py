from django.contrib import admin
from django.db import models
from django.utils import timezone

from modules.admin.widgets import MinuteDateTimeWidget
from modules.models import Maintenance
from modules.services.notification import MaintenanceNotificationService


class MaintenanceAdmin(admin.ModelAdmin):
    formfield_overrides = {
        models.DateTimeField: {"widget": MinuteDateTimeWidget},
    }
    list_display = [
        "module",
        "notification_center_at",
        "module_alert_at",
        "module_offline_at",
    ]
    fields = [
        "module",
        "notification_center_at",
        "notification_title",
        "notification_body",
        "module_alert_at",
        "module_alert_body",
        "module_alert_title",
        "module_alert_type",
        "module_alert_url",
        "module_alert_url_label",
        "module_offline_at",
        "fallback_url",
        "app_reason",
        "button_label",
        "is_deleted",
    ]

    def get_readonly_fields(self, request, obj=None):
        readonly_fields = list(super().get_readonly_fields(request, obj))
        if (
            obj
            and obj.notification_center_at
            and obj.notification_center_at <= timezone.now()
        ):
            readonly_fields.extend(
                (
                    "module",
                    "notification_center_at",
                    "notification_title",
                    "notification_body",
                )
            )
        return readonly_fields

    def save_model(self, request, obj, form, change):
        previous = None
        if change:
            previous = Maintenance.objects.select_related("module").get(pk=obj.pk)
            if (
                previous.notification_center_at
                and previous.notification_center_at <= timezone.now()
            ):
                obj.module = previous.module
                obj.notification_center_at = previous.notification_center_at
                obj.notification_title = previous.notification_title
                obj.notification_body = previous.notification_body
            if previous.module_id != obj.module_id:
                MaintenanceNotificationService(
                    previous.module.slug
                ).delete_maintenance_notification(previous)
        super().save_model(request, obj, form, change)
        service = MaintenanceNotificationService(obj.module.slug)
        if obj.is_deleted or obj.notification_center_at is None:
            service.delete_maintenance_notification(obj)
        elif obj.notification_center_at > timezone.now():
            notification_changed = (
                previous is None
                or previous.module_id != obj.module_id
                or previous.notification_center_at != obj.notification_center_at
                or previous.notification_body != obj.notification_body
                or previous.notification_title != obj.notification_title
            )
            not_scheduled = (
                service.get_scheduled_notification(service._create_identifier(obj.pk))
                is None
            )
            if notification_changed or not_scheduled:
                service.send(obj)

    def delete_model(self, request, obj):
        MaintenanceNotificationService(obj.module.slug).delete_maintenance_notification(
            obj
        )
        super().delete_model(request, obj)

    def delete_queryset(self, request, queryset):
        for obj in queryset.select_related("module"):
            MaintenanceNotificationService(
                obj.module.slug
            ).delete_maintenance_notification(obj)
        super().delete_queryset(request, queryset)
