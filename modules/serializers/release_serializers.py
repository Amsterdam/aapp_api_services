from rest_framework import serializers

from modules.models import AppRelease

DEFAULT_DATE_FORMAT = "%Y-%m-%d"


class AlertSerializer(serializers.Serializer):
    type = serializers.CharField(read_only=True)
    title = serializers.CharField(read_only=True)
    body = serializers.CharField(read_only=True)
    url = serializers.CharField(read_only=True)
    urlLabel = serializers.CharField(read_only=True)


class ReleaseModuleResponseSerializer(serializers.Serializer):
    moduleSlug = serializers.CharField(read_only=True)
    isNew = serializers.BooleanField(read_only=True)
    version = serializers.CharField(read_only=True)
    title = serializers.CharField(read_only=True)
    description = serializers.CharField(read_only=True)
    icon = serializers.CharField(read_only=True, allow_null=True)
    iconPath = serializers.CharField(read_only=True)
    status = serializers.IntegerField(read_only=True)
    moduleStatus = serializers.IntegerField(read_only=True)
    moduleAppReason = serializers.CharField(read_only=True, allow_null=True)
    moduleFallbackUrl = serializers.CharField(read_only=True, allow_null=True)
    moduleButtonLabel = serializers.CharField(read_only=True, allow_null=True)
    releaseStatus = serializers.IntegerField(read_only=True)
    releaseAppReason = serializers.CharField(read_only=True, allow_null=True)
    releaseFallbackUrl = serializers.CharField(read_only=True, allow_null=True)
    releaseButtonLabel = serializers.CharField(read_only=True, allow_null=True)
    alerts = AlertSerializer(many=True, read_only=True)
    sortOrder = serializers.IntegerField(read_only=True)


class AnnouncementResponseSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    title = serializers.CharField(read_only=True)
    icon = serializers.CharField(read_only=True, allow_null=True)
    deeplink = serializers.CharField(read_only=True)
    linkLabel = serializers.CharField(
        source="link_label", read_only=True, allow_null=True
    )
    html = serializers.CharField(read_only=True, allow_null=True)
    announcementActiveAt = serializers.DateTimeField(
        source="announcement_active_at", read_only=True
    )
    announcementDeactiveAt = serializers.DateTimeField(
        source="announcement_deactive_at", read_only=True
    )
    sortOrder = serializers.IntegerField(source="sort_order", read_only=True)


class AppReleaseSerializer(serializers.Serializer):
    """
    ModuleVersions by release

    Some remarks:
    1. releaseNotes refers to the release notes of the latest release
    2. supported and deprecated refer to the current release
    3. latestVersion refers to the latest published version
    """

    version = serializers.CharField(read_only=True)
    releaseNotes = serializers.CharField(read_only=True)
    isSupported = serializers.BooleanField(read_only=True)
    isDeprecated = serializers.BooleanField(read_only=True)
    published = serializers.CharField(read_only=True, allow_null=True)
    unpublished = serializers.CharField(read_only=True, allow_null=True)
    deprecated = serializers.CharField(read_only=True, allow_null=True)
    created = serializers.DateTimeField(read_only=True)
    modified = serializers.DateTimeField(read_only=True)
    modules = ReleaseModuleResponseSerializer(many=True, read_only=True)
    announcements = AnnouncementResponseSerializer(many=True, read_only=True)
    latestVersion = serializers.CharField(read_only=True, allow_null=True)
    latestReleaseNotes = serializers.CharField(read_only=True, allow_null=True)


class AppReleaseUpdateRequestSerializer(serializers.ModelSerializer):
    class Meta:
        model = AppRelease
        fields = ["published", "unpublished", "deprecated"]


class AppReleaseUpdateResponseSerializer(serializers.Serializer):
    status = serializers.CharField()


class ReleaseListResponseSerializer(serializers.ModelSerializer):
    class Meta:
        model = AppRelease
        fields = [
            "version",
            "published",
            "unpublished",
            "deprecated",
            "created",
            "modified",
        ]
