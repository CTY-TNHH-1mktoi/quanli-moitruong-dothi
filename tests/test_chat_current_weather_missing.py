"""Current weather names missing requested fields; SQL/API/model are blocked."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
import json
import unittest
from unittest.mock import patch

import app as backend
import chat_air_data as air
import chatbot
from location_catalog import get_location


class CurrentWeatherMissingTests(unittest.TestCase):
    now = datetime(2026, 12, 9, 10, 30, tzinfo=air.VN_TIME)

    def setUp(self):
        self.snapshot = {"DiaDiem": get_location("hanoi"), "ThoiGian": self.now.isoformat(),
                         "DuLieu": {"NhietDo": -3, "DoAm": None}}
        self.enterContext(patch.object(backend, "environment_cache", {"hanoi": {"result": self.snapshot}}))
        self.enterContext(patch.object(backend.time, "time", return_value=self.now.timestamp()))
        self.enterContext(patch.object(backend, "get_conn", side_effect=AssertionError("No SQL")))
        self.enterContext(patch.object(air.requests, "get", side_effect=AssertionError("No HTTP")))
        self.enterContext(patch.object(chatbot, "_load_runtime", side_effect=AssertionError("No model")))

    def test_current_weather_keeps_temperature_and_names_missing_humidity(self):
        original = deepcopy(self.snapshot)
        reply = chatbot.generate_reply("Thời tiết hiện tại thế nào?", [], self.snapshot)["reply"]
        self.assertIn("-3 °C", reply)
        self.assertIn("Chưa có số đo độ ẩm", reply)
        self.assertEqual(self.snapshot, original)

    def test_missing_temperature_keeps_zero_humidity(self):
        self.snapshot["DuLieu"] = {"NhietDo": None, "DoAm": 0}
        reply = chatbot.generate_reply("Thời tiết hiện tại thế nào?", [], self.snapshot)["reply"]
        self.assertIn("độ ẩm 0%", reply)
        self.assertIn("Chưa có số đo nhiệt độ", reply)

    def test_single_field_and_entirely_missing_weather_keep_specific_messages(self):
        reply = chatbot.generate_reply("Nhiệt độ hiện tại bao nhiêu?", [], self.snapshot)["reply"]
        self.assertNotIn("độ ẩm", reply)
        self.snapshot["DuLieu"] = {}
        reply = chatbot.generate_reply("Thời tiết hiện tại thế nào?", [], self.snapshot)["reply"]
        self.assertIn("chưa có số liệu thời tiết", reply)

    def test_invalid_humidity_is_reported_missing_in_json_and_sse(self):
        self.snapshot["DuLieu"]["DoAm"] = 101
        client = backend.app.test_client()
        body = {"message": "Thời tiết hiện tại thế nào?", "location": "hanoi"}
        complete = client.post("/api/chat", json=body)
        streamed = client.post("/api/chat", json={**body, "stream": True}, buffered=True)
        self.assertEqual(complete.status_code, 200)
        self.assertEqual(streamed.status_code, 200)
        reply = complete.get_json()["reply"]
        self.assertIn("Hà Nội", reply)
        self.assertIn("Chưa có số đo độ ẩm", reply)
        self.assertNotIn("101", reply)
        events = [json.loads(line[6:]) for line in streamed.get_data(as_text=True).splitlines()
                  if line.startswith("data: ")]
        self.assertEqual(events[-1], {"type": "done", **complete.get_json()})

    def test_unusable_weather_source_time_does_not_look_current_in_json_or_sse(self):
        readings = self.snapshot["DuLieu"]
        readings.update(DoAm=46, US_AQI=42, TiengOn=60)
        client = backend.app.test_client()
        body = {"message": "Thời tiết hiện tại thế nào?", "location": "hanoi"}
        for stamp in (None, "2026-12-09", "2026-12-09T10:30+06:60",
                      (self.now + timedelta(seconds=1)).isoformat(),
                      (self.now - timedelta(hours=1)).isoformat()):
            with self.subTest(stamp=stamp):
                readings["ThoiGianNguonThoiTiet"] = stamp
                original = deepcopy(self.snapshot)
                result = backend.chat_snapshot(get_location("hanoi"), body["message"], [])
                self.assertEqual(result["DuLieu"], {"US_AQI": 42, "TiengOn": 60})

                complete = client.post("/api/chat", json=body)
                streamed = client.post("/api/chat", json={**body, "stream": True}, buffered=True)
                self.assertEqual(complete.status_code, 200)
                self.assertEqual(streamed.status_code, 200)
                self.assertIn("chưa có số liệu thời tiết", complete.get_json()["reply"])
                events = [json.loads(line[6:]) for line in streamed.get_data(as_text=True).splitlines()
                          if line.startswith("data: ")]
                self.assertEqual(events[-1], {"type": "done", **complete.get_json()})
                self.assertEqual(self.snapshot, original)

    def test_weather_source_time_just_inside_one_hour_is_kept_with_original_offset(self):
        clock = (self.now - timedelta(seconds=3599)).astimezone(timezone.utc)
        for separator in ("T", "t", " "):
            with self.subTest(separator=separator):
                stamp = clock.isoformat(sep=separator)
                self.snapshot["DuLieu"]["ThoiGianNguonThoiTiet"] = stamp
                result = backend.chat_snapshot(get_location("hanoi"), "Nhiệt độ hiện tại bao nhiêu?", [])
                self.assertEqual(result["DuLieu"]["ThoiGianNguonThoiTiet"], stamp)
                self.assertEqual(result["DuLieu"]["NhietDo"], -3)


if __name__ == "__main__":
    unittest.main()
