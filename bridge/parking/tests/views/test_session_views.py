import json
from datetime import datetime, timezone
from unittest.mock import patch

import httpx
import jwt
import respx
from django.urls import reverse
from freezegun import freeze_time
from uritemplate import URITemplate

from bridge.parking.services.ssp import SSPEndpointExternal
from bridge.parking.tests.mock_data_external import (
    cost_calculator,
    parking_session_activate,
    parking_session_edit,
    parking_session_list,
    parking_session_start,
)
from bridge.parking.tests.views.base_ssp_view import BaseSSPTestCase
from bridge.parking.views.session_views import (
    ParkingSessionActivateView,
    ParkingSessionDetailView,
    ParkingSessionListView,
    ParkingSessionReceiptView,
    ParkingSessionVisitorListView,
)


@patch("time.sleep", return_value=None)
class TestParkingSessionActivateView(BaseSSPTestCase):
    def setUp(self):
        super().setUp()
        self.url = reverse("parking-session-activate")
        self.payload = {"report_code": "1001", "vehicle_id": "SSP123"}
        self.test_response = parking_session_activate.MOCK_RESPONSE

    def test_successful(self, _):
        resp = respx.post(ParkingSessionActivateView.ssp_endpoint).mock(
            return_value=httpx.Response(200, json=self.test_response)
        )

        response = self.client.post(
            self.url, data=self.payload, format="json", headers=self.api_headers
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(resp.call_count, 1)

    def test_3_retries_on_exception(self, _):
        resp = respx.post(ParkingSessionActivateView.ssp_endpoint).mock(
            return_value=httpx.Response(500, json={"message": "server error"})
        )
        response = self.client.post(
            self.url, data=self.payload, format="json", headers=self.api_headers
        )
        self.assertEqual(response.status_code, 500)
        self.assertEqual(resp.call_count, 3)

    def test_3_retries_on_gateway_timeout(self, _):
        resp = respx.post(ParkingSessionActivateView.ssp_endpoint).mock(
            return_value=httpx.Response(502, json={"message": "server error"})
        )
        response = self.client.post(
            self.url, data=self.payload, format="json", headers=self.api_headers
        )
        self.assertEqual(response.status_code, 502)
        self.assertEqual(resp.call_count, 3)

    def test_exception_before_success(self, _):
        respx.post(ParkingSessionActivateView.ssp_endpoint).mock(
            side_effect=[
                httpx.Response(500, json={"message": "server error"}),
                httpx.Response(200, json=self.test_response),
            ]
        )

        response = self.client.post(
            self.url, data=self.payload, format="json", headers=self.api_headers
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(respx.calls), 2)

    def test_timeout_retry(self, _):
        respx.post(ParkingSessionActivateView.ssp_endpoint).mock(
            side_effect=[
                httpx.TimeoutException("request timed out"),
                httpx.Response(500, json={"message": "server error"}),
                httpx.Response(200, json=self.test_response),
            ]
        )

        response = self.client.post(
            self.url, data=self.payload, format="json", headers=self.api_headers
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(respx.calls), 3)

    def test_do_not_retry_on_client_error(self, _):
        resp = respx.post(ParkingSessionActivateView.ssp_endpoint).mock(
            return_value=httpx.Response(400, json={"message": "client error"})
        )
        response = self.client.post(
            self.url, data=self.payload, format="json", headers=self.api_headers
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(resp.call_count, 1)


class TestParkingSessionListView(BaseSSPTestCase):
    def setUp(self):
        super().setUp()
        self.url = reverse("parking-sessions")
        self.payload = {
            "page": 1,
            "row_per_page": 10,
            "sort": "parking_session_id:desc",
        }
        self.test_response = parking_session_list.MOCK_RESPONSE

    def test_successful(self):
        resp = respx.post(ParkingSessionListView.ssp_endpoint).mock(
            return_value=httpx.Response(200, json=self.test_response)
        )

        response = self.client.get(self.url, headers=self.api_headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(resp.call_count, 1)

    def test_successful_with_params(self):
        resp = respx.post(ParkingSessionListView.ssp_endpoint).mock(
            return_value=httpx.Response(200, json=self.test_response)
        )

        response = self.client.get(self.url, self.payload, headers=self.api_headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(resp.call_count, 1)

    def test_successful_with_vehicle_id(self):
        resp = respx.post(ParkingSessionListView.ssp_endpoint).mock(
            return_value=httpx.Response(200, json=self.test_response)
        )

        response = self.client.get(
            self.url,
            {"vehicle_id": "ABC123"},
            headers=self.api_headers,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(resp.call_count, 1)
        self.assertEqual(len(response.data["result"]), 1)
        self.assertEqual(response.data["page"]["totalElements"], None)

    def test_successful_with_vehicle_id_no_results(self):
        resp = respx.post(ParkingSessionListView.ssp_endpoint).mock(
            return_value=httpx.Response(200, json=self.test_response)
        )

        response = self.client.get(
            self.url,
            {"vehicle_id": "1"},
            headers=self.api_headers,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(resp.call_count, 1)
        self.assertEqual(len(response.data["result"]), 0)

    @freeze_time("2025-11-04T14:30:00+00:00")
    def test_successful_with_next_24_hours(self):
        resp = respx.post(ParkingSessionListView.ssp_endpoint).mock(
            return_value=httpx.Response(
                200, json=parking_session_list.MOCK_RESPONSE_ACTIVE_PLANNED
            )
        )

        response = self.client.get(
            self.url,
            {"next_24_hours": True, "status": "COMPLETED"},
            headers=self.api_headers,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(resp.call_count, 1)
        self.assertEqual(
            resp.calls[0].request.url.params["filters[status]"], "ACTIVE,FUTURE"
        )
        self.assertEqual(len(response.data["result"]), 2)

    @freeze_time("2025-11-04T14:30:00+00:00")
    def test_filter_sessions_on_next_24_hours(self):
        test_cases = [
            {
                "name": "start date before now, end date within 24 hours",
                "session": {
                    "started_at": "2025-11-04T14:00:00+00:00",
                    "ended_at": "2025-11-04T15:00:00+00:00",
                },
                "expected_keep": True,
            },
            {
                "name": "start date within 24 hours, end date after 24 hours",
                "session": {
                    "started_at": "2025-11-04T15:00:00+00:00",
                    "ended_at": "2025-11-05T15:00:00+00:00",
                },
                "expected_keep": True,
            },
            {
                "name": "start date and end date within next 24 hours",
                "session": {
                    "started_at": "2025-11-04T15:00:00+00:00",
                    "ended_at": "2025-11-04T16:00:00+00:00",
                },
                "expected_keep": True,
            },
            {
                "name": "start date before now, end date after 24 hours",
                "session": {
                    "started_at": "2025-11-04T14:00:00+00:00",
                    "ended_at": "2025-11-05T15:00:00+00:00",
                },
                "expected_keep": True,
            },
            {
                "name": "start and end date after 24 hours",
                "session": {
                    "started_at": "2025-11-05T15:00:01+00:00",
                    "ended_at": "2025-11-05T16:00:00+00:00",
                },
                "expected_keep": False,
            },
        ]

        view = ParkingSessionListView()
        for case in test_cases:
            with self.subTest(case=case["name"]):
                filtered_sessions = view.filter_sessions_on_next_24_hours(
                    [case["session"]]
                )
                expected_length = 1 if case["expected_keep"] else 0
                self.assertEqual(len(filtered_sessions), expected_length)


class TestParkingSessionDetailView(BaseSSPTestCase):
    def setUp(self):
        super().setUp()
        self.parking_session_id = 10010
        self.url = reverse(
            "parking-session-detail",
            kwargs={"parking_session_id": self.parking_session_id},
        )
        self.test_response = parking_session_list.MOCK_RESPONSE

    def test_returns_one_session_with_list_fields_and_upstream_filter(self):
        upstream = respx.post(ParkingSessionDetailView.ssp_endpoint).mock(
            return_value=httpx.Response(200, json=self.test_response)
        )
        respx.post(ParkingSessionListView.ssp_endpoint).mock(
            return_value=httpx.Response(200, json=self.test_response)
        )

        detail_response = self.client.get(self.url, headers=self.api_headers)
        list_response = self.client.get(
            reverse("parking-sessions"), headers=self.api_headers
        )

        self.assertEqual(detail_response.status_code, 200)
        self.assertIsInstance(detail_response.data, dict)
        self.assertEqual(detail_response.data, list_response.data["result"][0])
        self.assertEqual(upstream.call_count, 2)
        self.assertEqual(
            upstream.calls[0].request.url.params["filters[parking_session_id]"],
            str(self.parking_session_id),
        )
        self.assertNotIn(
            "filters[parking_session_id]",
            upstream.calls[1].request.url.params,
        )
        self.assertNotIn("filters[parking_session_id]", self.url)

    def test_unknown_session_returns_not_found(self):
        response_body = {**self.test_response, "data": []}
        upstream = respx.post(ParkingSessionDetailView.ssp_endpoint).mock(
            return_value=httpx.Response(200, json=response_body)
        )

        response = self.client.get(self.url, headers=self.api_headers)

        self.assertEqual(response.status_code, 404)
        self.assertEqual(upstream.call_count, 1)

    def test_invalid_id_returns_bad_request_without_calling_ssp(self):
        upstream = respx.post(ParkingSessionDetailView.ssp_endpoint).mock(
            return_value=httpx.Response(200, json=self.test_response)
        )
        url = reverse("parking-session-detail", kwargs={"parking_session_id": "abc"})

        response = self.client.get(url, headers=self.api_headers)

        self.assertEqual(response.status_code, 400)
        self.assertEqual(upstream.call_count, 0)

    def test_upstream_not_found_returns_not_found(self):
        upstream = respx.post(ParkingSessionDetailView.ssp_endpoint).mock(
            return_value=httpx.Response(404, json={"message": "Not found"})
        )

        response = self.client.get(self.url, headers=self.api_headers)

        self.assertEqual(response.status_code, 404)
        self.assertEqual(upstream.call_count, 1)

    def test_visitor_role_is_allowed(self):
        upstream = respx.post(ParkingSessionDetailView.ssp_endpoint).mock(
            return_value=httpx.Response(200, json=self.test_response)
        )
        headers = {
            **self.api_headers,
            "SSP-Access-Token": self.test_visitor_token,
        }

        response = self.client.get(self.url, headers=headers)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(upstream.call_count, 1)

    def test_missing_role_is_rejected(self):
        upstream = respx.post(ParkingSessionDetailView.ssp_endpoint).mock(
            return_value=httpx.Response(200, json=self.test_response)
        )
        headers = {
            **self.api_headers,
            "SSP-Access-Token": jwt.encode(
                {"roles": []},
                "parking-tests-secret-key-long-enough",
                algorithm="HS256",
            ),
        }

        response = self.client.get(self.url, headers=headers)

        self.assertEqual(response.status_code, 401)
        self.assertEqual(upstream.call_count, 0)


class TestParkingSessionVisitorListView(BaseSSPTestCase):
    def setUp(self):
        super().setUp()
        self.url = reverse("parking-visitor-sessions")
        self.payload = {
            "page": 1,
            "row_per_page": 10,
            "sort": "parking_session_id:desc",
        }
        self.test_response = parking_session_list.MOCK_RESPONSE

    def test_successful(self):
        resp = respx.post(ParkingSessionVisitorListView.ssp_endpoint).mock(
            return_value=httpx.Response(200, json=self.test_response)
        )

        response = self.client.get(self.url, headers=self.api_headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(resp.call_count, 1)

    def test_successful_with_params(self):
        resp = respx.post(ParkingSessionVisitorListView.ssp_endpoint).mock(
            return_value=httpx.Response(200, json=self.test_response)
        )

        response = self.client.get(self.url, self.payload, headers=self.api_headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(resp.call_count, 1)


class TestParkingSessionStartUpdateDeleteView(BaseSSPTestCase):
    def setUp(self):
        super().setUp()
        self.url = reverse("parking-session-start-update-delete")
        self.start_payload = {
            "parking_session": {
                "vehicle_id": "AB124C",
                "start_date_time": datetime.now().isoformat(),
                "end_date_time": datetime.now().isoformat(),
                "report_code": "1004",
                "payment_zone_id": "100000000",
            }
        }
        self.patch_payload = {
            "ps_right_id": "10000",
            "end_date_time": datetime.now().isoformat(),
        }
        self.start_response_user = parking_session_start.MOCK_RESPONSE_USER
        self.start_response_visitor = parking_session_start.MOCK_RESPONSE_VISITOR
        self.patch_response = parking_session_edit.MOCK_RESPONSE
        self.api_headers = {**self.api_headers, "DeviceId": "test-device-id"}
        self.test_visitor_token = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpYXQiOjE3NjEwMzkxNTYsImV4cCI6MTc2MTA0Mjc1Niwicm9sZXMiOlsiUk9MRV9WSVNJVE9SX1NTUCJdLCJsb2dpbl9tZXRob2QiOiJsb2dpbl9mb3JtX3NzcCIsInVzZXJuYW1lIjoiYmxhIiwibG9jYWxlIjoibmwtTkwiLCJjbGllbnRfcHJvZHVjdF9pZCI6MTB9.jQNCTjqM0c9AgRPp-kgmvjjmrU-D2kwlcBSBBAgShPg%AMSTERDAMAPP%eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpYXQiOjE3NjEwMzkxNTYsImV4cCI6MTc2MTA0Mjc1Niwicm9sZXMiOlsiUk9MRV9WSVNJVE9SX1NTUCJdLCJsb2dpbl9tZXRob2QiOiJsb2dpbl9mb3JtX3NzcCIsInVzZXJuYW1lIjoiYmxhIiwibG9jYWxlIjoibmwtTkwiLCJjbGllbnRfcHJvZHVjdF9pZCI6MTB9.jQNCTjqM0c9AgRPp-kgmvjjmrU-D2kwlcBSBBAgShPg"
        self.test_no_role_token = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpYXQiOjE3NjEwMzkxNTYsImV4cCI6MTc2MTA0Mjc1NiwibG9naW5fbWV0aG9kIjoibG9naW5fZm9ybV9zc3AiLCJ1c2VybmFtZSI6ImJsYSIsImxvY2FsZSI6Im5sLU5MIiwiY2xpZW50X3Byb2R1Y3RfaWQiOjEwfQ.ESkkJTBjC6avkLsfibvdTExa8mrGLKDiYxR9JVt6RS4%AMSTERDAMAPP%eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpYXQiOjE3NjEwMzkxNTYsImV4cCI6MTc2MTA0Mjc1NiwibG9naW5fbWV0aG9kIjoibG9naW5fZm9ybV9zc3AiLCJ1c2VybmFtZSI6ImJsYSIsImxvY2FsZSI6Im5sLU5MIiwiY2xpZW50X3Byb2R1Y3RfaWQiOjEwfQ.ESkkJTBjC6avkLsfibvdTExa8mrGLKDiYxR9JVt6RS4"

    def test_successful_start_user(self):
        self.start_session(
            payload=self.start_payload,
            api_headers=self.api_headers,
            status_code=200,
            resp_count=1,
        )

    def test_metric_incremented_on_start(self):
        with patch(
            "bridge.parking.views.session_views.parking_sessions_started_counter.add"
        ) as mock_counter_add:
            self.start_session(
                payload=self.start_payload,
                api_headers=self.api_headers,
                status_code=200,
                resp_count=1,
            )

        mock_counter_add.assert_called_once_with(1)

    def test_successful_start_parking_machine(self):
        payload = self.start_payload.copy()
        payload["parking_session"]["parking_machine"] = "12345"
        payload["parking_session"].pop("payment_zone_id")
        self.start_session(
            payload=payload, api_headers=self.api_headers, status_code=200, resp_count=1
        )

    def test_fail_start_both_zone_and_machine(self):
        payload = self.start_payload.copy()
        payload["parking_session"]["parking_machine"] = "12345"

        with patch(
            "bridge.parking.views.session_views.parking_sessions_started_counter.add"
        ) as mock_counter_add:
            self.start_session(
                payload=payload,
                api_headers=self.api_headers,
                status_code=400,
                resp_count=0,
            )

        mock_counter_add.assert_not_called()

    def test_successful_start_visitor(self):
        api_headers = self.api_headers.copy()
        api_headers["SSP-Access-Token"] = self.test_visitor_token
        payload = self.start_payload.copy()
        self.start_session(
            payload=payload,
            api_headers=api_headers,
            status_code=200,
            resp_count=1,
            is_visitor=True,
        )

    def test_error_start_no_role(self):
        api_headers = self.api_headers.copy()
        api_headers["SSP-Access-Token"] = self.test_no_role_token
        payload = self.start_payload.copy()
        self.start_session(
            payload=payload, api_headers=api_headers, status_code=401, resp_count=0
        )

    def start_session(
        self, payload, api_headers, status_code, resp_count, is_visitor=False
    ):
        if is_visitor:
            resp = respx.post(SSPEndpointExternal.PARKING_SESSION_START.value).mock(
                return_value=httpx.Response(200, json=self.start_response_visitor)
            )
        else:
            resp = respx.post(SSPEndpointExternal.PARKING_SESSION_START.value).mock(
                return_value=httpx.Response(200, json=self.start_response_user)
            )
        response = self.client.post(
            self.url, data=payload, format="json", headers=api_headers
        )
        self.assertEqual(response.status_code, status_code)
        self.assertEqual(resp.call_count, resp_count)
        if status_code == 200:
            received_payload = resp.calls[0].request.content
            received_payload = json.loads(received_payload)["data"]
            expected_started_at = datetime.fromisoformat(
                payload["parking_session"]["start_date_time"]
            )
            self.assertLess(
                datetime.fromisoformat(received_payload["started_at"].split("+")[0]),
                expected_started_at,
            )
            expected_started_utc = expected_started_at.astimezone(timezone.utc)
            self.assertEqual(
                datetime.fromisoformat(received_payload["started_at"]),
                expected_started_utc,
            )

    @freeze_time("2025-07-24T11:30:00.000Z")
    def test_exception_start_time_in_past_within_limits(self):
        payload = self.start_payload.copy()
        payload["start_date_time"] = "2025-07-24T11:29:00.000Z"
        self.start_session(
            payload=self.start_payload,
            api_headers=self.api_headers,
            status_code=200,
            resp_count=1,
        )

    @freeze_time("2025-07-24T11:30:00.000Z")
    def test_exception_start_time_in_past_outside_limits(self):
        payload = self.start_payload.copy()
        payload["start_date_time"] = "2025-07-24T11:05:00.000Z"
        self.start_session(
            payload=self.start_payload,
            api_headers=self.api_headers,
            status_code=200,
            resp_count=1,
        )

    def test_successful_patch(self):
        url_template = SSPEndpointExternal.PARKING_SESSION_EDIT.value
        url = URITemplate(url_template).expand(session_id=10000)
        resp = respx.patch(url).mock(
            return_value=httpx.Response(200, json=self.patch_response)
        )

        response = self.client.patch(
            self.url,
            data={"parking_session": self.patch_payload},
            format="json",
            headers=self.api_headers,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(resp.call_count, 1)

    def test_successful_delete(self):
        url_template = SSPEndpointExternal.PARKING_SESSION_EDIT.value
        url = URITemplate(url_template).expand(session_id=10000)
        resp = respx.patch(url).mock(
            return_value=httpx.Response(200, json=self.patch_response)
        )
        response = self.client.delete(
            self.url, query_params=self.patch_payload, headers=self.api_headers
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(resp.call_count, 1)


class TestParkingSessionReceiptView(BaseSSPTestCase):
    def setUp(self):
        super().setUp()
        self.url = reverse("parking-session-receipt")
        self.payload = {
            "report_code": 10001,
            "start_date_time": datetime.now().isoformat(),
            "end_date_time": datetime.now().isoformat(),
        }
        self.mock_response = cost_calculator.MOCK_RESPONSE

    def test_successful_payment_zone(self):
        resp = respx.post(ParkingSessionReceiptView.ssp_endpoint).mock(
            return_value=httpx.Response(200, json=self.mock_response)
        )
        payload = self.payload.copy()
        payload["payment_zone_id"] = 37

        response = self.client.get(
            self.url, query_params=payload, headers=self.api_headers
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(resp.call_count, 1)
        self.assertIn("calculated_time", response.json())

    def test_successful_parking_machine(self):
        resp = respx.post(ParkingSessionReceiptView.ssp_endpoint).mock(
            return_value=httpx.Response(200, json=self.mock_response)
        )
        payload = self.payload.copy()
        payload["parking_machine"] = 1037

        response = self.client.get(
            self.url, query_params=payload, headers=self.api_headers
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(resp.call_count, 1)

    def test_exception_both(self):
        respx.post(ParkingSessionReceiptView.ssp_endpoint).mock(
            return_value=httpx.Response(200, json=self.mock_response)
        )
        payload = self.payload.copy()
        payload["payment_zone_id"] = 37
        payload["parking_machine"] = 1037

        response = self.client.get(
            self.url, query_params=payload, headers=self.api_headers
        )
        self.assertEqual(response.status_code, 400)
