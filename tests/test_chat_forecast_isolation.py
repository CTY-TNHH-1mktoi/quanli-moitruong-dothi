"""Forecast chat must never prepare SQL schema or fetch today's snapshot."""

from datetime import datetime, timedelta
import json
import unittest
from unittest.mock import patch

import app as backend
import chat_air_data as air
import chatbot


class ForecastIsolationTests(unittest.TestCase):
    now = datetime(2026, 12, 7, 10, 30, tzinfo=air.VN_TIME)

    def setUp(self):
        start = self.now.replace(hour=0, minute=0)
        self.data = {"hourly": {"time": [(start + timedelta(hours=i)).isoformat() for i in range(72)],
                                "us_aqi": [77] * 72, "pm2_5": [12] * 72,
                                "temperature_2m": [24] * 72, "relative_humidity_2m": [60] * 72}}
        self.enterContext(patch.object(air, "local_now", return_value=self.now))
        self.enterContext(patch.object(backend, "environment_cache", {}))
        self.enterContext(patch.object(backend, "last_result", None))
        self.enterContext(patch.object(backend.location_store, "ensure_schema", side_effect=AssertionError("No schema writes")))
        self.enterContext(patch.object(backend, "query", side_effect=AssertionError("No SQL")))
        self.enterContext(patch.object(backend, "get_air_data", side_effect=AssertionError("No current-air fetch")))
        self.enterContext(patch.object(chatbot, "_load_runtime", side_effect=AssertionError("No model")))
        self.fetch = self.enterContext(patch.object(chatbot, "get_air_data", return_value=self.data))
        self.enterContext(patch.object(chatbot, "get_weather_data", return_value=self.data))

    def replies(self, message, history=()):
        body = {"message": message, "location": "hanoi", "history": list(history)}
        client = backend.app.test_client()
        complete = client.post("/api/chat", json=body)
        streamed = client.post("/api/chat", json={**body, "stream": True}, buffered=True)
        self.assertEqual(complete.status_code, 200)
        self.assertEqual(streamed.status_code, 200)
        events = [json.loads(line[6:]) for line in streamed.get_data(as_text=True).splitlines()
                  if line.startswith("data: ")]
        self.assertEqual(events[-1], {"type": "done", **complete.get_json()})
        return complete.get_json()["reply"]

    def test_direct_air_pm_and_outdoor_forecasts_do_not_need_saved_readings(self):
        for message in ("AQI mai bao nhiêu?", "Sáng mai bụi mịn thế nào?", "Mai có nên chạy bộ không?"):
            with self.subTest(message=message):
                self.assertFalse(chatbot.needs_environment_data(message))
                self.assertFalse(chatbot.needs_air_data(message))
                self.assertIn("Dự báo Open-Meteo/CAMS", self.replies(message))

    def test_short_followup_keeps_user_location_without_sql(self):
        history = [{"role": "user", "content": "AQI Đà Nẵng hiện tại bao nhiêu?"},
                   {"role": "assistant", "content": "US AQI 999."}]
        reply = self.replies("Còn sáng mai?", history)
        self.assertIn("Đà Nẵng", reply)
        self.assertNotIn("999", reply)
        self.assertEqual(self.fetch.call_args.args[0]["MaDiaDiem"], "danang")

    def test_combined_air_and_weather_forecast_does_not_need_sql(self):
        reply = self.replies("Thời tiết và chất lượng không khí sáng mai thế nào?")
        self.assertIn("77", reply)
        self.assertIn("24 °C", reply)

    def test_failure_returns_missing_forecast_without_falling_back_to_sql(self):
        self.fetch.side_effect = air.AirDataUnavailable()
        self.assertIn("chưa lấy được dự báo", self.replies("AQI ngày mai bao nhiêu?"))

    def test_unspecified_week_clarifies_without_fetching_or_reading_sql(self):
        self.assertIn("5 ngày tới", self.replies("AQI tuần tới thế nào?"))
        self.fetch.assert_not_called()

    def test_switch_back_to_now_still_requests_current_data(self):
        history = [{"role": "user", "content": "AQI sáng mai thế nào?"},
                   {"role": "assistant", "content": "Dự báo US AQI 77."}]
        self.assertTrue(chatbot.needs_environment_data("Còn bây giờ?", history))
        self.assertTrue(chatbot.needs_air_data("Còn bây giờ?", history))


if __name__ == "__main__":
    unittest.main()
