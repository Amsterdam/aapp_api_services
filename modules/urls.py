from django.urls import path
from modules.views.search_view import search
from core.urls import get_admin_paths, get_swagger_paths
from core.views.health_views import HealthCheckView
from modules.views.module_views import AppReleaseListView, ReleaseDetailView
from modules.views.theme_views import MijnAmsterdamThemesView

BASE_PATH = "modules/api/v1"
BASE_PATH_ADMIN = "modules/admin"

urlpatterns = [
    # health check
    path(
        "modules/health",
        HealthCheckView.as_view(),
        name="health-check",
    ),
    path(
        BASE_PATH + "/release/<str:version>",
        ReleaseDetailView.as_view(),
        name="modules-release-detail",
    ),
    path(
        BASE_PATH + "/releases",
        AppReleaseListView.as_view(),
        name="modules-release-list",
    ),
    path(
        BASE_PATH + "/themes/<str:release_version>",
        MijnAmsterdamThemesView.as_view(),
        name="modules-themes-list",
    ),
        path(
            BASE_PATH + "/search",
            search, 
            name="module-search"),
]

urlpatterns += get_swagger_paths(BASE_PATH)
urlpatterns += get_admin_paths(BASE_PATH_ADMIN, enable_oidc=False)
