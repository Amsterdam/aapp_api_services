from urllib.parse import urlencode

from django import forms
from django.conf import settings
from django.contrib import admin, messages
from django.db.models import Q
from django.forms.widgets import SplitDateTimeWidget
from django.http import HttpResponseRedirect
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils import timezone
from django.utils.html import format_html, format_html_join
from django.utils.safestring import mark_safe

from core.authentication import AuthenticationGroupModelAdmin
from core.services.waste_device import WasteDeviceService
from waste.models import ManualNotification
from waste.services.notification import ManualNotificationService


class NotificationAdminForm(forms.ModelForm):
    class Meta:
        model = ManualNotification
        fields = "__all__"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        send_at_field = self.fields.get("send_at")
        if send_at_field and isinstance(send_at_field.widget, SplitDateTimeWidget):
            time_widget = forms.TimeInput(
                format="%H:%M",
                attrs={"type": "time"},
            )
            time_widget.input_type = "time"
            send_at_field.widget.widgets[1] = time_widget


class NotificationAdmin(AuthenticationGroupModelAdmin):
    ROUTE_UPDATE_SESSION_KEY = "waste_manual_notification_route_update_state"

    authentication_groups = (
        "waste-publisher",
        "waste-delegated",
        "waste-notification-publisher",
        "waste-notification-delegated",
    )
    list_display = [
        "title",
        "message",
        "has_url",
        "has_deeplink",
        "send",
        "nr_sessions",
        "created_by",
        "send_at",
        "can_change_notification",
    ]
    list_select_related = ("created_by",)
    ordering = ["-send_at"]
    actions = None
    filter_horizontal = ["affected_routes"]
    change_form_template = "admin/waste/manualnotification/change_form.html"
    notification_service = ManualNotificationService()
    form = NotificationAdminForm

    def save_model(self, request, obj, form, change):
        obj.created_by = request.user
        super().save_model(request, obj, form, change)

    def delete_model(self, request, obj):
        if obj and not self._notification_is_locked(obj):
            self.notification_service.delete_notification(obj)
            super().delete_model(request, obj)
        else:
            self.message_user(
                request,
                "Bericht kan niet verwijderd worden, omdat deze al verstuurd is.",
                level=messages.INFO,
            )

    def has_change_permission(self, request, obj=None):
        if obj and self._notification_is_locked(obj):
            return False
        return super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        if obj and self._notification_is_locked(obj):
            return False
        return super().has_delete_permission(request, obj)

    def get_urls(self):
        urls = super().get_urls()
        custom = [
            path(
                "update-routename-data/",
                self.admin_site.admin_view(self.update_routename_data),
                name="notification_update_routename_data",
            ),
            path(
                "<path:object_id>/confirm-send/",
                self.admin_site.admin_view(self.confirm_send),
                name="notification_confirm_send",
            ),
        ]
        return custom + urls

    def update_routename_data(self, request):
        force_restart = request.GET.get("restart") == "1"
        return_url = request.GET.get("next") or reverse(
            "admin:waste_manualnotification_changelist"
        )
        refresh_url = (
            reverse("admin:notification_update_routename_data")
            + "?"
            + urlencode({"next": return_url})
        )
        state = request.session.get(self.ROUTE_UPDATE_SESSION_KEY)

        if force_restart or not state or state.get("version") != 2:
            waste_device_service = WasteDeviceService()
            rows = waste_device_service.get_rows_queryset()
            total_devices = rows.count()
            total_addresses = (
                rows.exclude(bag_nummeraanduiding_id__isnull=True)
                .exclude(bag_nummeraanduiding_id="")
                .order_by()
                .values("bag_nummeraanduiding_id")
                .distinct()
                .count()
            )
            missing_addresses = rows.filter(
                Q(bag_nummeraanduiding_id__isnull=True) | Q(bag_nummeraanduiding_id="")
            ).count()
            state = {
                "version": 2,
                "total_addresses": total_addresses,
                "attempted_addresses": 0,
                "total_devices": total_devices,
                "updated": 0,
                "skipped": missing_addresses,
                "failed": 0,
                "last_bag_id": "",
                "completed": total_addresses == 0,
            }

            if total_addresses == 0:
                self.message_user(
                    request,
                    "Geen waste-adressen gevonden om te verwerken.",
                    level=messages.INFO,
                )

        if not state["completed"]:
            batch_result = self.notification_service.process_batch(
                batch_size=settings.WASTE_GUIDE_ADDRESS_BATCH_SIZE,
                last_bag_id=state["last_bag_id"],
            )
            state["attempted_addresses"] += batch_result["attempted_addresses"]
            state["updated"] += batch_result["updated"]
            state["skipped"] += batch_result["skipped"]
            state["failed"] += batch_result["failed"]
            state["last_bag_id"] = batch_result["last_bag_id"]

            if not batch_result["has_more"]:
                state["completed"] = True
                status = (
                    "Routename update voltooid met fouten."
                    if state["failed"]
                    else "Routename update voltooid."
                )
                self.message_user(
                    request,
                    (
                        f"{status} "
                        f"{state['updated']} van {state['total_devices']} records bijgewerkt "
                        f"({state['skipped']} overgeslagen, {state['failed']} gefaald)."
                    ),
                    level=messages.ERROR if state["failed"] else messages.INFO,
                )

        request.session[self.ROUTE_UPDATE_SESSION_KEY] = state

        total = state["total_addresses"]
        processed = state["attempted_addresses"]
        progress_percentage = 100 if total == 0 else int((processed / total) * 100)

        context = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "total": total,
            "processed": processed,
            "total_devices": state["total_devices"],
            "updated": state["updated"],
            "skipped": state["skipped"],
            "failed": state["failed"],
            "completed": state["completed"],
            "progress_percentage": min(progress_percentage, 100),
            "refresh_seconds": 1,
            "refresh_url": refresh_url,
            "return_url": return_url,
            "restart_url": reverse("admin:notification_update_routename_data")
            + "?"
            + urlencode({"restart": "1", "next": return_url}),
        }

        return TemplateResponse(
            request,
            "admin/waste/manualnotification/update_routename_data.html",
            context,
        )

    def response_add(self, request, obj: ManualNotification, post_url_continue=None):
        # only ask for confirmation if notification has send date
        if obj.send_at is not None:
            return HttpResponseRedirect(
                reverse("admin:notification_confirm_send", args=[obj.pk])
            )
        return super().response_add(request, obj, post_url_continue)

    def response_change(self, request, obj: ManualNotification):
        # only ask for confirmation if notification has send date
        if obj.send_at is not None:
            return HttpResponseRedirect(
                reverse("admin:notification_confirm_send", args=[obj.pk])
            )
        # if notification has no send date, we make sure the scheduled notification is deleted
        # if it was created before with a send date and the user changed it to no send date
        else:
            notification_service = ManualNotificationService()
            notification_service.delete_notification(obj)
            obj.send_at = None
            obj.nr_sessions = 0
            obj.save(update_fields=["send_at", "nr_sessions"])
        return super().response_change(request, obj)

    def confirm_send(self, request, object_id):
        obj = self.get_object(request, object_id)
        notification_service = ManualNotificationService()

        if request.method == "POST":
            if "confirm" in request.POST:
                notification_service.send(obj)
                if obj.nr_sessions:
                    self.message_user(
                        request,
                        f"Bericht aangemaakt voor {obj.nr_sessions} gebruikers",
                        level=messages.INFO,
                    )
                else:
                    self.message_user(
                        request,
                        "Geen gebruikers gevonden om bericht voor aan te maken! Verzenddatum is leeggemaakt.",
                        level=messages.ERROR,
                    )
                    notification_service.delete_notification(obj)
                    obj.send_at = None
                    obj.save(update_fields=["send_at"])

            else:
                self.message_user(
                    request,
                    "Actie is afgebroken. Verzenddatum is leeggemaakt.",
                    level=messages.WARNING,
                )
                notification_service.delete_notification(obj)
                obj.send_at = None
                obj.nr_sessions = 0
                obj.save(update_fields=["send_at", "nr_sessions"])
            return HttpResponseRedirect(
                reverse("admin:waste_manualnotification_changelist")
            )

        device_ids = notification_service.get_device_ids(obj)
        context = {
            **self.admin_site.each_context(request),
            "nr_sessions": len(device_ids),
            "notification": obj,
            "affected_routes": self.affected_routes_display(obj),
        }
        return TemplateResponse(
            request, "admin/notification_confirm_send.html", context
        )

    def affected_routes_display(self, obj):
        affected_routes = list(obj.affected_routes.all())
        if not affected_routes:
            return mark_safe(
                "<div style='color: #999;'>Geen routes geselecteerd.</div>"
            )

        inner = format_html_join(
            "",
            "<div style='padding:2px 0;'>{}</div>",
            ((r.name,) for r in affected_routes),
        )
        return format_html(
            "<div style='border:1px solid #ccc; padding:5px; "
            "max-height:200px; overflow-y:auto; background:#f9f9f9;'>{}</div>",
            inner,
        )

    affected_routes_display.short_description = "Geselecteerde routes"

    def get_readonly_fields(self, request, obj=None):
        if obj:
            return [
                "nr_sessions",
                "created_by",
            ]
        return []

    def get_exclude(self, request, obj=None):
        exclude = ["image", "image_set_id", "image_description"]
        if obj:
            return exclude
        else:
            return exclude + ["created_by"]

    @admin.display(boolean=True, description="Heeft url")
    def has_url(self, obj: ManualNotification) -> bool:
        return bool(obj.url)

    @admin.display(boolean=True, description="Heeft deeplink")
    def has_deeplink(self, obj: ManualNotification) -> bool:
        return bool(obj.deeplink)

    @admin.display(boolean=True, description="Verstuurd?")
    def send(self, obj: ManualNotification) -> bool:
        return (
            obj.send_at is not None
            and obj.nr_sessions > 0
            and obj.send_at <= timezone.now()
        )

    @admin.display(boolean=True, description="Kan gewijzigd worden")
    def can_change_notification(self, obj: ManualNotification) -> bool:
        return not self._notification_is_locked(obj)

    def render_change_form(
        self, request, context, add=False, change=False, form_url="", obj=None
    ):
        if add:
            waste_device_service = WasteDeviceService()
            total_rows = waste_device_service.get_total_rows()
            rows_without_route_updated_at = (
                waste_device_service.get_rowcount_without_route_updated_at()
            )
            last_route_update = waste_device_service.get_latest_route_updated_at()
            add_url = reverse("admin:waste_manualnotification_add")
            context["route_update_url"] = (
                reverse("admin:notification_update_routename_data")
                + "?"
                + urlencode({"restart": "1", "next": add_url})
            )
            context["total_waste_device_rows"] = total_rows
            context["rows_without_route_updated_at"] = rows_without_route_updated_at
            context["last_route_update"] = last_route_update
            context["route_update_state"] = request.session.get(
                self.ROUTE_UPDATE_SESSION_KEY
            )

        context["show_save"] = True
        context["show_save_and_continue"] = False
        context["show_save_and_add_another"] = False
        return super().render_change_form(request, context, add, change, form_url, obj)

    @staticmethod
    def _notification_is_locked(notification: ManualNotification) -> bool:
        if notification.send_at is not None and notification.send_at <= timezone.now():
            return True
        return False

    class Media:
        js = ("js/persist_scroll.js",)
