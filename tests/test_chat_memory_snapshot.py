"""Malformed in-memory snapshots fall back to mocked saved data, never another place."""

from copy import deepcopy
from datetime import datetime
import json
import unittest
from unittest.mock import patch

import app as backend
import chat_air_data as air
import chatbot
from location_catalog import get_location


class MemorySnapshotTests(unittest.TestCase):
    def setUp(self):
        now = datetime(2026, 12, 9, 10, 30, tzinfo=air.VN_TIME)
        self.location = get_location()
        self.identifier = self.location["MaDiaDiem"]
        self.saved = {"DiaDiem": self.location, "DuLieu": {"NhietDo": -3, "DoAm": 0}}
        self.row = {"ThoiGian": now.isoformat(), "ChiTiet": json.dumps(self.saved)}
        self.enterContext(patch.object(backend.time, "time", return_value=now.timestamp()))
        self.enterContext(patch.object(backend, "last_result", None))
        self.query = self.enterContext(patch.object(backend, "query", return_value=[self.row]))
        self.enterContext(patch.object(backend.location_store, "ensure_schema"))
        self.enterContext(patch.object(backend, "get_conn", side_effect=AssertionError("No SQL")))
        self.enterContext(patch.object(air.requests, "get", side_effect=AssertionError("No HTTP")))
        self.enterContext(patch.object(chatbot, "_load_runtime", side_effect=AssertionError("No model")))

    def test_malformed_cache_entries_restore_saved_readings_without_mutation(self):
        for entry in (None, [], "wrong", 7, {"result": [1]}, {"result": "wrong"},
                      {"result": {"DiaDiem": [], "DuLieu": {"NhietDo": 99}}},
                      {"result": {"DiaDiem": self.location, "DuLieu": [99]}}):
            with self.subTest(entry=entry):
                cache = {self.identifier: entry}
                original = deepcopy(cache)
                with patch.object(backend, "environment_cache", cache):
                    result = backend.chat_snapshot(self.location, "Nhiệt độ hiện tại bao nhiêu?", [])
                self.assertEqual(result["DuLieu"], self.saved["DuLieu"])
                self.assertEqual(self.query.call_args.args[1], (self.identifier,))
                self.assertEqual(cache, original)

    def test_invalid_legacy_default_snapshot_also_restores_saved_data(self):
        with patch.object(backend, "environment_cache", {}), patch.object(backend, "last_result", [99]):
            result = backend.chat_snapshot(self.location, "Nhiệt độ hiện tại bao nhiêu?", [])
        self.assertEqual(result["DuLieu"], self.saved["DuLieu"])

    def test_valid_memory_snapshot_avoids_sql(self):
        saved = {**self.saved, "ThoiGian": self.row["ThoiGian"]}
        with patch.object(backend, "environment_cache", {self.identifier: {"result": saved}}):
            result = backend.chat_snapshot(self.location, "Nhiệt độ hiện tại bao nhiêu?", [])
        self.assertEqual(result, saved)
        self.query.assert_not_called()

    def test_social_request_with_wrong_place_cache_uses_selected_place_without_sql(self):
        other = get_location("danang")
        cache = {self.identifier: {"result": {"DiaDiem": other, "DuLieu": {"NhietDo": 99}}}}
        with patch.object(backend, "environment_cache", cache):
            result = backend.chat_snapshot(self.location, "Chào bạn", [])
        self.assertEqual(result, {"DiaDiem": self.location, "DuLieu": {}})
        self.query.assert_not_called()

    def test_json_and_sse_restore_after_invalid_memory_readings(self):
        cache = {self.identifier: {"result": {"DiaDiem": self.location, "DuLieu": [99]}}}
        client = backend.app.test_client()
        body = {"message": "Nhiệt độ hiện tại bao nhiêu?", "location": self.identifier}
        with patch.object(backend, "environment_cache", cache):
            complete = client.post("/api/chat", json=body)
            streamed = client.post("/api/chat", json={**body, "stream": True}, buffered=True)
        self.assertEqual(complete.status_code, 200)
        self.assertEqual(streamed.status_code, 200)
        self.assertIn("-3 °C", complete.get_json()["reply"])
        self.assertNotIn("99", complete.get_json()["reply"])
        events = [json.loads(line[6:]) for line in streamed.get_data(as_text=True).splitlines()
                  if line.startswith("data: ")]
        self.assertEqual(events[-1], {"type": "done", **complete.get_json()})


if __name__ == "__main__":
    unittest.main()
