from django.contrib import admin
from django.core.exceptions import ValidationError
from django.db import models

from modules.admin.forms.maintenance_form import MaintenanceForm
from modules.admin.widgets import MinuteDateTimeWidget
from modules.models import Maintenance
from modules.services.notification import MaintenanceNotificationService


class MaintenanceSaveValidationError(ValidationError):
    pass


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

    def changeform_view(self, request, object_id=None, form_url="", extra_context=None):
        try:
            return super().changeform_view(request, object_id, form_url, extra_context)
        except MaintenanceSaveValidationError as error:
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
                cleaned_data = super().clean()
                self.add_error(None, error)
                return cleaned_data

        return InvalidMaintenanceForm

    def get_readonly_fields(self, request, obj: Maintenance | None = None):
        """
        Return a list of readonly fields for the given object.
        If the object is deleted, all fields are readonly.
        If the object has a module assigned, the module field is readonly.
        If the notification is due within a minute or has passed, related fields are readonly.
        """
        # ModelForm validation mutates obj even when the submitted values are invalid.
        if obj is not None:
            obj = None if obj._state.adding else Maintenance.objects.get(pk=obj.pk)
        readonly_fields = list(super().get_readonly_fields(request, obj))
        if obj and obj.is_deleted:
            readonly_fields.extend(
                (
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
                )
            )
        if obj and obj.module_id:
            readonly_fields.append("module")
        if obj and obj.notification_is_locked:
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
        """Save the maintenance object and handle notification scheduling."""

        # load and validate the previous state of the maintenance object if it exists
        previous = None
        notification_locked = False
        if change:
            previous = (
                Maintenance.objects.select_for_update()
                .select_related("module")
                .get(pk=obj.pk)
            )
            notification_locked = previous.notification_is_locked
        try:
            if previous is None:
                obj.validate_notification_time()
            else:
                obj.validate_update(previous)
        except ValidationError as error:
            raise MaintenanceSaveValidationError(error) from error

        # save the maintenance object first to ensure it has a primary key and is in a consistent state
        super().save_model(request, obj, form, change)

        # synchronize the notification
        self._sync_notification(obj, previous, notification_locked)

    def _sync_notification(self, obj, previous, notification_locked):
        """
        Synchronize the maintenance notification based on the current and previous state.
        If the maintenance is deleted or the notification center date is None, the notification is deleted.
        If the notification is not locked, it is created or updated as needed.
        """
        service = MaintenanceNotificationService(obj.module.slug)
        if obj.is_deleted or obj.notification_center_at is None:
            service.delete_maintenance_notification(obj)
        elif not notification_locked:
            maintenance_created = previous is None
            notification_changed = previous is not None and (
                previous.notification_center_at != obj.notification_center_at
                or previous.notification_body != obj.notification_body
                or previous.notification_title != obj.notification_title
            )
            not_scheduled = (
                service.get_scheduled_notification(service._create_identifier(obj.pk))
                is None
            )
            if maintenance_created or notification_changed or not_scheduled:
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
