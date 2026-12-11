"""Keep complete air forecast fields without deriving AQI from PM (all I/O mocked)."""

from copy import deepcopy
from datetime import datetime, timedelta
import json
import unittest
from unittest.mock import patch

import app as backend
import chat_air_data as air
import chatbot
from location_catalog import get_location


class PartialAirForecastTests(unittest.TestCase):
    def setUp(self):
        now = datetime(2026, 12, 9, 10, 30, tzinfo=air.VN_TIME)
        start = now.replace(hour=0, minute=0) + timedelta(days=1)
        self.data = {"hourly": {"time": [(start + timedelta(hours=i)).isoformat() for i in range(24)],
                                "us_aqi": [175] * 24, "pm2_5": [0] * 24, "pm10": [30] * 24}}
        self.snapshot = {"DiaDiem": get_location("hanoi"), "DuLieu": {"US_AQI": 42, "PM25": 999}}
        self.enterContext(patch.object(air, "local_now", return_value=now))
        self.fetch = self.enterContext(patch.object(chatbot, "get_air_data", return_value=self.data))
        self.enterContext(patch.object(backend, "get_conn", side_effect=AssertionError("No SQL")))
        self.enterContext(patch.object(backend.location_store, "ensure_schema", side_effect=AssertionError("No schema")))
        self.enterContext(patch.object(backend, "get_air_data", side_effect=AssertionError("No current air")))
        self.enterContext(patch.object(chatbot, "_load_runtime", side_effect=AssertionError("No model")))

    def reply(self, question):
        original = deepcopy(self.data)
        reply = chatbot.generate_reply(question, [], self.snapshot)["reply"]
        self.assertEqual(self.data, original)
        return reply

    def test_incomplete_pm_keeps_complete_aqi_and_names_the_missing_field(self):
        for invalid in (None, True, -1, "12", float("inf"), 10**400):
            with self.subTest(invalid=invalid):
                self.data["hourly"]["pm2_5"][12] = invalid
                reply = self.reply("AQI và PM2.5 mai bao nhiêu?")
                self.assertIn("US AQI khoảng 175", reply)
                self.assertIn("Chưa có đầy đủ dự báo PM2.5", reply)
                self.assertNotIn("999", reply)

    def test_missing_aqi_keeps_zero_pm_but_cannot_advise_running(self):
        self.data["hourly"]["us_aqi"][0] = None
        reply = self.reply("Mai PM2.5 thế nào, có nên chạy bộ không?")
        self.assertIn("PM2.5 khoảng 0 µg/m³", reply)
        self.assertIn("Chưa có đầy đủ dự báo US AQI", reply)
        self.assertIn("chưa đủ dữ liệu để khuyên hoạt động", reply)
        for absent in ("42", "175", "mức Tốt", "bạn có thể", "Bạn nên"):
            self.assertNotIn(absent, reply)

    def test_valid_aqi_still_supports_advice_when_requested_pm_is_missing(self):
        self.data["hourly"]["pm2_5"] = [None] * 24
        reply = self.reply("Mai PM2.5 thế nào, có nên chạy bộ không?")
        self.assertIn("US AQI khoảng 175", reply)
        self.assertIn("Chưa có đầy đủ dự báo PM2.5", reply)
        self.assertIn("giảm", reply)

    def test_single_missing_field_does_not_add_unrequested_fields(self):
        self.data["hourly"]["pm2_5"] = [None] * 24
        reply = self.reply("PM2.5 mai bao nhiêu?")
        self.assertIn("chưa lấy được dự báo", reply)
        self.assertNotIn("175", reply)
        self.assertNotIn("30", reply)

    def test_bad_time_grid_still_rejects_every_field(self):
        self.data["hourly"]["time"][0] = self.data["hourly"]["time"][1]
        reply = self.reply("AQI và PM2.5 mai bao nhiêu?")
        self.assertIn("chưa lấy được dự báo", reply)
        self.assertNotIn("khoảng", reply)

    def test_json_sse_keep_missing_aqi_location_and_concentration(self):
        self.data["hourly"]["us_aqi"] = [None] * 24
        body = {"message": "AQI và PM10 mai bao nhiêu?", "location": "danang"}
        client = backend.app.test_client()
        complete = client.post("/api/chat", json=body)
        streamed = client.post("/api/chat", json={**body, "stream": True}, buffered=True)
        self.assertEqual(complete.status_code, 200)
        self.assertEqual(streamed.status_code, 200)
        reply = complete.get_json()["reply"]
        for expected in ("Đà Nẵng", "10/12", "PM10 khoảng 30 µg/m³", "Chưa có đầy đủ dự báo US AQI"):
            self.assertIn(expected, reply)
        events = [json.loads(line[6:]) for line in streamed.get_data(as_text=True).splitlines()
                  if line.startswith("data: ")]
        self.assertEqual(events[-1], {"type": "done", **complete.get_json()})
        self.assertEqual(self.fetch.call_args.args[0]["MaDiaDiem"], "danang")


if __name__ == "__main__":
    unittest.main()
