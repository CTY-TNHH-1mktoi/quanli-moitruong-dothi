"""Oversized relative times need clarification, without SQL/HTTP/model calls."""

from datetime import datetime, timedelta
import json
import unittest
from unittest.mock import patch

import app as backend
import chat_air_data as air
import chatbot


class RelativeTimeLimitTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 9, 10, 30, tzinfo=air.VN_TIME)
        self.enterContext(patch.object(air, "local_now", return_value=self.now))
        self.enterContext(patch.object(backend, "environment_cache", {}))
        self.enterContext(patch.object(backend, "last_result", None))
        self.enterContext(patch.object(backend, "get_conn", side_effect=AssertionError("No SQL")))
        self.enterContext(patch.object(backend.location_store, "ensure_schema", side_effect=AssertionError("No schema")))
        self.enterContext(patch.object(air.requests, "get", side_effect=AssertionError("No HTTP")))
        self.enterContext(patch.object(chatbot, "_load_runtime", side_effect=AssertionError("No model")))

    def test_oversized_amount_is_rejected_before_integer_conversion(self):
        for unit in ("giờ", "phút", "ngày"):
            with self.subTest(unit=unit):
                self.assertIsNone(air.forecast_window("AQI " + "9" * 4500 + " " + unit + " nữa?"))

    def test_leading_zeroes_preserve_the_value_and_existing_limit(self):
        for amount in ("2", "0" * 4500 + "2", "hai"):
            with self.subTest(amount=amount[:20]):
                target = self.now.replace(minute=0) + timedelta(hours=2)
                self.assertEqual(air.forecast_window(f"AQI {amount} giờ nữa?"),
                                 (target, target + timedelta(hours=1)))
        self.assertIsNone(air.forecast_window("AQI 1001 ngày nữa?"))

    def test_json_and_sse_ask_for_a_supported_time_without_fetching(self):
        client = backend.app.test_client()
        for topic in ("AQI", "Nhiệt độ"):
            with self.subTest(topic=topic):
                body = {"message": topic + " " + "9" * 4500 + " giờ nữa?", "location": "hanoi"}
                complete = client.post("/api/chat", json=body)
                streamed = client.post("/api/chat", json={**body, "stream": True}, buffered=True)
                self.assertEqual(complete.status_code, 200)
                self.assertEqual(streamed.status_code, 200)
                self.assertIn("5 ngày tới", complete.get_json()["reply"])
                events = [json.loads(line[6:]) for line in streamed.get_data(as_text=True).splitlines()
                          if line.startswith("data: ")]
                self.assertEqual(events[-1], {"type": "done", **complete.get_json()})


if __name__ == "__main__":
    unittest.main()
