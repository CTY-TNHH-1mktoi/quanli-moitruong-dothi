"""Source and snapshot clocks must not be silently normalized into fresh data."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import json
import unittest
from unittest.mock import patch

import app as backend
import chat_air_data as air
import chat_weather_data as weather
import chatbot
from location_catalog import get_location


class ClockValidationTests(unittest.TestCase):
    now = datetime(2026, 12, 11, 10, 30, tzinfo=air.VN_TIME)

    def setUp(self):
        self.saved = {"DiaDiem": get_location("hanoi"), "ThoiGian": self.now.isoformat(),
                      "DuLieu": {"US_AQI": 42, "NhietDo": 24, "DoAm": 50}}
        self.enterContext(patch.object(backend, "environment_cache", {"hanoi": {"result": self.saved}}))
        self.enterContext(patch.object(backend.time, "time", return_value=self.now.timestamp()))
        self.enterContext(patch.object(air, "local_now", return_value=self.now))
        self.fetch = self.enterContext(patch.object(backend, "get_air_data", side_effect=air.AirDataUnavailable()))
        self.enterContext(patch.object(backend, "get_conn", side_effect=AssertionError("No SQL")))
        self.enterContext(patch.object(air.requests, "get", side_effect=AssertionError("No HTTP")))
        self.enterContext(patch.object(chatbot, "_load_runtime", side_effect=AssertionError("No model")))

    def test_snapshot_rejects_formats_that_iso_parser_would_normalize(self):
        for stamp in ("2026-12-11X10:30+07:00", "2026-W50-5T10:30+07:00",
                      "2026-12-11T10:30:00.0000001+07:00", "2026-12-11T10:30+06:60",
                      "2026-12-11T10:30+07:00:30"):
            with self.subTest(stamp=stamp):
                self.saved["ThoiGian"] = stamp
                original = deepcopy(self.saved)
                result = backend.chat_snapshot(get_location("hanoi"), "AQI hiện tại bao nhiêu?", [])
                self.assertTrue(result["DuLieuCu"])
                self.assertEqual(result["ThoiGian"], stamp)
                self.assertEqual(self.saved, original)
        self.assertEqual(self.fetch.call_count, 5)

    def test_local_utc_space_and_fractional_clocks_preserve_the_same_instant(self):
        for stamp in (self.now.replace(tzinfo=None).isoformat(), self.now.isoformat(),
                      self.now.astimezone(timezone.utc).isoformat(),
                      "2026-12-11 10:30:00.000000+07:00", "2026-12-11T03:30:00Z"):
            with self.subTest(stamp=stamp):
                self.saved["ThoiGian"] = stamp
                result = backend.chat_snapshot(get_location("hanoi"), "AQI hiện tại bao nhiêu?", [])
                self.assertFalse(result.get("DuLieuCu", False))
                self.assertEqual(result["ThoiGian"], stamp)
        self.fetch.assert_not_called()

    def test_invalid_offset_components_never_become_current_or_hourly_values(self):
        start = self.now.replace(minute=0)
        window = (start, start + timedelta(hours=1))
        for offset in ("+06:60", "-00:60", "+24:00", "-24:00", "+99:99"):
            with self.subTest(offset=offset):
                stamp = "2026-12-11T10:00" + offset
                data = {"current": {"time": stamp, "us_aqi": 175},
                        "hourly": {"time": [stamp], "us_aqi": [175], "temperature_2m": [35]}}
                original = deepcopy(data)
                self.assertIsNone(air.source_moment(stamp))
                self.assertEqual(air.current_air(data, self.now), {})
                self.assertEqual(air.forecast_aqi(data, window), [])
                self.assertEqual(weather.forecast_weather(data, window, ["NhietDo"]), {})
                self.assertEqual(data, original)

    def test_invalid_offset_is_not_passed_as_source_evidence_for_any_topic(self):
        stamp = "2026-12-11T10:30+06:60"
        saved = deepcopy(self.saved)
        saved["DuLieu"].update(ThoiGianNguonKhongKhi=stamp, ThoiGianNguonThoiTiet=stamp,
                               TiengOn=60, TiengOn_ChiTiet={"DoGanNhat": stamp})
        context = chatbot._dashboard_context(saved)
        self.assertNotIn(stamp, context)
        for label in ("US AQI: 42", "Nhiệt độ: 24", "Tiếng ồn: 60"):
            self.assertIn(label, context)

    def test_json_and_sse_do_not_call_malformed_weather_clock_current(self):
        self.saved["ThoiGian"] = "2026-12-11X10:30+07:00"
        body = {"message": "Thời tiết hiện tại thế nào?", "location": "hanoi"}
        client = backend.app.test_client()
        complete = client.post("/api/chat", json=body)
        streamed = client.post("/api/chat", json={**body, "stream": True}, buffered=True)
        self.assertEqual(complete.status_code, 200)
        self.assertEqual(streamed.status_code, 200)
        self.assertIn("đã cũ", complete.get_json()["reply"])
        self.assertNotIn("hiện 24", complete.get_json()["reply"])
        events = [json.loads(line[6:]) for line in streamed.get_data(as_text=True).splitlines()
                  if line.startswith("data: ")]
        self.assertEqual(events[-1], {"type": "done", **complete.get_json()})
        self.fetch.assert_not_called()


if __name__ == "__main__":
    unittest.main()
