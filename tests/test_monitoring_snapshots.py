"""Restore persisted snapshots with mocked SQL and a fixed clock."""

from contextlib import ExitStack
from datetime import datetime, timedelta, timezone
import json
import sys
import unittest
from unittest.mock import patch

import pyodbc

import app as backend
from location_catalog import get_location


class MonitoringSnapshotTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.client = backend.app.test_client()
        self.now = datetime(2026, 12, 5, 10)
        self.epoch = self.now.timestamp()
        self.cache = {}
        self.stack.enter_context(patch.object(backend, "environment_cache", self.cache))
        self.stack.enter_context(patch.object(backend, "environment_locks", {}))
        self.stack.enter_context(patch.object(backend.location_store, "ensure_schema"))
        self.stack.enter_context(patch.object(backend.time, "time", return_value=self.epoch))
        self.query = self.stack.enter_context(patch.object(backend, "query"))
        self.update = self.stack.enter_context(patch.object(
            backend, "update_environment", side_effect=lambda place: backend.jsonify({"refreshed": place["MaDiaDiem"]})))
        self.saved = {"Manguon": 17, "DiaDiem": get_location("tphcm"),
                      "ThoiGian": self.now.isoformat(),
                      "DuLieu": {"PM25": None, "US_AQI": 75,
                                 "ThoiGianNguonKhongKhi": "2026-12-05T09:45:00+07:00",
                                 "TiengOn_ChiTiet": {"DoGanNhat": "2023-01-02T00:00:00Z"}}}

    def set_row(self, content, timestamp=None):
        self.query.return_value = [{"Manguon": 17, "ChiTiet": content,
                                    "ThoiGian": timestamp or self.now.isoformat()}]

    def refresh(self):
        return self.client.get("/api/capnhat?location=tphcm")

    def assert_refreshes(self):
        self.cache.clear()
        self.update.reset_mock()
        response = self.refresh()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {"refreshed": "tphcm"})
        self.update.assert_called_once_with(get_location("tphcm"))
        self.assertEqual(self.cache, {})

    def test_recent_snapshot_is_reused_without_changing_source_values_or_times(self):
        self.set_row(json.dumps(self.saved))
        for _ in range(2):
            response = self.refresh()
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.get_json(), self.saved)
        self.query.assert_called_once()
        self.update.assert_not_called()
        self.assertEqual(self.cache["tphcm"], {"time": self.epoch, "result": self.saved})

    def test_snapshot_must_belong_to_the_sql_measurement_that_stores_it(self):
        self.set_row(json.dumps({**self.saved, "Manguon": 18}))
        self.assert_refreshes()

    def test_invalid_measurement_ids_are_not_reused_from_sql_or_memory(self):
        for identifier in (None, True, False, 0, -1, 17.0, "17", [], {}, 2147483648):
            for memory in (False, True):
                with self.subTest(identifier=identifier, memory=memory):
                    self.update.reset_mock()
                    saved = {**self.saved, "Manguon": identifier}
                    if memory:
                        self.cache["tphcm"] = {"time": self.epoch, "result": saved}
                        self.query.reset_mock()
                        self.set_row(json.dumps(self.saved))
                        self.assertEqual(self.refresh().get_json(), self.saved)
                        self.query.assert_called_once()
                        self.update.assert_not_called()
                    else:
                        self.set_row(json.dumps(saved))
                        self.assert_refreshes()

    def test_largest_sql_int_measurement_id_remains_reusable(self):
        saved = {**self.saved, "Manguon": 2147483647}
        self.set_row(json.dumps(saved))
        self.query.return_value[0]["Manguon"] = saved["Manguon"]
        self.assertEqual(self.refresh().get_json(), saved)
        self.update.assert_not_called()

    def test_broken_json_or_wrong_top_level_types_are_not_cached(self):
        for content in (None, "{", "null", "[]", '"text"', "12", "true"):
            with self.subTest(content=content):
                self.set_row(content)
                self.assert_refreshes()

    def test_nonfinite_saved_values_are_refreshed_instead_of_returning_invalid_json(self):
        for value in ("NaN", "Infinity", "-Infinity", "1e999"):
            for field in ("PM25", "TiengOn_ChiTiet"):
                with self.subTest(value=value, field=field):
                    reading = "PLACEHOLDER" if field == "PM25" else {"value": "PLACEHOLDER"}
                    saved = {**self.saved, "DuLieu": {field: reading}}
                    self.set_row(json.dumps(saved).replace('"PLACEHOLDER"', value))
                    self.assert_refreshes()

    def test_excessively_nested_saved_json_is_refreshed_without_a_500(self):
        depth = max(5000, sys.getrecursionlimit() * 2)
        self.set_row("[" * depth + "0" + "]" * depth)
        self.assert_refreshes()

    def test_wrong_place_and_invalid_nested_objects_are_not_reused(self):
        cases = [{}, {**self.saved, "DiaDiem": get_location("hanoi")}]
        for field in ("DiaDiem", "DuLieu"):
            cases.extend({**self.saved, field: value} for value in (None, [], "wrong", 3))
        for saved in cases:
            with self.subTest(saved=saved):
                self.set_row(json.dumps(saved))
                self.assert_refreshes()

    def test_sql_snapshot_with_malformed_alerts_or_analysis_is_refreshed(self):
        for fields in ({"CanhBao": {}}, {"CanhBao": [None]}, {"CanhBao": ["PM2.5"]},
                       {"PhanTich": []}, {"PhanTich": "Tốt"}):
            with self.subTest(fields=fields):
                self.set_row(json.dumps({**self.saved, **fields}))
                self.assert_refreshes()

    def test_memory_snapshot_with_malformed_alerts_or_analysis_uses_sql(self):
        self.set_row(json.dumps(self.saved))
        for fields in ({"CanhBao": [False]}, {"PhanTich": []}):
            with self.subTest(fields=fields):
                self.cache["tphcm"] = {"time": self.epoch, "result": {**self.saved, **fields}}
                self.query.reset_mock()
                self.assertEqual(self.refresh().get_json(), self.saved)
                self.query.assert_called_once()
                self.update.assert_not_called()
                self.assertEqual(self.cache["tphcm"]["result"], self.saved)

    def test_optional_alerts_and_analysis_keep_saved_values(self):
        for fields in ({"CanhBao": None, "PhanTich": None}, {"CanhBao": []},
                       {"CanhBao": [{"LoaiCanhBao": "PM2.5", "MucDo": "Cao"}],
                        "PhanTich": {"KetQua": "Trung bình"}}):
            with self.subTest(fields=fields):
                saved = {**self.saved, **fields}
                self.cache.clear()
                self.query.reset_mock()
                self.set_row(json.dumps(saved))
                self.assertEqual(self.refresh().get_json(), saved)
                self.assertEqual(self.refresh().get_json(), saved)
                self.query.assert_called_once()
                self.update.assert_not_called()

    def test_bad_saved_time_does_not_turn_into_a_client_error(self):
        for timestamp in (None, "bad", "2026-99-05", [], 123):
            with self.subTest(timestamp=timestamp):
                self.query.return_value = [{"ChiTiet": json.dumps(self.saved), "ThoiGian": timestamp}]
                self.assert_refreshes()

    def test_future_and_expired_snapshots_are_not_marked_fresh(self):
        for seconds in (1, -backend.API_REFRESH_SECONDS, -86400):
            with self.subTest(seconds=seconds):
                self.set_row(json.dumps(self.saved), (self.now + timedelta(seconds=seconds)).isoformat())
                self.assert_refreshes()

    def test_aware_saved_time_uses_its_original_offset(self):
        timestamp = datetime.fromtimestamp(self.epoch, timezone.utc).isoformat()
        self.set_row(json.dumps(self.saved), timestamp)
        self.assertEqual(self.refresh().get_json(), self.saved)
        self.update.assert_not_called()
        self.assertEqual(self.cache["tphcm"]["time"], self.epoch)

    def test_recent_container_time_does_not_make_invalid_snapshot_time_fresh(self):
        timestamps = [None, "bad", "2026-12-05", [], True, 123]
        timestamps.extend((self.now + timedelta(seconds=seconds)).isoformat()
                          for seconds in (1, -backend.API_REFRESH_SECONDS, -86400))
        for memory in (False, True):
            for timestamp in timestamps:
                with self.subTest(memory=memory, timestamp=timestamp):
                    bad = {**self.saved, "ThoiGian": timestamp}
                    self.cache.clear()
                    self.query.reset_mock()
                    self.update.reset_mock()
                    if memory:
                        self.cache["tphcm"] = {"time": self.epoch, "result": bad}
                        self.set_row(json.dumps(self.saved))
                        self.assertEqual(self.refresh().get_json(), self.saved)
                        self.query.assert_called_once()
                        self.update.assert_not_called()
                    else:
                        self.set_row(json.dumps(bad))
                        self.assert_refreshes()

    def test_recent_snapshot_keeps_its_own_time_and_historical_source_clocks(self):
        timestamp = datetime.fromtimestamp(self.epoch - 599, timezone.utc).isoformat()
        saved = {**self.saved, "ThoiGian": timestamp}
        for memory in (False, True):
            with self.subTest(memory=memory):
                self.cache.clear()
                self.set_row(json.dumps(saved))
                if memory:
                    self.cache["tphcm"] = {"time": self.epoch, "result": saved}
                self.assertEqual(self.refresh().get_json(), saved)
                self.update.assert_not_called()

    def test_old_snapshot_body_does_not_hide_a_refresh_failure(self):
        saved = {**self.saved, "ThoiGian": "2023-01-02T09:00:00"}
        self.cache["tphcm"] = {"time": self.epoch, "result": saved}
        self.set_row(json.dumps(saved))
        self.update.side_effect = lambda place: (backend.jsonify({"loi": "Nguồn chưa sẵn sàng"}), 502)
        self.assertEqual(self.refresh().status_code, 502)
        self.update.assert_called_once_with(get_location("tphcm"))

    def test_future_memory_cache_is_not_reused_after_clock_moves_back(self):
        for seconds in (1, backend.API_REFRESH_SECONDS, 86400):
            with self.subTest(seconds=seconds):
                self.update.reset_mock()
                self.cache["tphcm"] = {"time": self.epoch + seconds, "result": self.saved}
                self.query.return_value = []
                response = self.refresh()
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.get_json(), {"refreshed": "tphcm"})
                self.update.assert_called_once_with(get_location("tphcm"))

    def test_future_memory_cache_can_fall_back_to_a_recent_sql_snapshot(self):
        self.cache["tphcm"] = {"time": self.epoch + 60, "result": {"Manguon": 999}}
        self.set_row(json.dumps(self.saved))
        self.assertEqual(self.refresh().get_json(), self.saved)
        self.query.assert_called_once()
        self.update.assert_not_called()
        self.assertEqual(self.cache["tphcm"]["time"], self.epoch)

    def test_future_memory_cache_does_not_hide_a_refresh_failure(self):
        self.cache["tphcm"] = {"time": self.epoch + 60, "result": self.saved}
        self.query.return_value = []
        self.update.side_effect = lambda place: (backend.jsonify({"loi": "Nguồn chưa sẵn sàng"}), 502)
        self.assertEqual(self.refresh().status_code, 502)
        self.update.assert_called_once()

    def test_memory_cache_at_the_current_time_remains_reusable(self):
        self.cache["tphcm"] = {"time": self.epoch, "result": self.saved}
        self.assertEqual(self.refresh().get_json(), self.saved)
        self.query.assert_not_called()
        self.update.assert_not_called()

    def test_invalid_memory_cache_falls_back_to_the_saved_place_snapshot(self):
        invalid = [None, [], "bad", 12, {}, {"time": self.epoch},
                   {"time": self.epoch, "result": None},
                   {"time": self.epoch, "result": {**self.saved, "DiaDiem": get_location("hanoi")}},
                   {"time": self.epoch, "result": {**self.saved, "DuLieu": []}}]
        invalid.extend({"time": stamp, "result": self.saved}
                       for stamp in (None, [], {}, "bad", True, float("nan"), float("inf"), 10**400))
        invalid.extend({"time": self.epoch, "result": {**self.saved, "DuLieu": {"PM25": value}}}
                       for value in (float("nan"), float("inf"), -float("inf")))
        for entry in invalid:
            with self.subTest(entry=entry):
                self.cache["tphcm"] = entry
                self.query.reset_mock()
                self.set_row(json.dumps(self.saved))
                response = self.refresh()
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.get_json(), self.saved)
                self.query.assert_called_once()
                self.update.assert_not_called()
                self.assertEqual(self.cache["tphcm"]["result"], self.saved)

    def test_invalid_memory_without_a_saved_snapshot_refreshes_the_requested_place(self):
        self.cache["tphcm"] = {"time": self.epoch, "result": {"DiaDiem": get_location("hanoi")}}
        self.query.return_value = []
        response = self.refresh()
        self.assertEqual(response.get_json(), {"refreshed": "tphcm"})
        self.update.assert_called_once_with(get_location("tphcm"))

    def test_invalid_memory_does_not_hide_a_source_failure(self):
        self.cache["tphcm"] = {"time": self.epoch, "result": []}
        self.query.return_value = []
        self.update.side_effect = lambda place: (backend.jsonify({"loi": "Nguồn chưa sẵn sàng"}), 502)
        self.assertEqual(self.refresh().status_code, 502)
        self.update.assert_called_once_with(get_location("tphcm"))

    def test_sql_failure_still_returns_503_without_refreshing(self):
        self.query.side_effect = pyodbc.Error("private connection details")
        with patch.object(backend.app.logger, "exception"):
            response = self.refresh()
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("private", response.get_data(as_text=True))
        self.update.assert_not_called()

    def test_invalid_reading_types_and_ranges_are_not_reused_from_sql_or_memory(self):
        fields = ('PM25', 'PM10', 'CO', 'NO2', 'SO2', 'O3', 'US_AQI', 'NhietDo', 'DoAm', 'TiengOn')
        invalid = [(field, value) for field in fields for value in ('12', True, False, [], {}, 10**400)]
        invalid += [(field, -1) for field in fields if field not in ('NhietDo', 'TiengOn')]
        invalid += [('DoAm', 100.01)]
        for memory in (False, True):
            for field, value in invalid:
                with self.subTest(memory=memory, field=field, value=value):
                    bad = {**self.saved, 'DuLieu': {**self.saved['DuLieu'], field: value}}
                    self.cache.clear()
                    self.query.reset_mock()
                    self.update.reset_mock()
                    if memory:
                        self.cache['tphcm'] = {'time': self.epoch, 'result': bad}
                        self.set_row(json.dumps(self.saved))
                        self.assertEqual(self.refresh().get_json(), self.saved)
                        self.query.assert_called_once()
                        self.update.assert_not_called()
                    else:
                        self.set_row(json.dumps(bad))
                        self.assert_refreshes()

    def test_null_zero_and_valid_signed_readings_keep_values_and_source_clocks(self):
        for memory in (False, True):
            for humidity in (None, 0, 100):
                with self.subTest(memory=memory, humidity=humidity):
                    saved = {**self.saved, 'DuLieu': {**self.saved['DuLieu'], 'PM25': 0,
                             'PM10': None, 'US_AQI': 0, 'DoAm': humidity, 'NhietDo': -3.5, 'TiengOn': -1}}
                    self.cache.clear()
                    self.query.reset_mock()
                    self.set_row(json.dumps(saved))
                    if memory:
                        self.cache['tphcm'] = {'time': self.epoch, 'result': saved}
                    self.assertEqual(self.refresh().get_json(), saved)
                    self.assertEqual(self.query.call_count, 0 if memory else 1)
                    self.update.assert_not_called()


if __name__ == "__main__":
    unittest.main()
