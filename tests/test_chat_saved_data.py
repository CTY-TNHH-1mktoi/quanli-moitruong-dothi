"""Restore chat data from damaged saved JSON without real SQL/API/model calls."""

from copy import deepcopy
from datetime import datetime, timedelta
import json
import sys
import unittest
from unittest.mock import patch

import app as backend
import chat_air_data as air
import chatbot
from location_catalog import get_location


class SavedChatDataTests(unittest.TestCase):
    now = datetime(2026, 12, 8, 10, 30, tzinfo=air.VN_TIME)

    def setUp(self):
        self.location = get_location("hanoi")
        self.saved = {"DiaDiem": self.location, "DuLieu": {
            "NhietDo": 24, "US_AQI": 42,
            "ThoiGianNguonThoiTiet": "2026-12-08T10:00+07:00"}}
        self.row = {"ThoiGian": self.now.isoformat(), "NhietDo": -3, "PM25": 0}
        self.enterContext(patch.object(backend, "environment_cache", {}))
        self.enterContext(patch.object(backend, "last_result", None))
        self.enterContext(patch.object(backend.time, "time", return_value=self.now.timestamp()))
        self.enterContext(patch.object(backend.location_store, "ensure_schema"))
        self.query = self.enterContext(patch.object(backend, "query", return_value=[self.row]))
        self.enterContext(patch.object(backend, "get_conn", side_effect=AssertionError("No SQL")))
        self.enterContext(patch.object(backend, "get_air_data", side_effect=AssertionError("No air API")))
        self.enterContext(patch.object(chatbot, "_load_runtime", side_effect=AssertionError("No model")))

    def snapshot(self, content):
        self.row["ChiTiet"] = content
        original = deepcopy(self.row)
        result = backend.chat_snapshot(self.location, "Nhiệt độ hiện tại bao nhiêu?", [])
        self.assertEqual(self.row, original)
        self.assertEqual(self.query.call_args.args[1], ("hanoi",))
        return result

    def assert_uses_row(self, content):
        snapshot = self.snapshot(content)
        self.assertEqual(snapshot["DiaDiem"], self.location)
        self.assertEqual(snapshot["ThoiGian"], self.row["ThoiGian"])
        self.assertEqual(snapshot["DuLieu"]["NhietDo"], -3)
        self.assertEqual(snapshot["DuLieu"]["PM25"], 0)
        self.assertIsNone(snapshot["DuLieu"]["PM10"])
        self.assertNotIn("US_AQI", snapshot["DuLieu"])
        self.assertNotIn("ThoiGianNguonThoiTiet", snapshot["DuLieu"])
        return snapshot

    def test_valid_detail_preserves_readings_and_source_time(self):
        snapshot = self.snapshot(json.dumps(self.saved))
        self.assertEqual(snapshot["DuLieu"], self.saved["DuLieu"])
        self.assertFalse(snapshot.get("DuLieuCu", False))

    def test_recent_row_clock_does_not_make_expired_air_source_current(self):
        self.saved["DuLieu"]["ThoiGianNguonKhongKhi"] = (self.now - timedelta(hours=2)).isoformat()

        snapshot = self.snapshot(json.dumps(self.saved))

        self.assertEqual(snapshot["ThoiGian"], self.row["ThoiGian"])
        self.assertEqual(snapshot["DuLieu"], {"NhietDo": 24, "ThoiGianNguonThoiTiet": "2026-12-08T10:00+07:00"})

    def test_recent_row_clock_does_not_make_expired_weather_source_current(self):
        self.saved["DuLieu"]["ThoiGianNguonThoiTiet"] = (self.now - timedelta(hours=1)).isoformat()

        snapshot = self.snapshot(json.dumps(self.saved))
        self.assertEqual(snapshot["ThoiGian"], self.row["ThoiGian"])
        self.assertEqual(snapshot["DuLieu"], {"US_AQI": 42})

    def test_broken_json_and_nonobject_details_fall_back_to_row_columns(self):
        for content in (None, "", "{", "null", "[]", '"text"', "12", "true"):
            with self.subTest(content=content):
                self.assert_uses_row(content)

    def test_invalid_nested_objects_or_other_place_cannot_leak_saved_readings(self):
        for field in ("DiaDiem", "DuLieu"):
            for value in (None, [], "wrong", 3):
                with self.subTest(field=field, value=value):
                    self.assert_uses_row(json.dumps({**self.saved, field: value}))
        self.assert_uses_row(json.dumps({**self.saved, "DiaDiem": get_location("tphcm")}))

    def test_excessively_nested_json_falls_back_without_changing_recursion_limit(self):
        depth = max(5000, sys.getrecursionlimit() * 2)
        self.assert_uses_row("[" * depth + "0" + "]" * depth)

    def test_fallback_keeps_expired_row_stale(self):
        self.row["ThoiGian"] = "2026-01-01T00:00:00+07:00"
        snapshot = self.assert_uses_row("{")
        self.assertTrue(snapshot["DuLieuCu"])
        reply = chatbot.generate_reply("Nhiệt độ hiện tại bao nhiêu?", [], snapshot)["reply"]
        self.assertIn("đã cũ", reply)
        self.assertNotIn("hiện là", reply)

    def test_json_and_sse_report_fallback_temperature_without_internal_details(self):
        self.row["ChiTiet"] = json.dumps({**self.saved, "DiaDiem": []})
        client = backend.app.test_client()
        body = {"message": "Nhiệt độ hiện tại bao nhiêu?", "location": "hanoi"}
        complete = client.post("/api/chat", json=body)
        streamed = client.post("/api/chat", json={**body, "stream": True}, buffered=True)
        self.assertEqual(complete.status_code, 200)
        self.assertEqual(streamed.status_code, 200)
        self.assertIn("-3 °C", complete.get_json()["reply"])
        self.assertNotIn("24", complete.get_json()["reply"])
        events = [json.loads(line[6:]) for line in streamed.get_data(as_text=True).splitlines()
                  if line.startswith("data: ")]
        self.assertEqual(events[-1], {"type": "done", **complete.get_json()})


if __name__ == "__main__":
    unittest.main()
