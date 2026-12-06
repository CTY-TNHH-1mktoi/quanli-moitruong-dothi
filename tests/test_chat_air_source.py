"""Validate the read-only chat air source using synthetic provider responses."""

from copy import deepcopy
from datetime import datetime
import unittest
from unittest.mock import Mock, patch

import requests

import chat_air_data as air
from location_catalog import get_location


class AirSourceTests(unittest.TestCase):
    def setUp(self):
        self.location = get_location("hanoi")
        self.now = datetime(2026, 12, 5, 10, 30, tzinfo=air.VN_TIME)
        self.payload = {
            "utc_offset_seconds": 25200,
            "current": {"time": "2026-12-05T10:00", "us_aqi": 0, "pm2_5": None, "pm10": 4.2},
            "current_units": {"us_aqi": "USAQI", "pm2_5": "μg/m³", "pm10": "μg/m³"},
            "hourly_units": {"us_aqi": "USAQI", "pm2_5": "μg/m³", "pm10": "μg/m³"},
            "hourly": {"time": ["2026-12-05T10:00"], "us_aqi": [0], "pm2_5": [None], "pm10": [4.2]},
        }
        self.cache = {}
        for patcher in (patch.object(air, "_cache", self.cache),
                        patch.object(air, "local_now", return_value=self.now)):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.response = Mock()
        provider = patch.object(air.requests, "get", return_value=self.response)
        self.fetch = provider.start()
        self.addCleanup(provider.stop)

    def read(self, payload):
        self.response.json.return_value = payload
        return air.get_air_data(self.location)

    def test_units_zero_missing_pm_and_source_time_survive_without_conversion(self):
        result = self.read(self.payload)
        self.assertEqual(result["current"], self.payload["current"])
        self.assertEqual(result["hourly"], self.payload["hourly"])
        self.assertEqual(result["current_units"], self.payload["current_units"])
        self.assertEqual(result["hourly_units"], self.payload["hourly_units"])
        self.assertEqual(result["MaDiaDiem"], "hanoi")
        self.assertNotEqual(result["LayLuc"], result["current"]["time"])

    def test_both_micro_symbols_are_accepted_without_changing_concentrations(self):
        for symbol in ("μg/m³", "µg/m³"):
            with self.subTest(unit=symbol):
                self.cache.clear()
                payload = deepcopy(self.payload)
                for section in ("current_units", "hourly_units"):
                    payload[section]["pm2_5"] = payload[section]["pm10"] = symbol
                self.assertEqual(self.read(payload)["current"]["pm10"], 4.2)

    def test_missing_wrong_or_non_object_units_are_rejected_before_caching(self):
        for section in ("current_units", "hourly_units"):
            for units in (None, [], {}, {**self.payload[section], "us_aqi": "EAQI"},
                          {**self.payload[section], "pm2_5": "mg/m³"},
                          {**self.payload[section], "pm10": "USAQI"}):
                with self.subTest(section=section, units=units):
                    payload = deepcopy(self.payload)
                    payload[section] = units
                    with self.assertRaises(air.AirDataUnavailable):
                        self.read(payload)
                    self.assertEqual(self.cache, {})

    def test_malformed_requested_arrays_are_rejected_but_null_values_are_preserved(self):
        for field in ("us_aqi", "pm2_5", "pm10"):
            for series in (None, "0", [], [1, 2]):
                with self.subTest(field=field, series=series):
                    payload = deepcopy(self.payload)
                    payload["hourly"][field] = series
                    with self.assertRaises(air.AirDataUnavailable):
                        self.read(payload)
                    self.assertEqual(self.cache, {})

    def test_failed_payload_is_retried_instead_of_cached(self):
        bad = deepcopy(self.payload)
        bad["current_units"]["us_aqi"] = "μg/m³"
        with self.assertRaises(air.AirDataUnavailable):
            self.read(bad)
        self.assertEqual(self.read(self.payload)["current"]["us_aqi"], 0)
        self.assertEqual(self.fetch.call_count, 2)

    def test_provider_errors_have_a_fixed_message_and_do_not_enter_cache(self):
        for payload in ([], {"error": True}, {**self.payload, "utc_offset_seconds": 0}):
            with self.subTest(payload=payload):
                with self.assertRaises(air.AirDataUnavailable):
                    self.read(payload)
                self.assertEqual(self.cache, {})
        self.response.raise_for_status.side_effect = requests.HTTPError("upstream diagnostic")
        with self.assertRaises(air.AirDataUnavailable) as error:
            self.read(self.payload)
        self.assertNotIn("upstream diagnostic", str(error.exception))
        self.assertEqual(self.cache, {})


if __name__ == "__main__":
    unittest.main()
