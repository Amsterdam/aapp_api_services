import asyncio
from copy import deepcopy
from unittest.mock import patch

from django.test import SimpleTestCase, override_settings

from waste.services.notification_address_loader import load_waste_addresses
from waste.tests.mock_data import frequency_weekly


class FakeResponse:
    def __init__(self, payload=None, error=None):
        self.payload = payload
        self.error = error

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return None

    def raise_for_status(self):
        if self.error:
            raise self.error

    async def json(self):
        return self.payload


class FakeSession:
    def __init__(self, responses):
        self.responses = responses
        self.calls = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return None

    def get(self, url, *, params, headers):
        address = params["bagNummeraanduidingId"]
        self.calls.append(address)
        return FakeResponse(*self.responses[address])


class ConcurrentFakeResponse(FakeResponse):
    def __init__(self, session):
        super().__init__({"_embedded": {"afvalwijzer": []}})
        self.session = session

    async def __aenter__(self):
        self.session.active += 1
        self.session.maximum_active = max(
            self.session.maximum_active, self.session.active
        )
        await asyncio.sleep(0.001)
        return self

    async def __aexit__(self, *args):
        self.session.active -= 1


class ConcurrentFakeSession(FakeSession):
    def __init__(self):
        self.calls = []
        self.active = 0
        self.maximum_active = 0

    def get(self, url, *, params, headers):
        address = params["bagNummeraanduidingId"]
        self.calls.append(address)
        return ConcurrentFakeResponse(self)


@override_settings(ENVIRONMENT_SLUG="o")
class NotificationAddressLoaderTest(SimpleTestCase):
    def test_loads_validated_data_and_filters_unmapped_fraction(self):
        response = deepcopy(frequency_weekly.MOCK_DATA)
        unknown = deepcopy(response["_embedded"]["afvalwijzer"][0])
        unknown["afvalwijzerFractieCode"] = "unknown"
        response["_embedded"]["afvalwijzer"].append(unknown)
        session = FakeSession({"1234": (response,)})
        with patch(
            "waste.services.notification_address_loader.aiohttp.ClientSession",
            return_value=session,
        ) as create_session:
            result = load_waste_addresses(["1234"])

        self.assertEqual(len(result["1234"]), 2)
        self.assertEqual(result["1234"][0]["code"], "Rest")
        self.assertEqual(session.calls, ["1234"])
        self.assertEqual(create_session.call_args.kwargs["timeout"].total, 4)

    def test_returns_request_failure_for_address_without_retry(self):
        session = FakeSession({"broken": (None, OSError("service unavailable"))})
        with patch(
            "waste.services.notification_address_loader.aiohttp.ClientSession",
            return_value=session,
        ):
            result = load_waste_addresses(["broken"])

        self.assertIsInstance(result["broken"], Exception)
        self.assertEqual(session.calls, ["broken"])

    def test_isolates_malformed_upstream_data_as_an_address_failure(self):
        session = FakeSession(
            {"malformed": ({"_embedded": {"afvalwijzer": [{"code": "Rest"}]}},)}
        )
        with patch(
            "waste.services.notification_address_loader.aiohttp.ClientSession",
            return_value=session,
        ):
            result = load_waste_addresses(["malformed"])

        self.assertIsInstance(result["malformed"], Exception)
        self.assertEqual(session.calls, ["malformed"])

    @override_settings(WASTE_GUIDE_ADDRESS_CONCURRENCY=3)
    def test_limits_simultaneous_requests(self):
        session = ConcurrentFakeSession()
        with patch(
            "waste.services.notification_address_loader.aiohttp.ClientSession",
            return_value=session,
        ):
            result = load_waste_addresses([f"bag-{index}" for index in range(10)])

        self.assertEqual(len(result), 10)
        self.assertLessEqual(session.maximum_active, 3)
