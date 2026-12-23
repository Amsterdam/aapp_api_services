import os
from unittest.mock import patch

import pytest
from django.apps import apps


@pytest.mark.parametrize(
    ("argv", "run_main", "should_initialize"),
    [
        (["manage.py", "runserver", "0.0.0.0:8000"], None, False),
        (["manage.py", "runserver", "0.0.0.0:8000"], "true", True),
        (["manage.py", "runserver", "--noreload"], None, True),
        (["manage.py", "shell"], None, True),
        (["gunicorn", "news.asgi:application"], None, True),
    ],
)
def test_telemetry_only_skips_runserver_autoreloader_parent(
    argv, run_main, should_initialize
):
    with (
        patch("core.apps.sys.argv", argv),
        patch.dict(os.environ, {"RUN_MAIN": run_main} if run_main else {}, clear=True),
        patch("core.apps.register_heif_opener") as register_heif,
        patch("core.apps.setup_opentelemetry") as setup_telemetry,
    ):
        apps.get_app_config("core").ready()

    register_heif.assert_called_once_with()
    if should_initialize:
        setup_telemetry.assert_called_once_with()
    else:
        setup_telemetry.assert_not_called()
