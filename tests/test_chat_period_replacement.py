"""A new part of day replaces an inherited hour across all follow-up paths."""
from copy import deepcopy
from datetime import datetime, timedelta
import json
import unittest
from unittest.mock import patch

import app as backend
import chat_air_data as air
import chatbot
from chat_clarification import clarification_reply
from chat_time_context import explicit_clock
from location_catalog import get_location


class PeriodReplacementTests(unittest.TestCase):
    now = datetime(2026, 12, 11, 10, 30, tzinfo=air.VN_TIME)

    @staticmethod
    def pair(question, answer="Câu trả lời cũ: 999."):
        return [{"role": "user", "content": question}, {"role": "assistant", "content": answer}]

    def setUp(self):
        start = self.now.replace(hour=0, minute=0)
        stamps = [start + timedelta(hours=i) for i in range(72)]
        self.data = {"hourly": {
            "time": [stamp.isoformat() for stamp in stamps],
            "us_aqi": [42 if 5 <= stamp.hour < 12 else 175 for stamp in stamps],
            "temperature_2m": [20 if 5 <= stamp.hour < 12 else 35 for stamp in stamps],
            "relative_humidity_2m": [50 if 5 <= stamp.hour < 12 else 80 for stamp in stamps]}}
        self.snapshot = {"DiaDiem": get_location("hanoi"), "DuLieu": {"US_AQI": 999}}
        self.enterContext(patch.object(air, "local_now", return_value=self.now))
        self.enterContext(patch.object(chatbot, "get_air_data", return_value=self.data))
        self.enterContext(patch.object(chatbot, "get_weather_data", return_value=self.data))
        self.enterContext(patch.object(backend, "get_conn", side_effect=AssertionError("No SQL")))
        self.enterContext(patch.object(air.requests, "get", side_effect=AssertionError("No HTTP")))
        self.enterContext(patch.object(chatbot, "_load_runtime", side_effect=AssertionError("No model")))

    def test_time_only_followup_replaces_old_clock_for_each_part_of_day(self):
        history = self.pair("AQI Đà Nẵng ngày mai lúc 19h thế nào?")
        original = deepcopy(history)
        for part, first, last in (("sáng", 5, 12), ("trưa", 11, 14), ("chiều", 12, 18),
                                  ("tối", 18, 24), ("đêm", 20, 24)):
            with self.subTest(part=part):
                resolved = chatbot._dialogue_question(f"Còn {part} mai?", history)
                self.assertIsNone(explicit_clock(resolved))
                start, end = air.forecast_window(resolved, self.now)
                self.assertEqual((start.hour, end - start), (first, timedelta(hours=last-first)))
        self.assertEqual(history, original)

    def test_reading_change_replaces_clock_and_keeps_city_and_new_field(self):
        history = self.pair("Nhiệt độ Đà Nẵng ngày mai lúc 19h thế nào?")
        reply = chatbot.generate_reply("Còn độ ẩm sáng mai?", history, self.snapshot)["reply"]
        for text in ("Đà Nẵng", "05:00–12:00", "50%"):
            self.assertIn(text, reply)
        for text in ("19:00", "80%", "35 °C", "999"):
            self.assertNotIn(text, reply)

    def test_date_only_followup_keeps_clock_and_new_explicit_clock_wins(self):
        history = self.pair("AQI Đà Nẵng ngày mai lúc 19h thế nào?")
        self.assertEqual(explicit_clock(chatbot._dialogue_question("Còn ngày kia?", history)), (19, 0))
        self.assertEqual(explicit_clock(chatbot._dialogue_question("Còn sáng mai lúc 9h?", history)), (9, 0))
        self.assertEqual(explicit_clock(chatbot._dialogue_question("Cuối tuần tới?", history)), (19, 0))

    def test_clarification_drops_old_clock_before_topic_choice(self):
        history = self.pair("Thời tiết và AQI Đà Nẵng ngày mai lúc 19h thế nào?")
        prompt = clarification_reply("Còn sáng mai?", history)
        self.assertIn("sáng mai", prompt)
        self.assertNotIn("19:00", prompt)
        history += self.pair("Còn sáng mai?", prompt)
        reply = chatbot.generate_reply("cả hai", history, self.snapshot)["reply"]
        for text in ("Đà Nẵng", "20 °C", "50%", "US AQI khoảng 42"):
            self.assertIn(text, reply)
        self.assertNotIn("175", reply)

    def test_json_and_sse_use_new_morning_without_saved_current_or_old_reply(self):
        body = {"message": "Còn sáng mai?", "location": "hanoi", "history": self.pair(
            "AQI Đà Nẵng ngày mai lúc 19h thế nào?")}
        client = backend.app.test_client()
        complete = client.post("/api/chat", json=body)
        streamed = client.post("/api/chat", json={**body, "stream": True}, buffered=True)
        self.assertEqual(complete.status_code, 200)
        self.assertEqual(streamed.status_code, 200)
        reply = complete.get_json()["reply"]
        for text in ("Đà Nẵng", "12/12", "05:00–11:00", "US AQI khoảng 42"):
            self.assertIn(text, reply)
        for text in ("19:00", "175", "999"):
            self.assertNotIn(text, reply)
        events = [json.loads(line[6:]) for line in streamed.get_data(as_text=True).splitlines()
                  if line.startswith("data: ")]
        self.assertEqual(events[-1], {"type": "done", **complete.get_json()})


if __name__ == "__main__":
    unittest.main()
