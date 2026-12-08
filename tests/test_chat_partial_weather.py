"""Keep complete weather fields while naming missing ones (SQL/HTTP/model mocked)."""

from copy import deepcopy
from datetime import datetime, timedelta
import json
import unittest
from unittest.mock import Mock, patch

import app as backend
import chat_air_data as air
import chat_weather_data as weather
import chatbot
from location_catalog import get_location


class PartialWeatherTests(unittest.TestCase):
    now = datetime(2026, 12, 8, 10, 30, tzinfo=air.VN_TIME)

    def setUp(self):
        start = self.now.replace(hour=0, minute=0)
        self.data = {"utc_offset_seconds": 25200,
                     "hourly_units": {"temperature_2m": "°C", "relative_humidity_2m": "%"},
                     "hourly": {"time": [(start + timedelta(hours=i)).isoformat() for i in range(72)],
                                "temperature_2m": [-3] * 72, "relative_humidity_2m": [60] * 72}}
        self.enterContext(patch.object(air, "local_now", return_value=self.now))
        self.enterContext(patch.object(chatbot, "local_now", return_value=self.now))
        self.enterContext(patch.object(weather, "_cache", {}))
        self.enterContext(patch.object(backend, "get_conn", side_effect=AssertionError("No SQL")))
        self.enterContext(patch.object(backend.location_store, "ensure_schema", side_effect=AssertionError("No schema")))
        self.enterContext(patch.object(backend, "get_air_data", side_effect=AssertionError("No current air")))
        self.enterContext(patch.object(chatbot, "_load_runtime", side_effect=AssertionError("No model")))
        response = Mock()
        response.json.return_value = self.data
        self.fetch = self.enterContext(patch.object(weather.requests, "get", return_value=response))

    def test_bad_humidity_discards_only_its_series_in_either_requested_order(self):
        window = air.forecast_window("Mai thời tiết thế nào?")
        for index in (24, 36, 47):
            for invalid in (None, True, "60", -1, 101, float("inf"), 10**400):
                with self.subTest(index=index, invalid=invalid):
                    data = deepcopy(self.data)
                    data["hourly"]["relative_humidity_2m"][index] = invalid
                    for fields in (["NhietDo", "DoAm"], ["DoAm", "NhietDo"]):
                        self.assertEqual(weather.forecast_weather(data, window, fields), {"NhietDo": [-3] * 24})

    def test_missing_temperature_keeps_complete_humidity_including_zero(self):
        self.data["hourly"]["temperature_2m"][30] = None
        self.data["hourly"]["relative_humidity_2m"][24:48] = [0] * 24
        window = air.forecast_window("Mai thời tiết thế nào?")
        self.assertEqual(weather.forecast_weather(self.data, window, ["NhietDo", "DoAm"]), {"DoAm": [0] * 24})
        reply = chatbot.generate_reply("Mai thời tiết thế nào?", [], {})["reply"]
        self.assertIn("độ ẩm khoảng 0%", reply)
        self.assertIn("Chưa có đầy đủ dự báo nhiệt độ", reply)
        self.assertNotIn("-3", reply)

    def test_partial_forecast_json_and_sse_keep_place_time_and_explicit_missing_field(self):
        self.data["hourly"]["relative_humidity_2m"][24] = None
        original = deepcopy(self.data)
        client = backend.app.test_client()
        body = {"message": "Mai thời tiết thế nào?", "location": "danang"}
        complete = client.post("/api/chat", json=body)
        streamed = client.post("/api/chat", json={**body, "stream": True}, buffered=True)
        self.assertEqual(complete.status_code, 200)
        self.assertEqual(streamed.status_code, 200)
        reply = complete.get_json()["reply"]
        for expected in ("Open-Meteo", "Đà Nẵng", "09/12", "nhiệt độ khoảng -3 °C",
                         "Chưa có đầy đủ dự báo độ ẩm"):
            self.assertIn(expected, reply)
        self.assertNotIn("60%", reply)
        self.assertNotIn("hiện là", reply)
        events = [json.loads(line[6:]) for line in streamed.get_data(as_text=True).splitlines()
                  if line.startswith("data: ")]
        self.assertEqual(events[-1], {"type": "done", **complete.get_json()})
        self.assertEqual(self.data, original)
        self.assertEqual(self.fetch.call_count, 1)
        self.assertEqual(self.fetch.call_args.kwargs["params"]["latitude"], get_location("danang")["ViDo"])

    def test_single_missing_field_does_not_substitute_unrequested_temperature(self):
        self.data["hourly"]["relative_humidity_2m"][24] = None
        reply = chatbot.generate_reply("Mai độ ẩm bao nhiêu?", [], {})["reply"]
        self.assertIn("chưa lấy được đầy đủ dự báo", reply)
        self.assertNotIn("-3", reply)

    def test_missing_hour_still_rejects_both_weather_fields(self):
        self.data["hourly"]["time"][24] = self.data["hourly"]["time"][25]
        window = air.forecast_window("Mai thời tiết thế nào?")
        self.assertEqual(weather.forecast_weather(self.data, window, ["NhietDo", "DoAm"]), {})
        reply = chatbot.generate_reply("Mai thời tiết thế nào?", [], {})["reply"]
        self.assertIn("chưa lấy được đầy đủ dự báo", reply)
        self.assertNotIn("-3", reply)

    def test_current_hour_in_other_city_also_names_the_missing_field(self):
        self.data["hourly"]["relative_humidity_2m"][10] = None
        reply = chatbot.generate_reply("Thời tiết Đà Nẵng hiện tại thế nào?", [],
                                       {"DiaDiem": get_location("hanoi"), "DuLieu": {"NhietDo": 99}})["reply"]
        for expected in ("Đà Nẵng", "10:00", "nhiệt độ -3 °C", "Chưa có đầy đủ dữ liệu độ ẩm"):
            self.assertIn(expected, reply)
        self.assertNotIn("99", reply)
        self.assertNotIn("Hà Nội", reply)


if __name__ == "__main__":
    unittest.main()
