import asyncio
import unittest
from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch

import aiohttp
from aioresponses import aioresponses
from bs4 import BeautifulSoup
from django.test import SimpleTestCase, override_settings

from core.testing_aioresponses import patch_client_response_init
from core.utils.dvo_utils import (
    MAX_RETRY_DELAY,
    MIN_RETRY_DELAY,
    DvOClient,
    DvORequestError,
    DvOResponseError,
    _get_rate_limit_retry_delay,
    make_source_urls_absolute,
)

patch_client_response_init()

API_URL = "https://dvo.example/graphql"


class DvOContentTestCase(SimpleTestCase):
    @override_settings(DVO_URL="https://dvo.example.test")
    def test_make_source_urls_absolute_rewrites_srcset_candidates(self):
        body = (
            '<picture><source srcset="/small.jpg 1x, /large.jpg 2x">'
            '<img src="/image%20name.jpg?itok=abc"></picture>'
        )

        result = make_source_urls_absolute(body)

        self.assertEqual(
            result,
            '<picture><source srcset="https://dvo.example.test/small.jpg 1x, '
            'https://dvo.example.test/large.jpg 2x"/>'
            '<img src="https://dvo.example.test/image%20name.jpg?itok=abc"/></picture>',
        )

    @override_settings(DVO_URL="https://dvo.example.test")
    def test_make_source_urls_absolute_preserves_absolute_urls(self):
        body = (
            '<source srcset="https://cdn.example.test/image.jpg 1x">'
            '<img src="https://cdn.example.test/image.jpg">'
        )

        self.assertEqual(
            make_source_urls_absolute(body),
            '<source srcset="https://cdn.example.test/image.jpg 1x"/>'
            '<img src="https://cdn.example.test/image.jpg"/>',
        )

    @override_settings(DVO_URL="https://dvo.example.test")
    def test_make_source_urls_absolute_preserves_encoded_paths_and_descriptors(self):
        body = (
            "<picture><source srcset='"
            "/sites/default/files/bomen%20Molenwijk.jpg?itok=abc 400w,\n"
            "images/large.jpg?itok=def 800w' media='(max-width: 600px)'>"
            "</source></picture>"
        )

        result = BeautifulSoup(make_source_urls_absolute(body), "html.parser")
        source = result.select_one("source")

        self.assertEqual(
            source["srcset"],
            "https://dvo.example.test/sites/default/files/"
            "bomen%20Molenwijk.jpg?itok=abc 400w, "
            "https://dvo.example.test/images/large.jpg?itok=def 800w",
        )
        self.assertEqual(source["media"], "(max-width: 600px)")

    def test_make_source_urls_absolute_handles_missing_and_empty_srcsets(self):
        for body in (
            "",
            "<p>No image</p>",
            '<source srcset="">',
            "<source>",
            '<img src="">',
            "<img>",
        ):
            with self.subTest(body=body):
                result = make_source_urls_absolute(body)

                self.assertEqual(
                    BeautifulSoup(result, "html.parser"),
                    BeautifulSoup(body, "html.parser"),
                )


class DvOClientTestCase(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.client = DvOClient(api_url=API_URL, headers={})

    def test_client_limits_default_concurrent_requests(self):
        self.assertEqual(self.client.max_concurrent_requests, 2)

    @override_settings(
        DVO_GRAPHQL_URL=API_URL,
        DVO_BASIC_AUTH_USERNAME="dvo-user",
        DVO_BASIC_AUTH_PASSWORD="dvo-password",
    )
    def test_client_uses_django_settings_for_endpoint_and_authentication(self):
        client = DvOClient()

        self.assertEqual(client.api_url, API_URL)
        self.assertEqual(
            client.headers["Authorization"],
            aiohttp.encode_basic_auth("dvo-user", "dvo-password"),
        )

    async def test_execute_query_raises_for_graphql_errors_and_logs_them(self):
        errors = [{"message": "A field could not be resolved"}]

        with aioresponses() as mocked:
            mocked.post(API_URL, payload={"data": {}, "errors": errors})

            async with self.client:
                with self.assertLogs(
                    "core.utils.dvo_utils",
                    level="WARNING",
                ) as logs:
                    with self.assertRaises(DvOResponseError) as error:
                        await self.client.execute_query(
                            "query { view { nodes { id } } }"
                        )

        self.assertIn("response contained errors", str(error.exception))
        self.assertIn("response contained errors", logs.output[0])

    async def test_execute_query_raises_for_http_errors(self):
        with aioresponses() as mocked:
            mocked.post(API_URL, status=400)

            async with self.client:
                with self.assertRaises(DvORequestError) as error:
                    await self.client.execute_query("query { view { nodes { id } } }")

        self.assertIsInstance(error.exception.__cause__, aiohttp.ClientResponseError)
        self.assertEqual(sum(len(calls) for calls in mocked.requests.values()), 1)

    @override_settings(ENVIRONMENT="otap")
    async def test_execute_query_retries_server_errors(self):
        response_data = {"view": {"nodes": [{"id": 1}]}}
        for status in (500, 503, 599):
            with self.subTest(status=status), aioresponses() as mocked:
                mocked.post(API_URL, status=status)
                mocked.post(API_URL, payload={"data": response_data})

                with patch(
                    "core.utils.dvo_utils.asyncio.sleep",
                    new_callable=AsyncMock,
                ) as sleep:
                    async with self.client:
                        result = await self.client.execute_query(
                            "query { view { nodes { id } } }"
                        )

                self.assertEqual(result, response_data)
                self.assertEqual(
                    sum(len(calls) for calls in mocked.requests.values()), 2
                )
                self.assertEqual(sleep.await_count, 1)

    @override_settings(ENVIRONMENT="otap")
    async def test_execute_query_stops_after_server_error_attempts_are_exhausted(self):
        with aioresponses() as mocked:
            mocked.post(API_URL, status=503, repeat=True)

            with patch(
                "core.utils.dvo_utils.asyncio.sleep",
                new_callable=AsyncMock,
            ) as sleep:
                async with self.client:
                    with self.assertRaises(DvORequestError) as error:
                        await self.client.execute_query(
                            "query { view { nodes { id } } }"
                        )

        self.assertIsInstance(error.exception.__cause__, aiohttp.ClientResponseError)
        self.assertEqual(error.exception.__cause__.status, 503)
        self.assertEqual(sum(len(calls) for calls in mocked.requests.values()), 3)
        self.assertEqual(sleep.await_count, 2)

    @override_settings(ENVIRONMENT="otap")
    async def test_execute_query_retries_rate_limit_using_retry_after_header(self):
        response_data = {"view": {"nodes": [{"id": 1}]}}
        query = "query { view { nodes { id } } }"
        with aioresponses() as mocked:
            mocked.post(API_URL, status=429, headers={"Retry-After": "0"})
            mocked.post(API_URL, payload={"data": response_data})

            with patch("core.utils.dvo_utils.random.uniform", return_value=0):
                async with self.client:
                    with self.assertLogs(
                        "core.utils.dvo_utils",
                        level="WARNING",
                    ) as logs:
                        result = await self.client.execute_query(query)

        self.assertEqual(result, response_data)
        logged_delay = float(
            logs.output[0].split("retrying in ", 1)[1].split(" seconds", 1)[0]
        )
        self.assertGreaterEqual(logged_delay, MIN_RETRY_DELAY)
        self.assertLessEqual(logged_delay, MAX_RETRY_DELAY)
        self.assertEqual(sum(len(calls) for calls in mocked.requests.values()), 2)

    @override_settings(ENVIRONMENT="otap")
    async def test_execute_query_honors_retry_after_above_backoff_cap(self):
        response_data = {"view": {"nodes": [{"id": 1}]}}
        query = "query { view { nodes { id } } }"
        with aioresponses() as mocked:
            mocked.post(API_URL, status=429, headers={"Retry-After": "300"})
            mocked.post(API_URL, payload={"data": response_data})

            with (
                patch(
                    "core.utils.dvo_utils.asyncio.sleep",
                    new_callable=AsyncMock,
                ) as sleep,
                patch("core.utils.dvo_utils.random.uniform", return_value=0.5),
            ):
                async with self.client:
                    result = await self.client.execute_query(query)

        self.assertEqual(result, response_data)
        sleep.assert_awaited_once_with(300.5)
        self.assertEqual(sum(len(calls) for calls in mocked.requests.values()), 2)

    @override_settings(ENVIRONMENT="otap")
    async def test_execute_query_stops_after_rate_limit_attempts_are_exhausted(self):
        with aioresponses() as mocked:
            mocked.post(
                API_URL,
                status=429,
                headers={"Retry-After": "0"},
                repeat=True,
            )

            with patch("core.utils.dvo_utils.random.uniform", return_value=0):
                async with self.client:
                    with self.assertRaises(DvORequestError) as error:
                        await self.client.execute_query(
                            "query { view { nodes { id } } }"
                        )

        self.assertIsInstance(error.exception.__cause__, aiohttp.ClientResponseError)
        self.assertEqual(sum(len(calls) for calls in mocked.requests.values()), 3)

    @override_settings(ENVIRONMENT="otap")
    async def test_execute_query_wraps_connection_failure_after_retries(self):
        query = "query { view { nodes { id } } }"
        with aioresponses() as mocked:
            mocked.post(
                API_URL,
                exception=aiohttp.ClientConnectionError("connection refused"),
                repeat=True,
            )

            with patch(
                "core.utils.dvo_utils.asyncio.sleep",
                new_callable=AsyncMock,
            ) as sleep:
                async with self.client:
                    with self.assertRaises(DvORequestError) as error:
                        await self.client.execute_query(query)

        self.assertIsInstance(error.exception.__cause__, aiohttp.ClientConnectionError)
        self.assertEqual(sum(len(calls) for calls in mocked.requests.values()), 3)
        self.assertEqual(sleep.await_count, 2)

    @override_settings(ENVIRONMENT="otap")
    async def test_execute_query_retries_server_disconnect(self):
        response_data = {"view": {"nodes": [{"id": 1}]}}
        query = "query { view { nodes { id } } }"
        with aioresponses() as mocked:
            mocked.post(API_URL, exception=aiohttp.ServerDisconnectedError())
            mocked.post(API_URL, payload={"data": response_data})

            with (
                patch(
                    "core.utils.dvo_utils.asyncio.sleep",
                    new_callable=AsyncMock,
                ) as sleep,
                patch("core.utils.dvo_utils.random.uniform", return_value=0),
            ):
                async with self.client:
                    with self.assertLogs(
                        "core.utils.dvo_utils",
                        level="WARNING",
                    ) as logs:
                        result = await self.client.execute_query(query)

        self.assertEqual(result, response_data)
        self.assertIn("ServerDisconnectedError", logs.output[0])
        sleep.assert_awaited_once()
        self.assertGreaterEqual(sleep.await_args.args[0], MIN_RETRY_DELAY)
        self.assertLessEqual(sleep.await_args.args[0], MAX_RETRY_DELAY)
        self.assertEqual(sum(len(calls) for calls in mocked.requests.values()), 2)

    @override_settings(ENVIRONMENT="local")
    async def test_local_request_delay_is_awaited(self):
        response_data = {"view": {"nodes": [{"id": 1}]}}
        with aioresponses() as mocked:
            mocked.post(API_URL, payload={"data": response_data})

            with patch(
                "core.utils.dvo_utils.asyncio.sleep",
                new_callable=AsyncMock,
            ) as sleep:
                async with self.client:
                    result = await self.client.execute_query(
                        "query { view { nodes { id } } }"
                    )

        self.assertEqual(result, response_data)
        sleep.assert_awaited_once_with(2)

    def test_rate_limit_retry_delay_uses_exponential_fallback(self):
        with patch("core.utils.dvo_utils.random.uniform", return_value=1) as jitter:
            delays = [
                _get_rate_limit_retry_delay(None, 1),
                _get_rate_limit_retry_delay(None, 2),
                _get_rate_limit_retry_delay(None, 10),
            ]

        self.assertTrue(
            all(MIN_RETRY_DELAY <= delay <= MAX_RETRY_DELAY for delay in delays)
        )
        self.assertEqual(
            [call.args for call in jitter.call_args_list],
            [(0, 2), (0, 4), (0, 30)],
        )

    def test_rate_limit_retry_delay_uses_retry_after_seconds(self):
        with patch("core.utils.dvo_utils.random.uniform", return_value=0):
            delay = _get_rate_limit_retry_delay("1.5", 1)

        self.assertEqual(delay, MIN_RETRY_DELAY)

    def test_rate_limit_retry_delay_preserves_retry_after_above_minimum(self):
        with patch("core.utils.dvo_utils.random.uniform", return_value=0.5):
            delay = _get_rate_limit_retry_delay("5", 1)

        self.assertGreater(delay, 5)
        self.assertLess(delay, 6)

    def test_rate_limit_retry_delay_preserves_retry_after_seconds_above_cap(self):
        with patch("core.utils.dvo_utils.random.uniform", return_value=0.5):
            delay = _get_rate_limit_retry_delay("300", 1)

        self.assertEqual(delay, 300.5)

    def test_rate_limit_retry_delay_uses_minimum_for_past_retry_after_date(self):
        past_date = datetime(2000, 1, 1, tzinfo=timezone.utc)
        with (
            patch(
                "core.utils.dvo_utils.parsedate_to_datetime",
                return_value=past_date,
            ),
            patch("core.utils.dvo_utils.random.uniform", return_value=0),
        ):
            delay = _get_rate_limit_retry_delay(
                "Wed, 21 Oct 2015 07:28:00 GMT",
                1,
            )

        self.assertEqual(delay, MIN_RETRY_DELAY)

    def test_rate_limit_retry_delay_preserves_future_retry_after_date(self):
        future_date = datetime(2100, 1, 1, tzinfo=timezone.utc)
        with (
            patch(
                "core.utils.dvo_utils.parsedate_to_datetime",
                return_value=future_date,
            ),
            patch("core.utils.dvo_utils.random.uniform", return_value=0),
        ):
            delay = _get_rate_limit_retry_delay(
                "Fri, 01 Jan 2100 00:00:00 GMT",
                1,
            )

        self.assertGreater(delay, MAX_RETRY_DELAY)

    async def test_execute_query_rejects_responses_without_data(self):
        with aioresponses() as mocked:
            mocked.post(API_URL, payload={"errors": [{"message": "Query failed"}]})

            async with self.client:
                with self.assertRaises(DvOResponseError):
                    await self.client.execute_query("query { view { nodes { id } } }")

    async def test_execute_query_limits_concurrent_requests(self):
        active_requests = []
        peak_active_requests = []
        request_barrier = asyncio.Barrier(self.client.max_concurrent_requests)
        release_requests = asyncio.Event()
        two_requests_started = asyncio.Event()

        async def execute_query_with_retries(query, variables=None):
            active_requests.append(variables["request"])
            peak_active_requests.append(len(active_requests))
            try:
                barrier_index = await request_barrier.wait()
                if barrier_index == 0:
                    two_requests_started.set()
                await release_requests.wait()
                return {"result": variables["request"]}
            finally:
                active_requests.remove(variables["request"])

        self.client._execute_query_with_retries = AsyncMock(
            side_effect=execute_query_with_retries
        )

        async with self.client:
            requests = [
                asyncio.create_task(
                    self.client.execute_query(
                        "query { result }",
                        {"request": request_number},
                    )
                )
                for request_number in range(6)
            ]
            await asyncio.wait_for(two_requests_started.wait(), timeout=1)
            await asyncio.sleep(0)
            try:
                self.assertEqual(
                    len(active_requests),
                    self.client.max_concurrent_requests,
                )
                self.assertEqual(
                    max(peak_active_requests),
                    self.client.max_concurrent_requests,
                )
            finally:
                release_requests.set()
            results = await asyncio.gather(*requests)

        self.assertEqual(
            results,
            [{"result": request_number} for request_number in range(6)],
        )

    async def test_execute_paginated_view_query_fetches_every_page(self):
        requested_variables = []

        async def execute_query(query, variables=None):
            requested_variables.append(variables)
            page = variables["page"]
            return {
                "view": {
                    "nodes": [{"id": page}],
                    "pagination": {"totalPages": 3},
                }
            }

        self.client.execute_query = AsyncMock(side_effect=execute_query)

        nodes = await self.client.execute_paginated_view_query(
            "query($paragraphId: Int!, $page: Int!) { view { nodes { id } } }",
            {"paragraphId": 123},
        )

        self.assertEqual(nodes, [{"id": 1}, {"id": 2}, {"id": 3}])
        self.assertEqual(
            [variables["page"] for variables in requested_variables],
            [1, 2, 3],
        )
        self.assertTrue(
            all(variables["paragraphId"] == 123 for variables in requested_variables)
        )

    async def test_execute_paginated_view_queries_runs_queries_concurrently(self):
        query_barrier = asyncio.Barrier(
            2
        )  # Ensure both queries reach this point before proceeding to simulate concurrency

        async def execute_query(query, variables=None):
            await query_barrier.wait()
            return {
                "view": {
                    "nodes": [{"paragraphId": variables["paragraphId"]}],
                    "pagination": {"totalPages": 1},
                }
            }

        self.client.execute_query = AsyncMock(side_effect=execute_query)

        results = await asyncio.wait_for(
            self.client.execute_paginated_view_queries(
                "query($paragraphId: Int!, $page: Int!) { view { nodes { paragraphId } } }",
                [{"paragraphId": 123}, {"paragraphId": 456}],
            ),
            timeout=1,
        )

        self.assertEqual(
            results,
            [
                [{"paragraphId": 123}],
                [{"paragraphId": 456}],
            ],
        )

    async def test_execute_paginated_view_query_rejects_invalid_page_count(self):
        self.client.execute_query = AsyncMock(
            return_value={
                "view": {
                    "nodes": [],
                    "pagination": {"totalPages": None},
                }
            }
        )

        with self.assertRaises(DvOResponseError):
            await self.client.execute_paginated_view_query(
                "query { view { nodes { id } } }"
            )

    async def test_execute_paginated_view_queries_logs_errors(self):
        self.client.execute_query = AsyncMock(
            side_effect=RuntimeError("DvO is unavailable")
        )

        with self.assertLogs("core.utils.dvo_utils", level="ERROR"):
            await self.client.execute_paginated_view_queries(
                "query($paragraphId: Int!, $page: Int!) { view { nodes { id } } }",
                [{"paragraphId": 123}, {"paragraphId": 456}],
            )
