import os
import sys

from django.apps import AppConfig
from pillow_heif import register_heif_opener

from core.utils.logging_utils import setup_opentelemetry


class CoreConfig(AppConfig):
    name = "core"

    def ready(self):
        register_heif_opener()
        # The autoreloader's parent process does not serve requests.
        if (
            sys.argv[1:2] == ["runserver"]
            and "--noreload" not in sys.argv
            and os.environ.get("RUN_MAIN") != "true"
        ):
            return
        setup_opentelemetry()
