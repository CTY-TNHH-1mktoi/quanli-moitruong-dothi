"""Saved chat data needs a known Vietnam timestamp; all I/O is mocked."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
import unittest
from unittest.mock import patch

import app as backend
import chat_air_data as air
import chatbot
from location_catalog import get_location


class SnapshotFreshnessTests(unittest.TestCase):
    now = datetime(2026, 12, 7, 10, 30, tzinfo=air.VN_TIME)

    def setUp(self):
        self.saved = {"DiaDiem": get_location("hanoi"), "DuLieu": {"US_AQI": 175, "NhietDo": 24}}
        self.fetch = self.enterContext(patch.object(backend, "get_air_data", side_effect=air.AirDataUnavailable()))
        self.enterContext(patch.object(backend.time, "time", return_value=self.now.timestamp()))
        self.enterContext(patch.object(backend, "get_conn", side_effect=AssertionError("No SQL")))
        self.enterContext(patch.object(chatbot, "_load_runtime", side_effect=AssertionError("No model")))

    def snapshot(self, stamp=None, question="AQI hiện tại bao nhiêu?"):
        saved = deepcopy(self.saved)
        if stamp is not None:
            saved["ThoiGian"] = stamp
        original = deepcopy(saved)
        with patch.object(backend, "environment_cache", {"hanoi": {"result": saved}}):
            result = backend.chat_snapshot(get_location("hanoi"), question, [])
        self.assertEqual(saved, original)
        return result

    def test_missing_invalid_or_date_only_clock_never_makes_cache_current(self):
        for stamp in (None, "", "not-a-clock", "2026-12-07", "2026-13-07T10:30", 123):
            with self.subTest(stamp=stamp):
                result = self.snapshot(stamp)
                self.assertTrue(result["DuLieuCu"])
                reply = chatbot.generate_reply("AQI hiện tại bao nhiêu?", [], result)["reply"]
                self.assertIn("đã cũ", reply)
                self.assertNotIn("hiện là", reply)
        self.assertEqual(self.fetch.call_count, 6)

    def test_naive_local_and_equivalent_utc_clocks_have_the_same_age(self):
        for stamp in (self.now.replace(tzinfo=None).isoformat(), self.now.isoformat(),
                      self.now.astimezone(timezone.utc).isoformat()):
            with self.subTest(stamp=stamp):
                self.assertFalse(self.snapshot(stamp).get("DuLieuCu", False))
        self.fetch.assert_not_called()

    def test_future_and_expired_snapshots_stay_stale_when_source_fails(self):
        for stamp in (self.now + timedelta(seconds=1), self.now - timedelta(seconds=600)):
            with self.subTest(stamp=stamp):
                self.assertTrue(self.snapshot(stamp.isoformat())["DuLieuCu"])
        self.assertEqual(self.fetch.call_count, 2)

    def test_weather_without_clock_is_stale_without_an_air_request(self):
        result = self.snapshot(question="Nhiệt độ hiện tại bao nhiêu?")
        reply = chatbot.generate_reply("Nhiệt độ hiện tại bao nhiêu?", [], result)["reply"]
        self.assertIn("đã cũ", reply)
        self.assertNotIn("hiện là", reply)
        self.fetch.assert_not_called()


if __name__ == "__main__":
    unittest.main()
