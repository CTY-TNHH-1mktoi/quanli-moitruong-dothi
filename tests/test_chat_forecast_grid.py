"""Hourly forecasts require complete, unambiguous source samples (API mocked)."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
import unittest
from unittest.mock import patch

import chat_air_data as air
import chat_weather_data as weather
import chatbot
from location_catalog import get_location


class AirForecastGridTests(unittest.TestCase):
    start = datetime(2026, 12, 6, tzinfo=air.VN_TIME)

    def setUp(self):
        self.window = (self.start, self.start + timedelta(days=1))
        self.data = {"hourly": {
            "time": [(self.start + timedelta(hours=i)).isoformat() for i in range(24)],
            "us_aqi": [40] * 24,
        }}

    def test_duplicate_hour_cannot_change_daily_range_even_if_other_hours_are_complete(self):
        self.data["hourly"]["time"].append(self.data["hourly"]["time"][0])
        self.data["hourly"]["us_aqi"].append(999)
        self.assertEqual(air.forecast_aqi(self.data, self.window), [])

    def test_minute_second_and_fractional_samples_are_not_hourly_forecasts(self):
        for suffix in ("00:30:00+07:00", "00:00:01+07:00", "00:00:00.000001+07:00"):
            with self.subTest(suffix=suffix):
                data = deepcopy(self.data)
                data["hourly"]["time"][0] = "2026-12-06T" + suffix
                self.assertEqual(air.forecast_aqi(data, self.window), [])

    def test_out_of_order_hours_and_equivalent_utc_offsets_preserve_values(self):
        times = [(self.start + timedelta(hours=i)).astimezone(timezone.utc).isoformat()
                 for i in reversed(range(24))]
        self.data["hourly"] = {"time": times, "us_aqi": list(reversed(range(24)))}
        points = air.forecast_aqi(self.data, self.window)
        self.assertEqual([value for _, value in points], list(range(24)))
        self.assertEqual(points[0][0], self.start)

    def test_bad_array_shapes_and_missing_hours_return_no_forecast(self):
        for hourly in (None, [], {}, {"time": None, "us_aqi": []},
                       {"time": self.data["hourly"]["time"], "us_aqi": [40] * 23}):
            with self.subTest(hourly=hourly):
                self.assertEqual(air.forecast_aqi({"hourly": hourly}, self.window), [])
        self.data["hourly"]["time"][1] = "not-a-date"
        self.assertEqual(air.forecast_aqi(self.data, self.window), [])

    def test_date_without_clock_cannot_replace_the_midnight_sample(self):
        self.data["hourly"]["time"][0] = self.start.date().isoformat()
        self.assertEqual(air.forecast_aqi(self.data, self.window), [])

    def test_invalid_windows_do_not_summarize_partial_hours(self):
        for window in (None, (self.start, self.start),
                       (self.start, self.start + timedelta(minutes=90)),
                       (self.start.replace(tzinfo=None), self.window[1])):
            with self.subTest(window=window):
                self.assertEqual(air.forecast_aqi(self.data, window), [])

    def test_invalid_grid_reports_missing_forecast_without_model_or_current_aqi(self):
        self.data["hourly"]["time"].append(self.data["hourly"]["time"][0])
        self.data["hourly"]["us_aqi"].append(999)
        with patch.object(air, "local_now", return_value=self.start - timedelta(hours=12)), \
                patch.object(chatbot, "get_air_data", return_value=self.data), \
                patch.object(chatbot, "_load_runtime", side_effect=AssertionError("No model")):
            reply = chatbot.generate_reply("AQI ngày mai thế nào?", [], {
                "DiaDiem": get_location("hanoi"), "DuLieu": {"US_AQI": 12}})["reply"]
        self.assertIn("chưa lấy được dự báo", reply)
        self.assertNotIn("999", reply)
        self.assertNotIn("hiện là 12", reply)


class WeatherForecastGridTests(unittest.TestCase):
    start = datetime(2026, 12, 6, 5, tzinfo=air.VN_TIME)

    def setUp(self):
        self.window = (self.start, self.start + timedelta(hours=7))
        self.data = {"hourly": {
            "time": [(self.start + timedelta(hours=i)).isoformat() for i in range(7)],
            "temperature_2m": [-4, -3, -2, -1, 0, 1, 2],
            "relative_humidity_2m": [0, 10, 20, 30, 40, 50, 100],
        }}

    def test_fractional_hours_cannot_stand_in_for_the_missing_hour(self):
        self.data["hourly"]["time"][0] = "2026-12-06T05:00:00.000001+07:00"
        self.assertEqual(weather.forecast_weather(self.data, self.window, ["NhietDo"]), {})

    def test_weather_date_without_clock_does_not_become_a_midnight_forecast(self):
        start = self.start.replace(hour=0)
        window = (start, start + timedelta(hours=1))
        data = {"hourly": {"time": [start.date().isoformat()], "temperature_2m": [20]}}
        self.assertEqual(weather.forecast_weather(data, window, ["NhietDo"]), {})

    def test_ambiguous_duplicates_reject_weather_even_when_all_hours_exist(self):
        self.data["hourly"]["time"].append(self.data["hourly"]["time"][0])
        self.data["hourly"]["temperature_2m"].append(999)
        self.assertEqual(weather.forecast_weather(self.data, self.window, ["NhietDo"]), {})

    def test_unsorted_utc_hours_keep_weather_values_in_time_order(self):
        hourly = self.data["hourly"]
        hourly["time"] = [(self.start + timedelta(hours=i)).astimezone(timezone.utc).isoformat()
                          for i in reversed(range(7))]
        hourly["temperature_2m"].reverse()
        hourly["relative_humidity_2m"].reverse()
        self.assertEqual(weather.forecast_weather(self.data, self.window, ["NhietDo", "DoAm"]),
                         {"NhietDo": [-4, -3, -2, -1, 0, 1, 2], "DoAm": [0, 10, 20, 30, 40, 50, 100]})

    def test_malformed_requested_series_returns_missing_without_index_errors(self):
        for series in (None, "1234567", {}, [20] * 6, [20] * 8):
            with self.subTest(series=series):
                self.data["hourly"]["temperature_2m"] = series
                self.assertEqual(weather.forecast_weather(self.data, self.window, ["NhietDo"]), {})
        for hourly in (None, [], {"time": None}, {}):
            with self.subTest(hourly=hourly):
                self.assertEqual(weather.forecast_weather({"hourly": hourly}, self.window, ["DoAm"]), {})

    def test_single_field_forecast_does_not_require_an_unrequested_series(self):
        self.data["hourly"]["relative_humidity_2m"] = None
        self.assertEqual(weather.forecast_weather(self.data, self.window, ["NhietDo"]),
                         {"NhietDo": [-4, -3, -2, -1, 0, 1, 2]})
        self.assertEqual(weather.forecast_weather(self.data, self.window, ["NhietDo", "DoAm"]),
                         {"NhietDo": [-4, -3, -2, -1, 0, 1, 2]})


if __name__ == "__main__":
    unittest.main()
