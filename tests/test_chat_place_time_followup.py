"""A short follow-up may change both the place and requested time."""
from datetime import datetime, timedelta
import json
import unittest
from unittest.mock import patch

import app as backend
import chat_air_data as air
import chatbot
from chat_time_context import explicit_clock
from location_catalog import get_location, named_location


class PlaceTimeFollowupTests(unittest.TestCase):
    now = datetime(2026, 12, 10, 10, 30, tzinfo=air.VN_TIME)

    @staticmethod
    def history(question):
        return [{"role": "user", "content": question},
                {"role": "assistant", "content": "Số cũ 999."}]

    def test_new_place_and_day_replace_old_date_but_keep_clock(self):
        history = self.history("Nhiệt độ Hà Nội ngày kia lúc 19h thế nào?")
        resolved = chatbot._dialogue_question("Còn Đà Nẵng ngày mai?", history)
        self.assertEqual(named_location(resolved)["MaDiaDiem"], "danang")
        self.assertNotIn("ngay kia", chatbot._plain_question(resolved))
        self.assertEqual(explicit_clock(resolved), (19, 0))
        self.assertEqual(air.forecast_window(resolved, self.now)[0].day, 11)

    def test_explicit_new_period_replaces_old_clock(self):
        history = self.history("Nhiệt độ Hà Nội ngày kia lúc 19h thế nào?")
        resolved = chatbot._dialogue_question("Còn Đà Nẵng sáng mai?", history)
        self.assertIsNone(explicit_clock(resolved))
        start, end = air.forecast_window(resolved, self.now)
        self.assertEqual((start.day, start.hour, end.hour), (11, 5, 12))

    def test_next_weekend_is_not_an_evening_qualifier(self):
        history = self.history("AQI Hà Nội ngày mai lúc 8h thế nào?")
        resolved = chatbot._dialogue_question("Còn Đà Nẵng cuối tuần tới?", history)
        self.assertEqual(explicit_clock(resolved), (8, 0))
        start, end = air.forecast_window(resolved, self.now)
        self.assertEqual((start.day, start.hour, end.hour), (12, 8, 9))

    def test_new_clock_keeps_day_and_now_clears_old_date_and_clock(self):
        history = self.history("AQI Hà Nội ngày mai lúc 8h thế nào?")
        resolved = chatbot._dialogue_question("Còn Đà Nẵng lúc 7 giờ tối?", history)
        self.assertEqual(named_location(resolved)["MaDiaDiem"], "danang")
        self.assertEqual(explicit_clock(resolved), (19, 0))
        self.assertIn("mai", chatbot._plain_question(resolved))
        resolved = chatbot._dialogue_question("Còn Đà Nẵng bây giờ?", history)
        self.assertEqual(named_location(resolved)["MaDiaDiem"], "danang")
        self.assertIsNone(chatbot.future_period(resolved))
        self.assertIsNone(explicit_clock(resolved))

    def test_unrelated_request_cannot_inherit_a_weather_topic(self):
        history = self.history("Nhiệt độ Hà Nội ngày mai?")
        message = "Đà Nẵng mai nên mua Bitcoin không?"
        self.assertEqual(chatbot._dialogue_question(message, history), message)

    def test_json_and_sse_fetch_only_new_place_and_morning(self):
        start = self.now.replace(hour=0, minute=0)
        data = {"hourly": {
            "time": [(start + timedelta(hours=i)).isoformat() for i in range(72)],
            "temperature_2m": [-2 if 29 <= i < 36 else 99 for i in range(72)]}}
        body = {"message": "Còn Đà Nẵng sáng mai?", "location": "hanoi",
                "history": self.history("Nhiệt độ Hà Nội ngày kia thế nào?")}
        with patch.object(air, "local_now", return_value=self.now), \
                patch.object(chatbot, "get_weather_data", return_value=data) as fetch, \
                patch.object(backend, "get_conn", side_effect=AssertionError("No SQL")), \
                patch.object(chatbot, "_load_runtime", side_effect=AssertionError("No model")):
            client = backend.app.test_client()
            complete = client.post("/api/chat", json=body)
            streamed = client.post("/api/chat", json={**body, "stream": True}, buffered=True)
        self.assertEqual(complete.status_code, 200)
        self.assertEqual(streamed.status_code, 200)
        reply = complete.get_json()["reply"]
        for text in ("Đà Nẵng", "11/12", "05:00–12:00", "-2 °C"):
            self.assertIn(text, reply)
        self.assertNotIn("999", reply)
        self.assertNotIn("99 °C", reply)
        self.assertEqual(fetch.call_args.args[0]["MaDiaDiem"], "danang")
        events = [json.loads(line[6:]) for line in streamed.get_data(as_text=True).splitlines()
                  if line.startswith("data: ")]
        self.assertEqual(events[-1], {"type": "done", **complete.get_json()})

    def test_json_and_sse_change_to_today_at_the_same_hour_in_the_new_place(self):
        start = self.now.replace(hour=0, minute=0)
        temperatures = [99] * 48
        temperatures[19] = 24
        data = {"hourly": {
            "time": [(start + timedelta(hours=i)).isoformat() for i in range(48)],
            "temperature_2m": temperatures}}
        body = {"message": "Còn Đà Nẵng hôm nay?", "location": "hanoi",
                "history": self.history("Nhiệt độ Hà Nội ngày mai lúc 19h thế nào?")}

        with patch.object(air, "local_now", return_value=self.now), \
                patch.object(chatbot, "get_weather_data", return_value=data) as fetch, \
                patch.object(backend, "environment_cache", {}), \
                patch.object(backend, "last_result", None), \
                patch.object(backend.location_store, "ensure_schema", side_effect=AssertionError("No SQL")), \
                patch.object(air.requests, "get", side_effect=AssertionError("No HTTP")), \
                patch.object(chatbot, "_load_runtime", side_effect=AssertionError("No model")):
            client = backend.app.test_client()
            complete = client.post("/api/chat", json=body)
            streamed = client.post("/api/chat", json={**body, "stream": True}, buffered=True)

        self.assertEqual(complete.status_code, 200)
        self.assertEqual(streamed.status_code, 200)
        result = complete.get_json()
        for value in ("Đà Nẵng", "hôm nay", "10/12", "19:00–20:00", "24 °C"):
            self.assertIn(value, result["reply"])
        for value in ("Hà Nội", "11/12", "99 °C", "999"):
            self.assertNotIn(value, result["reply"])
        self.assertEqual([call.args[0]["MaDiaDiem"] for call in fetch.call_args_list], ["danang", "danang"])
        events = [json.loads(line[6:]) for line in streamed.get_data(as_text=True).splitlines()
                  if line.startswith("data: ")]
        self.assertEqual(events[-1], {"type": "done", **result})


if __name__ == "__main__":
    unittest.main()
