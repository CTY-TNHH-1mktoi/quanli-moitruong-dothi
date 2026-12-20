"""A successful fetch must not relabel an old provider current reading as live."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import json
import unittest
from unittest.mock import patch

import app as backend
import chat_air_data as air
import chatbot
from location_catalog import get_location


class CurrentAirTimeTests(unittest.TestCase):
    now = datetime(2026, 12, 10, 10, 30, tzinfo=air.VN_TIME)

    def setUp(self):
        self.saved = {"DiaDiem": get_location("hanoi"),
                      "ThoiGian": (self.now - timedelta(days=1)).isoformat(),
                      "DuLieu": {"US_AQI": 42}}
        self.data = {"LayLuc": self.now.isoformat(), "current": {
            "time": (self.now - timedelta(days=1)).isoformat(), "us_aqi": 175,
            "pm2_5": 12.5, "pm10": 0}}
        self.enterContext(patch.object(air, "local_now", return_value=self.now))
        self.enterContext(patch.object(backend.time, "time", return_value=self.now.timestamp()))
        self.enterContext(patch.object(backend, "environment_cache", {"hanoi": {"result": self.saved}}))
        self.fetch = self.enterContext(patch.object(backend, "get_air_data", return_value=self.data))
        self.enterContext(patch.object(chatbot, "get_air_data", return_value=self.data))
        self.enterContext(patch.object(backend, "get_conn", side_effect=AssertionError("No SQL")))
        self.enterContext(patch.object(chatbot, "_load_runtime", side_effect=AssertionError("No model")))

    def test_old_missing_invalid_future_or_hour_old_source_cannot_refresh_snapshot(self):
        for stamp in (None, "", "2026-12-10", "not-a-clock", "9999-12-31T23:00-12:00",
                      (self.now - timedelta(days=1)).isoformat(),
                      (self.now - timedelta(hours=1)).isoformat(),
                      (self.now + timedelta(seconds=1)).isoformat()):
            with self.subTest(stamp=stamp):
                self.data["current"]["time"] = stamp
                original = deepcopy(self.data)
                result = backend.chat_snapshot(get_location("hanoi"), "AQI hiện tại bao nhiêu?", [])
                self.assertTrue(result["DuLieuCu"])
                self.assertEqual(result["DuLieu"]["US_AQI"], 42)
                self.assertEqual(result["ThoiGian"], self.saved["ThoiGian"])
                self.assertEqual(self.data, original)

    def test_fresh_naive_vietnam_and_equivalent_utc_times_keep_source_values(self):
        stamp = self.now - timedelta(minutes=30)
        for source in (stamp.replace(tzinfo=None).isoformat(), stamp.isoformat(),
                       stamp.astimezone(timezone.utc).isoformat(),
                       (self.now - timedelta(seconds=3599)).isoformat()):
            with self.subTest(source=source):
                self.data["current"]["time"] = source
                result = backend.chat_snapshot(get_location("hanoi"), "AQI hiện tại bao nhiêu?", [])
                self.assertFalse(result["DuLieuCu"])
                self.assertEqual(result["DuLieu"]["US_AQI"], 175)
                self.assertEqual(result["DuLieu"]["PM25"], 12.5)
                self.assertEqual(result["DuLieu"]["PM10"], 0)
                self.assertEqual(result["DuLieu"]["ThoiGianNguonKhongKhi"], source)

    def test_each_read_rechecks_source_age_even_if_fetch_time_is_recent(self):
        self.data["current"]["time"] = (self.now - timedelta(minutes=59)).isoformat()
        self.assertFalse(backend.chat_snapshot(get_location("hanoi"), "AQI hiện tại?", [])["DuLieuCu"])
        with patch.object(air, "local_now", return_value=self.now + timedelta(minutes=2)):
            result = backend.chat_snapshot(get_location("hanoi"), "AQI hiện tại?", [])
        self.assertTrue(result["DuLieuCu"])
        self.assertEqual(result["DuLieu"]["US_AQI"], 42)

    def test_recent_snapshot_refreshes_expired_air_without_disturbing_weather(self):
        self.saved["ThoiGian"] = self.now.isoformat()
        self.saved["DuLieu"].update({"ThoiGianNguonKhongKhi": (self.now - timedelta(hours=1)).isoformat(),
                                    "NhietDo": 24})
        original = deepcopy(self.saved)
        self.data["current"]["time"] = (self.now - timedelta(minutes=30)).isoformat()

        result = backend.chat_snapshot(get_location("hanoi"), "AQI hiện tại bao nhiêu?", [])

        self.fetch.assert_called_once_with(get_location("hanoi"))
        self.assertEqual(result["DuLieu"]["US_AQI"], 175)
        self.assertEqual(result["DuLieu"]["ThoiGianNguonKhongKhi"], self.data["current"]["time"])
        self.assertEqual(result["DuLieu"]["NhietDo"], 24)
        self.assertFalse(result.get("ThoiTietCu"))
        self.assertEqual(self.saved, original)

    def test_recent_snapshot_only_reuses_air_with_valid_explicit_source_time(self):
        self.saved["ThoiGian"] = self.now.isoformat()
        self.saved["DuLieu"]["ThoiGianNguonKhongKhi"] = (
            self.now - timedelta(seconds=3599)).astimezone(timezone.utc).isoformat()

        result = backend.chat_snapshot(get_location("hanoi"), "AQI hiện tại bao nhiêu?", [])

        self.fetch.assert_not_called()
        self.assertEqual(result, self.saved)

    def test_recent_snapshot_with_unusable_air_time_reports_missing_in_json_and_sse(self):
        self.saved["ThoiGian"] = self.now.isoformat()
        self.saved["DuLieu"].update({"PM25": 124, "PM10": 220, "NhietDo": 24})
        client = backend.app.test_client()
        body = {"message": "AQI hiện tại bao nhiêu?", "location": "hanoi"}
        for stamp in (None, "2026-12-10", (self.now - timedelta(hours=2)).isoformat(),
                      (self.now + timedelta(seconds=1)).isoformat()):
            with self.subTest(stamp=stamp):
                self.saved["DuLieu"]["ThoiGianNguonKhongKhi"] = stamp
                original = deepcopy(self.saved)
                result = backend.chat_snapshot(get_location("hanoi"), body["message"], [])
                self.assertEqual(result["DuLieu"], {"NhietDo": 24})

                complete = client.post("/api/chat", json=body)
                streamed = client.post("/api/chat", json={**body, "stream": True}, buffered=True)
                self.assertEqual(complete.status_code, 200)
                self.assertEqual(streamed.status_code, 200)
                self.assertIn("Chưa có US AQI hợp lệ", complete.get_json()["reply"])
                events = [json.loads(line[6:]) for line in streamed.get_data(as_text=True).splitlines()
                          if line.startswith("data: ")]
                self.assertEqual(events[-1], {"type": "done", **complete.get_json()})
                self.assertEqual(self.saved, original)

    def test_json_and_sse_never_claim_old_source_is_current_for_either_city(self):
        client = backend.app.test_client()
        for message in ("AQI hiện tại bao nhiêu?", "AQI Đà Nẵng hiện tại bao nhiêu?"):
            with self.subTest(message=message):
                body = {"message": message, "location": "hanoi"}
                complete = client.post("/api/chat", json=body)
                streamed = client.post("/api/chat", json={**body, "stream": True}, buffered=True)
                self.assertEqual(complete.status_code, 200)
                self.assertEqual(streamed.status_code, 200)
                reply = complete.get_json()["reply"]
                self.assertNotIn("175", reply)
                self.assertNotIn("hiện là", reply)
                self.assertTrue("đã cũ" in reply or "chưa lấy được" in reply)
                events = [json.loads(line[6:]) for line in streamed.get_data(as_text=True).splitlines()
                          if line.startswith("data: ")]
                self.assertEqual(events[-1], {"type": "done", **complete.get_json()})

    def test_old_current_clock_does_not_discard_valid_hourly_forecast(self):
        start = self.now.replace(hour=0, minute=0) + timedelta(days=1)
        self.data["hourly"] = {"time": [(start + timedelta(hours=i)).isoformat() for i in range(24)],
                               "us_aqi": [55] * 24}
        reply = chatbot.generate_reply("AQI mai bao nhiêu?", [], self.saved)["reply"]
        self.assertIn("55", reply)
        self.assertNotIn("175", reply)


if __name__ == "__main__":
    unittest.main()
