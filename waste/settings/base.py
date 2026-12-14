from core.settings.base import *  # isort:skip

SERVICE_NAME = "waste"
INSTALLED_APPS += [
    "waste.apps.WasteConfig",
    "notification.apps.NotificationsConfig",
]
MIDDLEWARE += [
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

X_FRAME_OPTIONS = "SAMEORIGIN"
MEDIA_URL = "/waste/media/"
LANGUAGE_CODE = "nl-NL"

ROOT_URLCONF = "waste.urls"

REST_FRAMEWORK["DEFAULT_AUTHENTICATION_CLASSES"] = [
    "core.authentication.APIKeyAuthentication",
]

SPECTACULAR_SETTINGS["TITLE"] = "Waste API"
SPECTACULAR_SETTINGS["PREPROCESSING_HOOKS"] = [
    "waste.schema_hooks.add_pdf_endpoint",
    "waste.schema_hooks.add_ics_endpoint",
]

STATIC_URL = "/waste/static/"

# Waste guide
WASTE_GUIDE_URL = os.getenv(
    "WASTE_GUIDE_URL", "https://acc.api.data.amsterdam.nl/v1/afvalwijzer/afvalwijzer/"
)
WASTE_GUIDE_API_KEY = os.getenv("WASTE_GUIDE_API_KEY")
WASTE_GUIDE_ADDRESS_BATCH_SIZE = 100
WASTE_GUIDE_ADDRESS_CONCURRENCY = 20
WASTE_GUIDE_ADDRESS_TIMEOUT = 4
CALENDAR_LENGTH = 42

MOCK_ENTRA_AUTH = False
ADMIN_ROLES += [
    "waste-delegated",
    "waste-publisher",
    "waste-notification-delegated",
    "waste-notification-publisher",
    "waste-recycle-delegated",
    "waste-recycle-publisher",
]

MOCK_IS_ALWAYS_CHRISTMAS = (
    os.getenv("MOCK_IS_ALWAYS_CHRISTMAS", "False").lower() == "true"
)
