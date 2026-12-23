from django.contrib import admin
from django.contrib.auth.models import Group, User

from modules.admin.announcement_admin import AnnouncementAdmin
from modules.admin.app_release_admin import AppReleaseAdmin
from modules.admin.maintenance_admin import MaintenanceAdmin
from modules.admin.module_admin import ModuleAdmin
from modules.admin.notification_admin import NotificationAdmin
from modules.admin.testdevice_admin import TestDeviceAdmin
from modules.models import (
    Announcement,
    AppRelease,
    Maintenance,
    Module,
    Notification,
    TestDevice,
)

admin.site.unregister(User)
admin.site.unregister(Group)

admin.site.site_header = "Amsterdam App Admin"
admin.site.site_title = "Amsterdam App"
admin.site.index_title = "Modules Admin"

admin.site.register(Module, ModuleAdmin)
admin.site.register(Maintenance, MaintenanceAdmin)
admin.site.register(AppRelease, AppReleaseAdmin)
admin.site.register(Announcement, AnnouncementAdmin)
admin.site.register(Notification, NotificationAdmin)
admin.site.register(TestDevice, TestDeviceAdmin)
