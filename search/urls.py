from django.urls import path

from core.urls import get_admin_paths, get_swagger_paths

from search.views import SearchStartView

BASE_PATH = "search/api/v1"

urlpatterns = [
    
    path(
        BASE_PATH + "/search",
        SearchStartView.as_view(),
        name="search-search",
    ),
]

urlpatterns += get_swagger_paths(BASE_PATH)
