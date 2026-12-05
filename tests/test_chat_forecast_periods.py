"""Keep the requested day and part of day through conversational follow-ups."""

from datetime import datetime, timedelta, timezone
import json
import unittest
from unittest.mock import patch

import app as backend
import chat_air_data as air
import chatbot
from chat_scope import future_period, is_time_followup, strip_time_references
from location_catalog import get_location


class ForecastPeriodTests(unittest.TestCase):
    now = datetime(2026, 12, 5, 23, 30, tzinfo=air.VN_TIME)

    def data(self):
        start = self.now.replace(hour=0, minute=0)
        times = [start + timedelta(hours=i) for i in range(72)]
        return {"hourly": {
            "time": [stamp.isoformat() for stamp in times],
            "us_aqi": [60 if 5 <= stamp.hour < 12 else 300 for stamp in times],
            "temperature_2m": [-2 if 5 <= stamp.hour < 12 else 99 for stamp in times],
            "relative_humidity_2m": [50] * 72,
        }}

    def test_day_after_tomorrow_preserves_each_requested_part_of_day(self):
        for part, first, last in (("sáng", 5, 12), ("trưa", 11, 14), ("chiều", 12, 18),
                                  ("tối", 18, 24), ("đêm", 20, 24)):
            for message in (f"{part} ngày kia AQI thế nào?", f"ngày kia vào buổi {part} AQI thế nào?"):
                with self.subTest(message=message):
                    start, end = air.forecast_window(message, self.now)
                    self.assertEqual(start, self.now.replace(day=7, hour=first, minute=0))
                    self.assertEqual(end - start, timedelta(hours=last - first))

    def test_utc_clock_and_unaccented_text_still_resolve_vietnam_dates(self):
        start, end = air.forecast_window("Ngay kia buoi sang AQI?", self.now.astimezone(timezone.utc))
        self.assertEqual((start.day, start.hour, end.hour), (7, 5, 12))
        start, end = air.forecast_window("Sáng ngày mai AQI?", self.now)
        self.assertEqual((start.day, start.hour, end.hour), (6, 5, 12))

    def test_explicit_clock_takes_precedence_over_broad_period(self):
        start, end = air.forecast_window("Sáng ngày kia lúc 9h30 AQI?", self.now)
        self.assertEqual((start.day, start.hour, end.hour), (7, 9, 10))

    def test_time_only_reply_and_time_replacement_include_the_whole_period(self):
        for message in ("Sáng ngày kia", "Ngày kia buổi sáng", "Buổi sáng ngày kia"):
            with self.subTest(message=message):
                self.assertTrue(is_time_followup(message))
                self.assertEqual(strip_time_references(message), "")
                self.assertIn("sáng", future_period(message))
        self.assertEqual(future_period("Ngày kia vào buổi tối"), "ngày kia vào buổi tối")
        history = [{"role": "user", "content": "AQI sáng ngày kia thế nào?"},
                   {"role": "assistant", "content": "Đang xem dự báo."}]
        resolved = chatbot._dialogue_question("Còn bây giờ?", history)
        self.assertIsNone(future_period(resolved))
        self.assertNotIn("sang", resolved)

    def test_pronoun_after_day_is_not_mistaken_for_evening(self):
        start, end = air.forecast_window("Ngày mai tôi muốn xem AQI", self.now)
        self.assertEqual((start.day, start.hour, end - start), (6, 0, timedelta(days=1)))

    def test_air_followup_uses_only_requested_morning_after_thanks(self):
        history = [{"role": "user", "content": "AQI Đà Nẵng hiện tại thế nào?"},
                   {"role": "assistant", "content": "US AQI 999."},
                   {"role": "user", "content": "Cảm ơn"},
                   {"role": "assistant", "content": "Không có gì."}]
        with patch.object(air, "local_now", return_value=self.now), \
                patch.object(chatbot, "get_air_data", return_value=self.data()) as fetch, \
                patch.object(chatbot, "_load_runtime", side_effect=AssertionError("No model")):
            reply = chatbot.generate_reply("Sáng ngày kia", history, {"DiaDiem": get_location("hanoi")})["reply"]
        for expected in ("Đà Nẵng", "07/12", "05:00–11:00", "US AQI khoảng 60"):
            self.assertIn(expected, reply)
        self.assertNotIn("300", reply)
        self.assertNotIn("999", reply)
        self.assertEqual(fetch.call_args.args[0]["MaDiaDiem"], "danang")

    def test_weather_json_and_stream_use_only_the_requested_period_without_sql_or_model(self):
        body = {"message": "Nhiệt độ ngày kia buổi sáng thế nào?", "location": "hanoi"}
        with patch.object(air, "local_now", return_value=self.now), \
                patch.object(chatbot, "get_weather_data", return_value=self.data()), \
                patch.object(chatbot, "_load_runtime", side_effect=AssertionError("No model")), \
                patch.object(backend, "query", side_effect=AssertionError("No SQL")):
            client = backend.app.test_client()
            complete = client.post("/api/chat", json=body)
            streamed = client.post("/api/chat", json={**body, "stream": True}, buffered=True)
        self.assertEqual(complete.status_code, 200)
        self.assertEqual(streamed.status_code, 200)
        reply = complete.get_json()["reply"]
        for expected in ("07/12", "05:00–12:00", "-2 °C"):
            self.assertIn(expected, reply)
        self.assertNotIn("99", reply)
        events = [json.loads(line[6:]) for line in streamed.get_data(as_text=True).splitlines()
                  if line.startswith("data: ")]
        self.assertEqual(events[-1], {"type": "done", **complete.get_json()})


if __name__ == "__main__":
    unittest.main()
