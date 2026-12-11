"""Reject requests outside the configured local-day horizon before fetching."""
from datetime import datetime, timedelta, timezone
import json
import unittest
from unittest.mock import patch

import app as backend
import chat_air_data as air
import chatbot


class ForecastHorizonTests(unittest.TestCase):
    now = datetime(2026, 12, 11, 10, 30, tzinfo=air.VN_TIME)

    def setUp(self):
        self.enterContext(patch.object(air, "local_now", return_value=self.now))
        self.enterContext(patch.object(backend, "get_conn", side_effect=AssertionError("No SQL")))
        self.enterContext(patch.object(air.requests, "get", side_effect=AssertionError("No HTTP")))
        self.enterContext(patch.object(chatbot, "_load_runtime", side_effect=AssertionError("No model")))
        self.air_fetch = self.enterContext(patch.object(chatbot, "get_air_data", side_effect=air.AirDataUnavailable()))
        self.weather_fetch = self.enterContext(patch.object(chatbot, "get_weather_data", side_effect=chatbot.WeatherDataUnavailable()))

    def test_day_horizon_includes_today_and_four_more_local_dates(self):
        start, end = air.forecast_window("AQI 4 ngày nữa?")
        self.assertEqual(start, self.now.replace(hour=0, minute=0) + timedelta(days=4))
        self.assertEqual(end, start + timedelta(days=1))
        for text in ("AQI 5 ngày nữa?", "AQI 1000 ngày nữa?", "AQI 120 giờ nữa?"):
            with self.subTest(text=text):
                self.assertIsNone(air.forecast_window(text))

    def test_last_hour_is_included_but_the_first_hour_after_it_is_not(self):
        start, end = air.forecast_window("AQI 109 giờ nữa?")
        self.assertEqual(start, self.now.replace(hour=23, minute=0) + timedelta(days=4))
        self.assertEqual(end, start + timedelta(hours=1))
        self.assertIsNone(air.forecast_window("AQI 110 giờ nữa?"))
        self.assertEqual(air.forecast_window("AQI 109 giờ nữa?", self.now.astimezone(timezone.utc)),
                         (start, end))

    def test_passed_period_of_today_is_not_fetched_as_future(self):
        with patch.object(air, "local_now", return_value=self.now.replace(hour=20)):
            for topic in ("AQI", "Nhiệt độ"):
                with self.subTest(topic=topic):
                    message = topic + " sáng nay thế nào?"
                    self.assertIsNone(air.forecast_window(message))
                    reply = chatbot.generate_reply(message, [], {})["reply"]
                    self.assertIn("5 ngày tới", reply)
        self.air_fetch.assert_not_called()
        self.weather_fetch.assert_not_called()

    def test_unsupported_relative_day_and_next_weekend_are_clarified_without_sources(self):
        for message in ("AQI 5 ngày nữa?", "Nhiệt độ 6 ngày nữa?", "PM2.5 120 giờ nữa?"):
            with self.subTest(message=message):
                reply = chatbot.generate_reply(message, [], {"DuLieu": {"US_AQI": 999}})["reply"]
                self.assertIn("5 ngày tới", reply)
                self.assertNotIn("999", reply)
        with patch.object(air, "local_now", return_value=self.now.replace(day=12)):
            self.assertIsNone(air.forecast_window("AQI cuối tuần tới?"))
        self.air_fetch.assert_not_called()
        self.weather_fetch.assert_not_called()

    def test_json_and_sse_ask_for_supported_date_without_sql_api_or_model(self):
        client = backend.app.test_client()
        for message in ("AQI 5 ngày nữa?", "Thời tiết 120 giờ nữa?"):
            with self.subTest(message=message):
                body = {"message": message, "location": "hanoi"}
                complete = client.post("/api/chat", json=body)
                streamed = client.post("/api/chat", json={**body, "stream": True}, buffered=True)
                self.assertEqual(complete.status_code, 200)
                self.assertEqual(streamed.status_code, 200)
                self.assertIn("5 ngày tới", complete.get_json()["reply"])
                events = [json.loads(line[6:]) for line in streamed.get_data(as_text=True).splitlines()
                          if line.startswith("data: ")]
                self.assertEqual(events[-1], {"type": "done", **complete.get_json()})
        self.air_fetch.assert_not_called()
        self.weather_fetch.assert_not_called()


if __name__ == "__main__":
    unittest.main()
