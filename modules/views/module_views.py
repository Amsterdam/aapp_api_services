import logging
from collections import defaultdict

from django.db.models import Prefetch, Q
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.cache import cache_page
from rest_framework import generics, status
from rest_framework.generics import ListAPIView
from rest_framework.response import Response

from core.authentication import InternalAPIKeyAuthentication
from core.utils.openapi_utils import custom_extend_schema, extend_schema_for_api_key
from modules.exceptions import ReleaseNotFoundException
from modules.icons import ModuleIconPath
from modules.models import Announcement, AppRelease, Maintenance, ReleaseModuleStatus
from modules.serializers.release_serializers import (
    DEFAULT_DATE_FORMAT,
    AppReleaseSerializer,
    AppReleaseUpdateRequestSerializer,
    AppReleaseUpdateResponseSerializer,
    ReleaseListResponseSerializer,
)
from modules.utils import VersionQueries

logger = logging.getLogger(__name__)


class ReleaseDetailView(generics.GenericAPIView):
    """
    View for both retrieving and updating the details of a specific app release.
    The release is identified by its version number, which is provided as a URL parameter.
    The view supports GET requests for retrieving release details, and PATCH requests for updating the published, deprecated, and unpublished dates of the release.
    """

    serializer_class = AppReleaseSerializer
    lookup_field = "version"
    lookup_url_kwarg = "version"
    http_method_names = ["get", "patch"]

    def get_queryset(self):
        # keep only non MAMS modules and order them by sort_order
        prefetch = Prefetch(
            "releasemodulestatus_set",
            queryset=ReleaseModuleStatus.objects.select_related(
                "module_version__module"
            )
            .filter(module_version__module__is_mams_theme=False)
            .order_by("sort_order"),
        )
        return AppRelease.objects.prefetch_related(prefetch)

    def get_object(self):
        version = self.kwargs.get(self.lookup_url_kwarg)
        if version == "latest":
            releases = AppRelease.objects.all()
            if not releases:
                raise ReleaseNotFoundException
            version = VersionQueries.get_highest_version([x.version for x in releases])

        release = self.get_queryset().filter(version=version).first()
        if release is None:
            raise ReleaseNotFoundException(
                f"Release version '{version}' does not exist."
            )
        return release

    def get_serializer_class(self):
        request_method = getattr(self.request, "method", None)
        if request_method == "PATCH":
            return AppReleaseUpdateRequestSerializer
        return AppReleaseSerializer

    def get_authenticators(self):
        request_method = getattr(self.request, "method", None)
        if request_method == "PATCH":
            return [InternalAPIKeyAuthentication()]
        return []

    def check_maintenance(self, release, now):
        """
        Check for active maintenance records related to the modules in the given release at the specified time.
        A maintenance record is considered active if its notice or offline time is less than or equal to the specified time and it is not marked as deleted.
        """
        module_ids = [
            item.module_version.module_id
            for item in release.releasemodulestatus_set.all()
        ]
        maintenance_records = (
            Maintenance.objects.filter(module_id__in=module_ids, is_deleted=False)
            .filter(Q(module_alert_at__lte=now) | Q(module_offline_at__lte=now))
            .order_by("module_id", "pk")
        )
        maintenance_by_module: dict[int, list[Maintenance]] = defaultdict(list)
        for maintenance in maintenance_records:
            maintenance_by_module[maintenance.module_id].append(maintenance)
        return maintenance_by_module

    def get_release_notes(self, obj: AppRelease) -> str:
        return obj.release_notes

    def get_latest_release_notes(self, obj: AppRelease) -> str:
        latest_release = VersionQueries.get_highest_published_release()
        return latest_release.release_notes if latest_release else None

    def get_published(self, obj: AppRelease) -> str:
        result = None
        if obj.published:
            result = timezone.localtime(obj.published).strftime(DEFAULT_DATE_FORMAT)
        return result

    def get_unpublished(self, obj: AppRelease) -> str:
        result = None
        if obj.unpublished:
            result = timezone.localtime(obj.unpublished).strftime(DEFAULT_DATE_FORMAT)
        return result

    def get_deprecated(self, obj: AppRelease) -> str:
        result = None
        if obj.deprecated:
            result = timezone.localtime(obj.deprecated).strftime(DEFAULT_DATE_FORMAT)
        return result

    def get_latest_version(self, obj: AppRelease) -> str:
        latest_release = VersionQueries.get_highest_published_release()
        return latest_release.version if latest_release else None

    def get_is_deprecated(self, obj: AppRelease) -> bool:
        today = timezone.now()
        return obj.deprecated is not None and today >= obj.deprecated

    def get_is_supported(self, obj: AppRelease) -> bool:
        today = timezone.now()
        return obj.unpublished is None or obj.unpublished >= today

    def get_status(self, module):
        if (
            module.status == ReleaseModuleStatus.Status.INACTIVE
            or module.module_version.module.status
            == ReleaseModuleStatus.Status.INACTIVE
        ):
            return ReleaseModuleStatus.Status.INACTIVE
        return ReleaseModuleStatus.Status.ACTIVE

    def get_offline_maintenance(self, maintenance_records, now):
        return next(
            (
                maintenance
                for maintenance in maintenance_records
                if maintenance.module_offline_at
                and maintenance.module_offline_at <= now
            ),
            None,
        )

    def get_alerts(self, maintenance_records, now):
        alerts = []
        for maintenance in maintenance_records:
            if maintenance.module_alert_at and maintenance.module_alert_at <= now:
                alerts.append(
                    {
                        "type": maintenance.module_alert_type,
                        "title": maintenance.module_alert_title,
                        "body": maintenance.module_alert_body,
                        "url": maintenance.module_alert_url,
                        "urlLabel": maintenance.module_alert_url_label,
                    }
                )
        return alerts

    def get_module_status_data(self, module, maintenance_records, now):
        module_obj = module.module_version.module
        status = self.get_status(module)
        offline_maintenance = (
            self.get_offline_maintenance(maintenance_records, now)
            if status == ReleaseModuleStatus.Status.ACTIVE
            else None
        )
        status_data = {
            "status": status,
            "moduleStatus": module_obj.status,
            "moduleAppReason": module_obj.app_reason,
            "moduleFallbackUrl": module_obj.fallback_url,
            "moduleButtonLabel": module_obj.button_label,
            "alerts": (
                self.get_alerts(maintenance_records, now)
                if status == ReleaseModuleStatus.Status.ACTIVE
                else []
            ),
        }

        if offline_maintenance:
            status_data.update(
                status=ReleaseModuleStatus.Status.INACTIVE,
                moduleStatus=ReleaseModuleStatus.Status.INACTIVE,
                moduleAppReason=(
                    offline_maintenance.app_reason or status_data["moduleAppReason"]
                ),
                moduleFallbackUrl=(
                    offline_maintenance.fallback_url or status_data["moduleFallbackUrl"]
                ),
                moduleButtonLabel=(
                    offline_maintenance.button_label or status_data["moduleButtonLabel"]
                ),
            )
        return status_data

    def get_module_data(self, module, maintenance_by_module, now):
        module_version = module.module_version
        module_obj = module_version.module
        maintenance_records = maintenance_by_module.get(module_version.module_id, [])
        icon_name = module_version.icon

        return {
            "moduleSlug": module_obj.slug,
            "isNew": module_obj.is_new,
            "version": module_version.version,
            "title": module_version.title,
            "description": module_version.description,
            "icon": icon_name,
            "iconPath": (
                ModuleIconPath.get(icon_name, ModuleIconPath["info"])
                if icon_name
                else ModuleIconPath["info"]
            ),
            **self.get_module_status_data(module, maintenance_records, now),
            "releaseStatus": module.status,
            "releaseAppReason": module.app_reason,
            "releaseFallbackUrl": module.fallback_url,
            "releaseButtonLabel": module.button_label,
            "sortOrder": module.sort_order,
        }

    def get_modules_data(self, modules, maintenance_by_module, now):
        return [
            self.get_module_data(module, maintenance_by_module, now)
            for module in modules
        ]

    def get_announcements(self, release, now):
        return Announcement.objects.filter(
            Q(release__isnull=True) | Q(release=release),
            announcement_active_at__lte=now,
            announcement_deactive_at__gte=now,
        )

    @custom_extend_schema(
        success_response=AppReleaseSerializer,
        description=(
            "Retrieve a specific release. "
            "When retrieving a release, the response includes the details of the release, including the versions of the modules it consists of. "
            "The path parameter can be a specific version in the format x.y.z or 'latest' to retrieve the latest release. "
            "If the specified release does not exist, a ReleaseNotFoundException is raised."
        ),
        default_exceptions=[ReleaseNotFoundException],
    )
    @method_decorator(cache_page(60))
    def get(self, request, *args, **kwargs):
        release = self.get_object()
        now = timezone.now()
        modules = release.releasemodulestatus_set.all()
        maintenance_by_module = self.check_maintenance(release, now)

        response_data = {
            "version": release.version,
            "releaseNotes": self.get_release_notes(release),
            "isSupported": self.get_is_supported(release),
            "isDeprecated": self.get_is_deprecated(release),
            "published": self.get_published(release),
            "unpublished": self.get_unpublished(release),
            "deprecated": self.get_deprecated(release),
            "created": release.created,
            "modified": release.modified,
            "modules": self.get_modules_data(modules, maintenance_by_module, now),
            "announcements": self.get_announcements(release, now),
            "latestVersion": self.get_latest_version(release),
            "latestReleaseNotes": self.get_latest_release_notes(release),
        }

        serializer = self.get_serializer(response_data)
        return Response(serializer.data, status=status.HTTP_200_OK)

    @extend_schema_for_api_key(
        request=AppReleaseUpdateRequestSerializer,
        success_response=AppReleaseUpdateResponseSerializer,
        description=(
            "Update the published, deprecated, and unpublished dates of a release. "
            "The request body should include the new values for these fields. "
            "Only these fields will be updated; other fields will be ignored."
        ),
        exceptions=[ReleaseNotFoundException],
    )
    def patch(self, request, *args, **kwargs):
        """Update the published, deprecated, and unpublished dates of a release."""
        release = self.get_object()
        serializer = self.get_serializer(release, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(data={"status": "OK"}, status=status.HTTP_200_OK)


class AppReleaseListView(ListAPIView):
    serializer_class = ReleaseListResponseSerializer
    authentication_classes = [InternalAPIKeyAuthentication]
    queryset = AppRelease.objects.all().order_by("-created")

    @extend_schema_for_api_key(
        success_response=ReleaseListResponseSerializer(many=True),
        description=(
            "Retrieve a list of all releases. "
            "The response includes the version number, published, deprecated, and unpublished dates of each release."
        ),
    )
    def get(self, *args, **kwargs):
        return super().get(*args, **kwargs)
