"""Malformed provider clocks cannot overflow or silently become whole hours."""
from copy import deepcopy
from datetime import datetime, timedelta
import json
import unittest
from unittest.mock import patch

import app as backend
import chat_air_data as air
import chat_weather_data as weather
import chatbot


class TimestampLimitTests(unittest.TestCase):
    now = datetime(2026, 12, 10, 10, 30, tzinfo=air.VN_TIME)

    def data(self):
        start = self.now.replace(hour=0, minute=0) + timedelta(days=1)
        return {"hourly": {
            "time": [(start + timedelta(hours=i)).isoformat() for i in range(24)],
            "us_aqi": [42] * 24, "temperature_2m": [-2] * 24}}

    def test_extreme_offsets_do_not_crash_either_forecast_reader(self):
        window = air.forecast_window("AQI mai?", self.now)
        for stamp in ("9999-12-31T23:00-12:00", "0001-01-01T00:00+14:00"):
            with self.subTest(stamp=stamp):
                data = self.data()
                data["hourly"]["time"][0] = stamp
                self.assertEqual(air.forecast_aqi(data, window), [])
                self.assertEqual(weather.forecast_weather(data, window, ["NhietDo"]), {})

    def test_fraction_beyond_microseconds_cannot_be_truncated_to_midnight(self):
        window = air.forecast_window("AQI mai?", self.now)
        data = self.data()
        data["hourly"]["time"][0] = "2026-12-11T00:00:00.0000001+07:00"
        original = deepcopy(data)
        self.assertEqual(air.forecast_aqi(data, window), [])
        self.assertEqual(weather.forecast_weather(data, window, ["NhietDo"]), {})
        self.assertEqual(data, original)

    def test_invalid_extra_clock_does_not_discard_an_otherwise_complete_day(self):
        window = air.forecast_window("AQI mai?", self.now)
        data = self.data()
        data["hourly"]["time"].append("9999-12-31T23:00-12:00")
        data["hourly"]["us_aqi"].append(999)
        self.assertEqual([v for _, v in air.forecast_aqi(data, window)], [42] * 24)

    def test_json_and_sse_report_missing_instead_of_clock_conversion_error(self):
        data = self.data()
        data["hourly"]["time"][0] = "9999-12-31T23:00-12:00"
        with patch.object(air, "local_now", return_value=self.now), \
                patch.object(chatbot, "get_air_data", return_value=data), \
                patch.object(chatbot, "get_weather_data", return_value=data), \
                patch.object(backend, "get_conn", side_effect=AssertionError("No SQL")), \
                patch.object(chatbot, "_load_runtime", side_effect=AssertionError("No model")):
            client = backend.app.test_client()
            for message in ("AQI mai bao nhiêu?", "Nhiệt độ mai bao nhiêu?"):
                with self.subTest(message=message):
                    body = {"message": message, "location": "hanoi"}
                    complete = client.post("/api/chat", json=body)
                    streamed = client.post("/api/chat", json={**body, "stream": True}, buffered=True)
                    self.assertEqual(complete.status_code, 200)
                    self.assertEqual(streamed.status_code, 200)
                    self.assertIn("chưa lấy được", complete.get_json()["reply"])
                    events = [json.loads(line[6:]) for line in streamed.get_data(as_text=True).splitlines()
                              if line.startswith("data: ")]
                    self.assertEqual(events[-1], {"type": "done", **complete.get_json()})


if __name__ == "__main__":
    unittest.main()
