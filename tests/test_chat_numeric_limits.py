"""Oversized source numbers are missing data, never an inference or HTTP error."""

from copy import deepcopy
from datetime import datetime, timedelta
import json
import unittest
from unittest.mock import patch

import app as backend
import chat_air_data as air
import chat_weather_data as weather
import chatbot
from location_catalog import get_location


class ChatNumericLimitsTests(unittest.TestCase):
    now = datetime(2026, 12, 8, 10, 30, tzinfo=air.VN_TIME)

    def setUp(self):
        self.enterContext(patch.object(chatbot, "_load_runtime", side_effect=AssertionError("No model")))
        self.enterContext(patch.object(backend, "get_conn", side_effect=AssertionError("No SQL")))
        self.enterContext(patch.object(air.requests, "get", side_effect=AssertionError("No HTTP")))

    def snapshot(self, field, value):
        return {"DiaDiem": get_location("hanoi"), "DuLieu": {field: value,
                "ThoiGianNguonKhongKhi": "2026-12-08T10:00+07:00",
                "ThoiGianNguonThoiTiet": "2026-12-08T10:00+07:00"}}

    def test_oversized_numbers_are_missing_in_dashboard_evidence_without_source_time(self):
        for field in ("US_AQI", "PM25", "PM10", "NhietDo", "DoAm", "TiengOn"):
            for value in (10**400, -(10**400)):
                with self.subTest(field=field, negative=value < 0):
                    snapshot = self.snapshot(field, value)
                    original = deepcopy(snapshot)
                    context = chatbot._dashboard_context(snapshot, (field,))
                    self.assertIn("chưa có dữ liệu", context)
                    self.assertNotIn("Thời gian dữ liệu", context)
                    self.assertEqual(snapshot, original)

    def test_current_json_and_sse_report_missing_instead_of_overflow(self):
        for field, question, missing in (
                ("US_AQI", "AQI hiện tại bao nhiêu?", "Chưa có US AQI hợp lệ"),
                ("NhietDo", "Nhiệt độ hiện tại bao nhiêu?", "chưa có số đo nhiệt độ")):
            with self.subTest(field=field), patch.object(backend, "chat_snapshot",
                                                       return_value=self.snapshot(field, 10**400)):
                self.assert_json_sse(question, missing)

    def assert_json_sse(self, question, expected):
        client = backend.app.test_client()
        body = {"message": question, "location": "hanoi"}
        complete = client.post("/api/chat", json=body)
        streamed = client.post("/api/chat", json={**body, "stream": True}, buffered=True)
        self.assertEqual(complete.status_code, 200)
        self.assertEqual(streamed.status_code, 200)
        self.assertIn(expected, complete.get_json()["reply"])
        events = [json.loads(line[6:]) for line in streamed.get_data(as_text=True).splitlines()
                  if line.startswith("data: ")]
        self.assertEqual(events[-1], {"type": "done", **complete.get_json()})

    def weather_data(self, variable, value):
        start = self.now.replace(hour=0, minute=0) + timedelta(days=1)
        return {"hourly": {"time": [(start + timedelta(hours=i)).isoformat() for i in range(24)],
                           variable: [value] * 24}}

    def test_oversized_temperature_and_humidity_do_not_crash_forecast_selection(self):
        window = air.forecast_window("Mai thời tiết thế nào?", self.now)
        for field, variable in weather.VARIABLES.items():
            for value in (10**400, -(10**400)):
                with self.subTest(field=field, negative=value < 0):
                    data = self.weather_data(variable, value)
                    original = deepcopy(data)
                    self.assertEqual(weather.forecast_weather(data, window, [field]), {})
                    self.assertEqual(data, original)

    def test_forecast_json_and_sse_report_missing_when_temperature_overflows(self):
        with patch.object(air, "local_now", return_value=self.now), \
                patch.object(chatbot, "get_weather_data", return_value=self.weather_data("temperature_2m", 10**400)), \
                patch.object(backend.location_store, "ensure_schema", side_effect=AssertionError("No schema")):
            self.assert_json_sse("Mai nhiệt độ bao nhiêu?", "chưa lấy được đầy đủ dự báo")

    def test_zero_negative_temperature_and_humidity_bounds_keep_their_values(self):
        window = air.forecast_window("Mai thời tiết thế nào?", self.now)
        for field, variable, value in (("NhietDo", "temperature_2m", -3),
                                       ("NhietDo", "temperature_2m", 0),
                                       ("DoAm", "relative_humidity_2m", 0),
                                       ("DoAm", "relative_humidity_2m", 100)):
            with self.subTest(field=field, value=value):
                self.assertEqual(weather.forecast_weather(self.weather_data(variable, value), window, [field]),
                                 {field: [value] * 24})
                self.assertIn(f"{value:g}", chatbot._dashboard_context(self.snapshot(field, value), (field,)))


if __name__ == "__main__":
    unittest.main()
