import logging
import random

from azure.monitor.opentelemetry import configure_azure_monitor
from django.conf import settings
from opentelemetry.instrumentation.django import DjangoInstrumentor
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
from opentelemetry.sdk.resources import SERVICE_NAME, Resource

logger = logging.getLogger(__name__)


HEALTH_CHECK_OTEL_EXCLUDED_URLS = r".*/[^/]+/health(?:\?.*)?$"


class RequestLogSamplingFilter(logging.Filter):
    """
    Logging filter that samples successful requests at a configurable rate,
    but always logs failed requests (HTTP status >= 400) and requests with missing/unknown status.
    Sampling rate is read from the REQUEST_LOG_SAMPLE_RATE environment variable or Django settings.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._sample_rate = self._get_sample_rate()

    @staticmethod
    def _get_sample_rate() -> float:
        try:
            sample_rate = float(getattr(settings, "REQUEST_LOG_SAMPLE_RATE", 1.0))
        except TypeError, ValueError:
            raise ValueError(
                "REQUEST_LOG_SAMPLE_RATE must be a float between 0.0 and 1.0"
            )
        if sample_rate < 0.0 or sample_rate > 1.0:
            raise ValueError(
                "REQUEST_LOG_SAMPLE_RATE must be a float between 0.0 and 1.0"
            )
        return sample_rate

    def filter(self, record):
        if self._is_health_check_request(record):
            return False

        status_code = getattr(record, "status_code", None)
        try:
            if status_code is not None:
                status_code = int(status_code)
        except TypeError, ValueError:
            status_code = None

        # Always log failed requests (status >= 400) or unknown/missing status
        if status_code is None or status_code >= 400:
            return True

        # Sample successful requests (status < 400)
        return random.random() < self._sample_rate

    @staticmethod
    def _is_health_check_request(record) -> bool:
        if not record.args or not isinstance(record.args[0], str):
            return False

        request_line_parts = record.args[0].split()
        if len(request_line_parts) < 2:
            return False

        request_path = request_line_parts[1].partition("?")[0]
        return request_path.endswith("/health")


def setup_opentelemetry():
    if not hasattr(settings, "APPLICATIONINSIGHTS_CONNECTION_STRING"):
        logger.info(
            "APPLICATIONINSIGHTS_CONNECTION_STRING is not set, skipping OpenTelemetry setup"
        )
        return

    if not settings.APPLICATIONINSIGHTS_CONNECTION_STRING:
        logger.warning(
            "APPLICATIONINSIGHTS_CONNECTION_STRING is required to enable OpenTelemetry, skipping it"
        )
        return

    if not settings.SERVICE_NAME:
        logger.warning(
            "SERVICE_NAME is not set, required for setting up OpenTelemetry, skipping it"
        )
        return

    logger.debug("Setting up OpenTelemetry...")
    instrumentation_options = {
        "azure_sdk": {"enabled": True},
        # Azure Monitor does not forward excluded_urls to the instrumentor.
        "django": {"enabled": False},
        "psycopg2": {"enabled": settings.ENVIRONMENT_SLUG in ("o", "t")},
        "requests": {"enabled": True},
        "urllib": {"enabled": True},
        "urllib3": {"enabled": True},
        # HTTPX is instrumented explicitly below, not by Azure Monitor as well.
        "httpx": {"enabled": False},
    }
    configure_azure_monitor(
        connection_string=settings.APPLICATIONINSIGHTS_CONNECTION_STRING,
        enable_live_metrics=True,
        logger_name="root",
        instrumentation_options=instrumentation_options,
        resource=Resource.create({SERVICE_NAME: f"api-{settings.SERVICE_NAME}"}),
    )
    DjangoInstrumentor().instrument(excluded_urls=HEALTH_CHECK_OTEL_EXCLUDED_URLS)
    HTTPXClientInstrumentor().instrument()
    logger.debug("OpenTelemetry has been enabled!")
