"""PM forecasts use source concentrations, not US AQI or today's readings."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
import json
import unittest
from unittest.mock import patch

import app as backend
import chat_air_data as air
import chatbot
from location_catalog import get_location


class PMForecastTests(unittest.TestCase):
    now = datetime(2026, 12, 7, 10, 30, tzinfo=air.VN_TIME)

    def setUp(self):
        start = self.now.replace(hour=0, minute=0) + timedelta(days=1)
        self.window = (start, start + timedelta(days=1))
        self.data = {"hourly": {"time": [(start + timedelta(hours=i)).isoformat() for i in range(24)],
                                "us_aqi": [175] * 24, "pm2_5": [0] * 12 + [12.5] * 12,
                                "pm10": [30] * 24}}
        self.snapshot = {"DiaDiem": get_location("hanoi"), "DuLieu": {"PM25": 999, "US_AQI": 42}}
        self.enterContext(patch.object(air, "local_now", return_value=self.now))
        self.fetch = self.enterContext(patch.object(chatbot, "get_air_data", return_value=self.data))
        self.enterContext(patch.object(chatbot, "_load_runtime", side_effect=AssertionError("No model")))

    def reply(self, message, history=()):
        original = deepcopy(self.data)
        reply = chatbot.generate_reply(message, history, self.snapshot)["reply"]
        self.assertEqual(self.data, original)
        return reply

    def test_pm25_and_pm10_questions_only_report_the_requested_concentration(self):
        for message, expected, absent in (("PM2.5 mai bao nhiêu?", "PM2.5 khoảng 0–12.5 µg/m³", "PM10"),
                                          ("Mai bụi mịn thế nào?", "PM2.5 khoảng 0–12.5 µg/m³", "PM10"),
                                          ("PM10 mai bao nhiêu?", "PM10 khoảng 30 µg/m³", "PM2.5")):
            with self.subTest(message=message):
                reply = self.reply(message)
                self.assertIn(expected, reply)
                for value in (absent, "US AQI", "175", "999", "42", "mức Xấu"):
                    self.assertNotIn(value, reply)

    def test_both_pm_fields_keep_their_own_ranges_without_aqi(self):
        reply = self.reply("Dự báo PM2.5 và PM10 ngày mai bao nhiêu?")
        self.assertIn("PM2.5 khoảng 0–12.5 µg/m³", reply)
        self.assertIn("PM10 khoảng 30 µg/m³", reply)
        self.assertNotIn("US AQI", reply)

    def test_explicit_aqi_with_pm_keeps_the_index_and_units_separate(self):
        reply = self.reply("AQI và PM2.5 ngày mai bao nhiêu?")
        self.assertIn("US AQI khoảng 175, mức Xấu", reply)
        self.assertIn("PM2.5 khoảng 0–12.5 µg/m³", reply)

    def test_pm_forecast_does_not_require_an_unrequested_aqi_array(self):
        self.data["hourly"]["us_aqi"] = [None] * 24
        self.assertIn("PM10 khoảng 30 µg/m³", self.reply("PM10 mai bao nhiêu?"))

    def test_missing_invalid_or_incomplete_pm_never_falls_back_to_aqi(self):
        for series in (None, [12] * 23, [12] * 25, [None] * 24, [True] * 24,
                       [-1] * 24, [float("nan")] * 24, ["12"] * 24, [10**400] * 24):
            with self.subTest(series=series):
                self.data["hourly"]["pm2_5"] = series
                reply = self.reply("PM2.5 mai bao nhiêu?")
                self.assertIn("chưa lấy được dự báo", reply)
                self.assertNotIn("175", reply)
                self.assertNotIn("999", reply)

    def test_pm_followup_preserves_pollutant_location_and_requested_morning(self):
        history = [{"role": "user", "content": "PM2.5 Đà Nẵng hiện tại bao nhiêu?"},
                   {"role": "assistant", "content": "US AQI 999."}]
        reply = self.reply("Còn sáng mai?", history)
        for expected in ("Đà Nẵng", "05:00–11:00", "PM2.5 khoảng 0 µg/m³"):
            self.assertIn(expected, reply)
        self.assertNotIn("175", reply)
        self.assertEqual(self.fetch.call_args.args[0]["MaDiaDiem"], "danang")

    def test_outdoor_advice_uses_aqi_alongside_pm_and_never_derives_it_from_pm(self):
        reply = self.reply("Mai PM2.5 thế nào, có nên chạy bộ không?")
        self.assertIn("PM2.5 khoảng 0–12.5 µg/m³", reply)
        self.assertIn("US AQI khoảng 175", reply)
        self.assertIn("giảm", reply)
        self.data["hourly"]["us_aqi"] = [None] * 24
        reply = self.reply("Mai PM2.5 thế nào, có nên chạy bộ không?")
        self.assertIn("PM2.5 khoảng 0–12.5 µg/m³", reply)
        self.assertIn("Chưa có đầy đủ dự báo US AQI", reply)
        self.assertIn("chưa đủ dữ liệu để khuyên hoạt động", reply)
        self.assertNotIn("US AQI khoảng", reply)

    def test_pm_forecast_rejects_duplicate_or_missing_hours_in_requested_window(self):
        for stamp in (self.data["hourly"]["time"][1], "not-a-clock"):
            with self.subTest(stamp=stamp):
                data = deepcopy(self.data)
                data["hourly"]["time"][0] = stamp
                self.assertEqual(air.forecast_air(data, self.window, "pm2_5"), [])

    def test_pm_forecast_sorts_utc_samples_without_changing_concentrations(self):
        hourly = self.data["hourly"]
        hourly["time"] = [datetime.fromisoformat(stamp).astimezone(timezone.utc).isoformat()
                          for stamp in reversed(hourly["time"])]
        hourly["pm2_5"].reverse()
        self.assertEqual([value for _, value in air.forecast_air(self.data, self.window, "pm2_5")],
                         [0] * 12 + [12.5] * 12)

    def test_pm_json_and_stream_match_without_sql_or_current_air(self):
        with patch.object(backend, "environment_cache", {}), patch.object(backend, "last_result", None), \
                patch.object(backend.location_store, "ensure_schema", side_effect=AssertionError("No SQL")), \
                patch.object(backend, "get_air_data", side_effect=AssertionError("No current-air fetch")):
            body = {"message": "PM2.5 và PM10 mai bao nhiêu?", "location": "hanoi"}
            client = backend.app.test_client()
            complete = client.post("/api/chat", json=body)
            streamed = client.post("/api/chat", json={**body, "stream": True}, buffered=True)
        self.assertEqual(complete.status_code, 200)
        self.assertEqual(streamed.status_code, 200)
        events = [json.loads(line[6:]) for line in streamed.get_data(as_text=True).splitlines()
                  if line.startswith("data: ")]
        self.assertEqual(events[-1], {"type": "done", **complete.get_json()})
        self.assertIn("PM2.5 khoảng 0–12.5 µg/m³", complete.get_json()["reply"])

    def test_pm_reading_changes_keep_forecast_location_day_and_hour_in_json_and_stream(self):
        self.data["hourly"]["pm10"][18] = 38
        history = [{"role": "user", "content": "AQI Đà Nẵng ngày mai lúc 18h?"},
                   {"role": "assistant", "content": "US AQI 999."}]
        with patch.object(backend, "environment_cache", {}), patch.object(backend, "last_result", None), \
                patch.object(backend.location_store, "ensure_schema", side_effect=AssertionError("No SQL")), \
                patch.object(backend, "get_air_data", side_effect=AssertionError("No current-air fetch")), \
                patch.object(air.requests, "get", side_effect=AssertionError("No HTTP")):
            client = backend.app.test_client()
            for message, expected, excluded in (("Còn PM2.5?", "PM2.5 khoảng 12.5 µg/m³", "PM10"),
                                                ("PM 10 thì sao?", "PM10 khoảng 38 µg/m³", "PM2.5")):
                with self.subTest(message=message):
                    self.assertFalse(chatbot.needs_environment_data(message, history))
                    body = {"message": message, "history": history, "location": "hanoi"}
                    complete = client.post("/api/chat", json=body)
                    streamed = client.post("/api/chat", json={**body, "stream": True}, buffered=True)
                    self.assertEqual(complete.status_code, 200)
                    self.assertEqual(streamed.status_code, 200)
                    result = complete.get_json()
                    for value in ("Đà Nẵng", "08/12", "18:00–19:00", expected):
                        self.assertIn(value, result["reply"])
                    for value in ("Hà Nội", "US AQI", "999", excluded):
                        self.assertNotIn(value, result["reply"])
                    events = [json.loads(line[6:]) for line in streamed.get_data(as_text=True).splitlines()
                              if line.startswith("data: ")]
                    self.assertEqual(events[-1], {"type": "done", **result})
                    history += [{"role": "user", "content": message},
                                {"role": "assistant", "content": result["reply"]}]
        self.assertEqual(self.fetch.call_count, 4)
        self.assertTrue(all(call.args[0]["MaDiaDiem"] == "danang" for call in self.fetch.call_args_list))

    def test_current_pm_followups_request_the_inherited_city_for_dashboard_readings(self):
        cases = [("AQI Đà Nẵng ngày mai lúc 18h?", "Còn PM2.5 bây giờ?"),
                 ("AQI Đà Nẵng hiện tại?", "Còn PM10?")]
        for previous, message in cases:
            with self.subTest(message=message):
                history = [{"role": "user", "content": previous},
                           {"role": "assistant", "content": "US AQI 999."}]
                reply = self.reply(message, history)
                self.assertIn("chọn Đà Nẵng", reply)
                for value in ("Hà Nội", "999", "18:00", "ngày mai"):
                    self.assertNotIn(value, reply)
        self.fetch.assert_not_called()

    def test_time_only_current_followup_keeps_pm_city_without_using_other_city_readings(self):
        body = {"message": "Còn bây giờ?", "location": "hanoi", "history": [
            {"role": "user", "content": "AQI Đà Nẵng ngày mai lúc 18h?"},
            {"role": "assistant", "content": "US AQI 175."},
            {"role": "user", "content": "Còn PM2.5?"},
            {"role": "assistant", "content": "PM2.5 khoảng 12.5 µg/m³."}]}
        with patch.object(backend, "chat_snapshot", return_value=self.snapshot):
            client = backend.app.test_client()
            complete = client.post("/api/chat", json=body)
            streamed = client.post("/api/chat", json={**body, "stream": True}, buffered=True)
        self.assertEqual(complete.status_code, 200)
        self.assertEqual(streamed.status_code, 200)
        result = complete.get_json()
        self.assertIn("chọn Đà Nẵng", result["reply"])
        for value in ("Hà Nội", "999", "12.5", "18:00"):
            self.assertNotIn(value, result["reply"])
        events = [json.loads(line[6:]) for line in streamed.get_data(as_text=True).splitlines()
                  if line.startswith("data: ")]
        self.assertEqual(events[-1], {"type": "done", **result})
        self.fetch.assert_not_called()

    def test_historical_pm_requests_do_not_use_current_readings_in_json_or_stream(self):
        client = backend.app.test_client()
        cases = (("PM2.5 Đà Nẵng hôm qua bao nhiêu?", "Đà Nẵng"),
                 ("Lịch sử PM10 Hà Nội thế nào?", "Hà Nội"))
        with patch.object(backend, "environment_cache", {}), patch.object(backend, "last_result", None), \
                patch.object(backend.location_store, "ensure_schema", side_effect=AssertionError("No SQL")), \
                patch.object(backend, "get_air_data", side_effect=AssertionError("No current-air fetch")):
            for message, city in cases:
                with self.subTest(message=message):
                    self.assertFalse(chatbot.needs_environment_data(message))
                    body = {"message": message, "location": "hanoi"}
                    complete = client.post("/api/chat", json=body)
                    streamed = client.post("/api/chat", json={**body, "stream": True}, buffered=True)
                    self.assertEqual(complete.status_code, 200)
                    self.assertEqual(streamed.status_code, 200)
                    result = complete.get_json()
                    self.assertIn("chưa tra được số liệu bụi lịch sử", result["reply"])
                    self.assertIn(city, result["reply"])
                    self.assertNotIn("hiện tại", result["reply"])
                    events = [json.loads(line[6:]) for line in streamed.get_data(as_text=True).splitlines()
                              if line.startswith("data: ")]
                    self.assertEqual(events[-1], {"type": "done", **result})
        self.fetch.assert_not_called()

    def test_pm_reading_followup_keeps_the_historical_period_in_json_and_stream(self):
        client = backend.app.test_client()
        with patch.object(backend, "chat_snapshot", wraps=backend.chat_snapshot) as snapshot, \
                patch.object(backend.location_store, "ensure_schema", side_effect=AssertionError("No SQL")), \
                patch.object(backend, "get_air_data", side_effect=AssertionError("No current-air fetch")):
            for period in ("hôm qua", "hôm kia", "tuần trước"):
                with self.subTest(period=period):
                    history = [{"role": "user", "content": f"PM2.5 Đà Nẵng {period} bao nhiêu?"},
                               {"role": "assistant", "content": "Mình chưa tra được số liệu bụi lịch sử."}]
                    self.assertFalse(chatbot.needs_environment_data("Còn PM10?", history))
                    body = {"message": "Còn PM10?", "history": history, "location": "hanoi"}
                    complete = client.post("/api/chat", json=body)
                    streamed = client.post("/api/chat", json={**body, "stream": True}, buffered=True)
                    self.assertEqual(complete.status_code, 200)
                    self.assertEqual(streamed.status_code, 200)
                    result = complete.get_json()
                    self.assertIn("chưa tra được số liệu bụi lịch sử ở Đà Nẵng", result["reply"])
                    self.assertNotIn("hiện tại", result["reply"])
                    events = [json.loads(line[6:]) for line in streamed.get_data(as_text=True).splitlines()
                              if line.startswith("data: ")]
                    self.assertEqual(events[-1], {"type": "done", **result})
                    live_question = "Còn PM10 bây giờ?"
                    self.assertTrue(chatbot.needs_environment_data(live_question, history))
                    self.assertIn("chọn Đà Nẵng", self.reply(live_question, history))
        self.assertEqual(snapshot.call_count, 6)
        self.fetch.assert_not_called()


if __name__ == "__main__":
    unittest.main()
