"""Hourly forecasts require complete, unambiguous source samples (API mocked)."""

from copy import deepcopy
from datetime import datetime, timedelta
import unittest
from unittest.mock import patch

import chat_air_data as air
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
        times = [(self.start + timedelta(hours=i)).astimezone(air.timezone.utc).isoformat()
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


if __name__ == "__main__":
    unittest.main()
