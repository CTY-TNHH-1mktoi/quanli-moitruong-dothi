"""Mock provider responses; never call Open-Meteo, NoiseCapture or a model."""

from contextlib import ExitStack
from copy import deepcopy
import json
import sys
import unittest
from unittest.mock import MagicMock, patch

import requests

import app as backend
from location_catalog import get_location


class EnvironmentSourceTests(unittest.TestCase):
    def setUp(self):
        self.weather = {"current": {"temperature_2m": -3.5, "relative_humidity_2m": 0,
                                    "time": "2026-12-05T09:45:00+07:00"}}
        self.air = {"current": {"pm2_5": 15.7, "pm10": 30, "carbon_monoxide": 200,
                                "nitrogen_dioxide": 5, "sulphur_dioxide": 3, "ozone": 20,
                                "us_aqi": 0, "time": "2026-12-05T09:00:00+07:00"}}

    @staticmethod
    def response(payload):
        response = MagicMock()
        response.json.return_value = payload
        return response

    def fetch(self, weather=None, air=None):
        responses = [self.response(self.weather if weather is None else weather),
                     self.response(self.air if air is None else air)]
        with patch.object(backend.requests, "get", side_effect=responses), \
                patch.object(backend, "get_noise", return_value=None) as noise:
            readings = backend.fetch_environment(get_location("tphcm"))
        noise.assert_called_once_with(get_location("tphcm"))
        return readings

    def assert_upstream_rejected(self, responses):
        with ExitStack() as stack:
            stack.enter_context(patch.object(backend.requests, "get", side_effect=responses))
            noise = stack.enter_context(patch.object(backend, "get_noise"))
            connect = stack.enter_context(patch.object(backend, "get_conn"))
            predict = stack.enter_context(patch.object(backend, "predict_environment"))
            cache = {}
            stack.enter_context(patch.object(backend, "environment_cache", cache))
            stack.enter_context(patch.object(backend, "last_result", None))
            stack.enter_context(patch.object(backend, "last_api_time", 0))
            stack.enter_context(backend.app.test_request_context())
            response, status = backend.update_environment(get_location())
            self.assertEqual(status, 502)
            self.assertNotIn("private", response.get_data(as_text=True))
            self.assertEqual(cache, {})
            self.assertIsNone(backend.last_result)
            self.assertEqual(backend.last_api_time, 0)
            noise.assert_not_called()
            connect.assert_not_called()
            predict.assert_not_called()

    def test_valid_numbers_and_source_times_are_kept_exactly(self):
        readings = self.fetch()
        self.assertEqual(readings["NhietDo"], -3.5)
        self.assertEqual(readings["DoAm"], 0)
        self.assertEqual(readings["PM25"], 15.7)
        self.assertEqual(readings["US_AQI"], 0)
        self.assertEqual(readings["ThoiGianNguonThoiTiet"], self.weather["current"]["time"])
        self.assertEqual(readings["ThoiGianNguonKhongKhi"], self.air["current"]["time"])

    def test_invalid_source_times_remain_missing_without_losing_measurements(self):
        for timestamp in (None, "", "private-invalid-time", "2026-99-05T09:00", [], {}, True, 123, float("nan"),
                          "2026-12-05", "20261205", "2026-W49-6", "2026-12-05X09:45"):
            for source in ("weather", "air"):
                with self.subTest(source=source, timestamp=timestamp):
                    payload = deepcopy(self.weather if source == "weather" else self.air)
                    payload["current"]["time"] = timestamp
                    readings = self.fetch(**{source: payload})
                    field = "ThoiGianNguonThoiTiet" if source == "weather" else "ThoiGianNguonKhongKhi"
                    self.assertIsNone(readings[field])
                    self.assertEqual((readings["NhietDo"], readings["PM25"], readings["US_AQI"]), (-3.5, 15.7, 0))
                    json.dumps(readings, allow_nan=False)

    def test_source_time_offsets_and_historical_dates_are_preserved(self):
        for timestamp in ("2023-01-02T00:00:00Z", "2023-01-02T07:00:00+07:00", "2023-01-02T00:00:00"):
            with self.subTest(timestamp=timestamp):
                weather = {"current": {**self.weather["current"], "time": timestamp}}
                air = {"current": {**self.air["current"], "time": timestamp}}
                readings = self.fetch(weather=weather, air=air)
                self.assertEqual(readings["ThoiGianNguonThoiTiet"], timestamp)
                self.assertEqual(readings["ThoiGianNguonKhongKhi"], timestamp)

    def test_refresh_can_save_readings_when_source_time_is_nonfinite(self):
        weather = {"current": {**self.weather["current"], "time": float("nan")}}
        air = {"current": {**self.air["current"], "time": float("inf")}}
        conn = MagicMock()
        conn.__enter__.return_value = conn
        conn.cursor.return_value.fetchone.return_value = (17,)
        with patch.object(backend.requests, "get", side_effect=[self.response(weather), self.response(air)]), \
                patch.object(backend, "get_noise", return_value=None), \
                patch.object(backend, "get_conn", return_value=conn), \
                patch.object(backend, "predict_environment", return_value={"TrangThai": "mock"}), \
                patch.object(backend, "environment_cache", {}), \
                backend.app.test_request_context():
            response = backend.update_environment(get_location("tphcm"))
        self.assertEqual(response.status_code, 200)
        saved = json.loads(conn.cursor.return_value.execute.call_args.args[1])
        self.assertIsNone(saved["DuLieu"]["ThoiGianNguonThoiTiet"])
        self.assertIsNone(saved["DuLieu"]["ThoiGianNguonKhongKhi"])
        self.assertEqual(saved["DuLieu"]["PM25"], 15.7)
        conn.__exit__.assert_called_once_with(None, None, None)
        conn.close.assert_called_once_with()

    def test_missing_values_remain_none_without_an_aqi_estimate(self):
        for payload in ({"current": {}}, {"current": {"us_aqi": None, "pm2_5": 200}}):
            with self.subTest(payload=payload):
                readings = self.fetch(air=payload)
                self.assertIsNone(readings["US_AQI"])
                self.assertIsNone(readings["PM10"])
                analysis = backend.build_analysis(readings)
                self.assertEqual(analysis[0], "Chưa có dữ liệu")
                self.assertNotIn("AQI 25", analysis[1])
                self.assertEqual(readings["PM25"], payload["current"].get("pm2_5"))

    def test_wrong_top_level_or_current_types_return_502_before_writes(self):
        for payload in (None, [], "private", 12, {}, {"current": None}, {"current": []}, {"current": "private"}):
            for source in ("weather", "air"):
                with self.subTest(source=source, payload=payload):
                    responses = [self.response(payload)] if source == "weather" else [self.response(self.weather), self.response(payload)]
                    self.assert_upstream_rejected(responses)

    def test_invalid_numeric_values_in_every_field_return_502(self):
        for source, original in (("weather", self.weather), ("air", self.air)):
            for field in set(original["current"]) - {"time"}:
                for value in (True, "12.5", [], {}, float("nan"), float("inf"), -float("inf"), 10**400):
                    with self.subTest(source=source, field=field, value=value):
                        payload = deepcopy(original)
                        payload["current"][field] = value
                        responses = [self.response(payload)] if source == "weather" else [self.response(self.weather), self.response(payload)]
                        self.assert_upstream_rejected(responses)

    def test_bad_json_and_network_errors_return_502_without_exception_details(self):
        for source in ("weather", "air"):
            for failure in ("json", "http", "network"):
                with self.subTest(source=source, failure=failure):
                    response = self.response({})
                    if failure == "json":
                        response.json.side_effect = ValueError("private response body")
                    elif failure == "http":
                        response.raise_for_status.side_effect = requests.HTTPError("private server")
                    else:
                        response = requests.ConnectionError("private URL")
                    responses = [response] if source == "weather" else [self.response(self.weather), response]
                    self.assert_upstream_rejected(responses)

    def test_excessively_nested_provider_json_returns_502_before_writes(self):
        depth = max(5000, sys.getrecursionlimit() * 2)
        for source in ("weather", "air"):
            with self.subTest(source=source):
                response = requests.Response()
                response.status_code = 200
                response._content = b'[' * depth + b'"private"' + b']' * depth
                responses = ([response] if source == "weather" else
                             [self.response(self.weather), response])
                self.assert_upstream_rejected(responses)

    def test_negative_aqi_pollutants_and_humidity_are_rejected(self):
        for source, original in (("weather", self.weather), ("air", self.air)):
            for field in set(original["current"]) - {"time", "temperature_2m"}:
                with self.subTest(source=source, field=field):
                    payload = deepcopy(original)
                    payload["current"][field] = -1
                    responses = [self.response(payload)] if source == "weather" else [self.response(self.weather), self.response(payload)]
                    self.assert_upstream_rejected(responses)

    def test_humidity_above_100_returns_502_before_writes(self):
        for humidity in (100.01, 101, 999, 1e308):
            with self.subTest(humidity=humidity):
                weather = {"current": {**self.weather["current"], "relative_humidity_2m": humidity}}
                self.assert_upstream_rejected([self.response(weather)])

    def test_humidity_boundaries_and_missing_values_remain_usable(self):
        for humidity in (None, 0, 100):
            with self.subTest(humidity=humidity):
                weather = {"current": {**self.weather["current"], "relative_humidity_2m": humidity}}
                readings = self.fetch(weather=weather)
                self.assertEqual(readings["DoAm"], humidity)
                self.assertEqual(readings["NhietDo"], -3.5)
                self.assertEqual(readings["ThoiGianNguonThoiTiet"], self.weather["current"]["time"])

    def test_readings_that_overflow_sql_decimal_are_rejected_before_writes(self):
        for source, field, values in (
                ("air", "pm2_5", (9999.995, 10000, 1e308)),
                ("air", "pm10", (9999.995, 10000, 1e308)),
                ("weather", "temperature_2m", (999.995, 1000, 1e308, -999.995, -1000, -1e308))):
            for value in values:
                with self.subTest(source=source, field=field, value=value):
                    payload = deepcopy(self.weather if source == "weather" else self.air)
                    payload["current"][field] = value
                    responses = ([self.response(payload)] if source == "weather" else
                                 [self.response(self.weather), self.response(payload)])
                    self.assert_upstream_rejected(responses)

    def test_values_inside_sql_decimal_range_keep_the_original_precision(self):
        for temperature in (-999.994, 999.994):
            with self.subTest(temperature=temperature):
                weather = {"current": {**self.weather["current"], "temperature_2m": temperature}}
                air = {"current": {**self.air["current"], "pm2_5": 9999.994, "pm10": 9999.994}}
                readings = self.fetch(weather=weather, air=air)
                self.assertEqual(readings["NhietDo"], temperature)
                self.assertEqual(readings["PM25"], 9999.994)
                self.assertEqual(readings["PM10"], 9999.994)
                self.assertEqual(readings["ThoiGianNguonKhongKhi"], air["current"]["time"])

    def test_provider_aqi_takes_priority_over_pm_and_preserves_zero(self):
        for aqi, label in ((0, "Tốt"), (75, "Trung bình"), (125, "Kém"), (175, "Xấu"), (250, "Rất xấu"), (350, "Nguy hại")):
            with self.subTest(aqi=aqi):
                analysis = backend.build_analysis({"US_AQI": aqi, "PM25": 999})
                self.assertEqual(analysis[0], label)
                self.assertIn(f"AQI {aqi}", analysis[1])
                self.assertNotIn("999", analysis[1])


if __name__ == "__main__":
    unittest.main()
