"""Current PM and AQI keep separate missingness (SQL/API/model mocked)."""

from copy import deepcopy
from datetime import datetime
import unittest
from unittest.mock import patch

import app as backend
import chat_air_data as air
import chatbot
from location_catalog import get_location


class PartialAirTests(unittest.TestCase):
    now = datetime(2026, 12, 7, 10, 30, tzinfo=air.VN_TIME)

    def setUp(self):
        self.saved = {"DiaDiem": get_location("hanoi"), "ThoiGian": self.now.isoformat(),
                      "DuLieu": {"US_AQI": 42, "PM25": None, "PM10": 8, "NhietDo": 24}}
        self.data = {"LayLuc": self.now.isoformat(), "current": {
            "time": "2026-12-07T10:00", "us_aqi": None, "pm2_5": 0, "pm10": 12.5}}
        self.enterContext(patch.object(backend, "environment_cache", {"hanoi": {"result": self.saved}}))
        self.enterContext(patch.object(backend.time, "time", return_value=self.now.timestamp()))
        self.enterContext(patch.object(air, "local_now", return_value=self.now))
        self.enterContext(patch.object(backend, "get_conn", side_effect=AssertionError("No SQL")))
        self.enterContext(patch.object(chatbot, "_load_runtime", side_effect=AssertionError("No model")))
        self.fetch = self.enterContext(patch.object(backend, "get_air_data", return_value=self.data))

    def snapshot(self, question, history=()):
        original = deepcopy(self.saved)
        result = backend.chat_snapshot(get_location("hanoi"), question, history)
        self.assertEqual(self.saved, original)
        return result

    def test_missing_requested_pm_refreshes_even_when_aqi_is_fresh(self):
        result = self.snapshot("PM2.5 hiện tại bao nhiêu?")
        self.fetch.assert_called_once()
        self.assertEqual(result["DuLieu"]["PM25"], 0)
        self.assertEqual(result["DuLieu"]["PM10"], 12.5)
        self.assertIsNone(result["DuLieu"]["US_AQI"])
        self.assertEqual(result["DuLieu"]["NhietDo"], 24)
        self.assertEqual(result["DuLieu"]["ThoiGianNguonKhongKhi"], self.data["current"]["time"])
        reply = chatbot.generate_reply("AQI hiện tại bao nhiêu?", [], result)["reply"]
        self.assertIn("Chưa có US AQI hợp lệ", reply)
        self.assertNotIn("42", reply)

    def test_fresh_requested_aqi_does_not_refresh_for_an_unrequested_missing_pm(self):
        result = self.snapshot("AQI hiện tại bao nhiêu?")
        self.fetch.assert_not_called()
        self.assertEqual(result["DuLieu"]["US_AQI"], 42)

    def test_pm_followup_keeps_the_requested_field(self):
        history = [{"role": "user", "content": "PM2.5 hiện tại bao nhiêu?"},
                   {"role": "assistant", "content": "Chưa có dữ liệu."}]
        result = self.snapshot("Còn bây giờ?", history)
        self.fetch.assert_called_once()
        self.assertEqual(result["DuLieu"]["PM25"], 0)

    def test_bad_pm_is_missing_when_other_fields_can_refresh(self):
        for invalid in (True, -1, "12", float("nan"), float("inf"), 10**400):
            with self.subTest(value=invalid):
                self.data["current"]["pm2_5"] = invalid
                result = self.snapshot("PM2.5 hiện tại bao nhiêu?")
                self.assertIsNone(result["DuLieu"]["PM25"])
                self.assertEqual(result["DuLieu"]["PM10"], 12.5)

    def test_partial_air_refresh_does_not_make_old_weather_current(self):
        self.saved["ThoiGian"] = "2026-01-01T00:00:00+07:00"
        result = self.snapshot("PM2.5 hiện tại bao nhiêu?")
        self.assertFalse(result["DuLieuCu"])
        self.assertTrue(result["ThoiTietCu"])
        self.assertIn("đã cũ", chatbot.generate_reply("Nhiệt độ hiện tại bao nhiêu?", [], result)["reply"])

    def test_empty_current_does_not_replace_expired_readings_with_zero(self):
        self.saved["ThoiGian"] = "2026-01-01T00:00:00+07:00"
        self.data["current"] = {"us_aqi": None, "pm2_5": None, "pm10": None}
        result = self.snapshot("AQI hiện tại bao nhiêu?")
        self.assertTrue(result["DuLieuCu"])
        self.assertEqual(result["DuLieu"]["US_AQI"], 42)
        self.assertIsNone(result["DuLieu"]["PM25"])


if __name__ == "__main__":
    unittest.main()
