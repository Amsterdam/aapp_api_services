from core.settings.base import *  

INSTALLED_APPS += [
    "search.apps.SearchConfig",
    
]

ROOT_URLCONF = "search.urls"

SPECTACULAR_SETTINGS["TITLE"] = "Search API"

LOGGING["loggers"]["search"] = {
    "level": "DEBUG",
    "handlers": ["console"],
    "propagate": False,
}