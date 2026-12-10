"""Vietnamese clock qualifiers select the provider's correct hourly value."""
from datetime import datetime, timedelta
import json
import unicodedata
import unittest
from unittest.mock import patch

import app as backend
import chat_air_data as air
import chatbot
from chat_time_context import explicit_clock, without_clock


class ClockPeriodTests(unittest.TestCase):
    now = datetime(2026, 12, 10, 10, 30, tzinfo=air.VN_TIME)

    def test_twelve_hour_qualifiers_preserve_minutes(self):
        for text, expected in (("7 giờ tối", (19, 0)), ("7h30 buổi tối", (19, 30)),
                               ("3:15 chiều", (15, 15)), ("12 giờ đêm", (0, 0)),
                               ("12h sáng", (0, 0)), ("12 giờ trưa", (12, 0)),
                               ("7 giờ sáng", (7, 0)), ("19h tối", (19, 0)),
                               ("1 giờ đêm", (1, 0)), ("11 giờ đêm", (23, 0)),
                               ("19:30", (19, 30)), ("7h", (7, 0))):
            with self.subTest(text=text):
                self.assertEqual(explicit_clock(text), expected)
        self.assertIsNone(explicit_clock("2 giờ nữa"))
        self.assertIsNone(explicit_clock("AQI 75, độ ẩm 60%"))

    def test_clock_removal_includes_its_qualifier(self):
        remaining = without_clock("AQI mai lúc 7 giờ tối")
        self.assertIn("mai", remaining)
        self.assertNotIn("7", remaining)
        self.assertNotIn("toi", remaining)

    def test_first_person_pronoun_is_not_evening_and_survives_clock_removal(self):
        for text in ("7 giờ tôi muốn đi bộ", "7 gio tôi muốn đi bộ"):
            with self.subTest(text=text):
                self.assertEqual(explicit_clock(text), (7, 0))
                self.assertIn("toi muon di bo", without_clock(text))
        self.assertEqual(explicit_clock("7 giờ tối tôi muốn đi bộ"), (19, 0))
        self.assertEqual(explicit_clock("7 gio toi"), (19, 0))
        self.assertEqual(explicit_clock(unicodedata.normalize("NFD", "7 giờ tối")), (19, 0))

    def test_json_and_sse_use_evening_forecast_without_current_or_model(self):
        start = self.now.replace(hour=0, minute=0)
        data = {"hourly": {
            "time": [(start + timedelta(hours=i)).isoformat() for i in range(48)],
            "us_aqi": [175 if i % 24 == 19 else 42 for i in range(48)]}}
        body = {"message": "AQI mai lúc 7 giờ tối bao nhiêu?", "location": "hanoi"}
        with patch.object(air, "local_now", return_value=self.now), \
                patch.object(chatbot, "get_air_data", return_value=data), \
                patch.object(backend, "get_conn", side_effect=AssertionError("No SQL")), \
                patch.object(chatbot, "_load_runtime", side_effect=AssertionError("No model")):
            client = backend.app.test_client()
            complete = client.post("/api/chat", json=body)
            streamed = client.post("/api/chat", json={**body, "stream": True}, buffered=True)
        self.assertEqual(complete.status_code, 200)
        self.assertEqual(streamed.status_code, 200)
        reply = complete.get_json()["reply"]
        self.assertIn("19:00–20:00", reply)
        self.assertIn("175", reply)
        self.assertNotIn("42", reply)
        events = [json.loads(line[6:]) for line in streamed.get_data(as_text=True).splitlines()
                  if line.startswith("data: ")]
        self.assertEqual(events[-1], {"type": "done", **complete.get_json()})


if __name__ == "__main__":
    unittest.main()
