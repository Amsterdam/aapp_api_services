from core.settings.base import *  
import os

INSTALLED_APPS += [
    "search.apps.SearchConfig",
    "notification.apps.NotificationsConfig",
]

ROOT_URLCONF = "search.urls"

SPECTACULAR_SETTINGS["TITLE"] = "Search API"

LOGGING["loggers"]["search"] = {
    "level": "DEBUG",
    "handlers": ["console"],
    "propagate": False,
}
# ENGINE_KEY = os.environ.get("ENGINE_KEY")
# SWIFTYPE_URL = os.environ.get("SWIFTYPE_URL")
SWIFTYPE_URL = "https://search-api.swiftype.com/api/v1/public/engines/search.json"
ENGINE_KEY = "zw32MDuzZjzNC8VutizD"