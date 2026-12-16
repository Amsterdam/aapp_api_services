import os
from urllib.parse import urljoin
from uuid import uuid4

SECRET_KEY = os.getenv("SECRET_KEY", str(uuid4()))

APPLICATIONINSIGHTS_CONNECTION_STRING = os.getenv(
    "APPLICATIONINSIGHTS_CONNECTION_STRING"
)

DEBUG = True
CSRF_COOKIE_SECURE = False
SESSION_COOKIE_SECURE = False
SESSION_EXPIRE_AT_BROWSER_CLOSE = False

ALLOWED_HOSTS = ["*"]

IMAGE_API = os.getenv("IMAGE_API", "https://ontw.app.amsterdam.nl")
IMAGE_BASE_URL = urljoin(
    IMAGE_API, os.getenv("IMAGE_BASE_PATH", "/internal-image/api/v1/")
)
IMAGE_ENDPOINTS = {
    "POST_IMAGE": urljoin(IMAGE_BASE_URL, "image"),
    "POST_IMAGE_FROM_URL": urljoin(IMAGE_BASE_URL, "image/from_url"),
    "DETAIL": urljoin(IMAGE_BASE_URL, "image"),
}

# temporary settings for notification service, to be removed after migration
NOTIFICATION_API = os.getenv("NOTIFICATION_API", "https://ontw.app.amsterdam.nl")
NOTIFICATION_BASE_URL_EXTERNAL = urljoin(
    NOTIFICATION_API, os.getenv("NOTIFICATION_BASE_PATH_EXT", "/notification/api/v1/")
)
NOTIFICATION_ENDPOINT = {
    "WASTE": urljoin(NOTIFICATION_BASE_URL_EXTERNAL, "device/waste"),
    "BURNING_GUIDE": urljoin(NOTIFICATION_BASE_URL_EXTERNAL, "device/burning-guide"),
}
