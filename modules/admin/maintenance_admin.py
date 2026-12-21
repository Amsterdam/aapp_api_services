from django.contrib import admin
from django.db import models

from modules.admin.forms.maintenance_form import MaintenanceForm
from modules.admin.widgets import MinuteDateTimeWidget
from modules.models import MaintenanceUpdateError
from modules.services.notification import MaintenanceNotificationService


class MaintenanceAdmin(admin.ModelAdmin):
    form = MaintenanceForm
    formfield_overrides = {
        models.DateTimeField: {"widget": MinuteDateTimeWidget},
    }
    list_display = [
        "module",
        "notification_center_at",
        "module_alert_at",
        "module_offline_at",
        "is_deleted",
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

    def has_delete_permission(self, request, obj=None):
        return False

    def changeform_view(self, request, object_id=None, form_url="", extra_context=None):
        try:
            return super().changeform_view(request, object_id, form_url, extra_context)
        except MaintenanceUpdateError as error:
            # The failed save transaction has rolled back before rebinding the POST.
            request._maintenance_save_error = error
            try:
                return super().changeform_view(
                    request, object_id, form_url, extra_context
                )
            finally:
                del request._maintenance_save_error

    def get_form(self, request, obj=None, **kwargs):
        form_class = super().get_form(request, obj, **kwargs)
        error = getattr(request, "_maintenance_save_error", None)
        if error is None:
            return form_class

        class InvalidMaintenanceForm(form_class):
            def clean(self):
                raise error

        return InvalidMaintenanceForm

    def get_readonly_fields(self, request, obj=None):
        # ModelForm validation mutates obj even when the submitted values are invalid.
        if obj is None or obj._state.adding:
            return ()
        obj = self.model.objects.get(pk=obj.pk)
        if obj.is_deleted:
            return self.fields
        return (
            ("module", *obj.NOTIFICATION_FIELDS)
            if obj.notification_is_locked
            else ("module",)
        )

    def save_model(self, request, obj, form, change):
        previous = (
            self.model.objects.select_for_update().get(pk=obj.pk) if change else None
        )
        notification_locked = bool(previous and previous.notification_is_locked)
        obj.validate_update(previous)
        super().save_model(request, obj, form, change)
        MaintenanceNotificationService(obj.module.slug).sync(
            obj, previous, notification_locked
        )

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
