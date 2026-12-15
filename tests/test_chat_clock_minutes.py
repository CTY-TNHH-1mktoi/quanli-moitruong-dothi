"""Keep complete minute tokens so malformed times cannot select a provider hour."""
from datetime import datetime
import json
import unittest
from unittest.mock import patch

import app as backend
import chat_air_data as air
import chatbot
from chat_time_context import explicit_clock, invalid_clock


class ClockMinuteTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(air, 'local_now', return_value=datetime(
            2026, 12, 13, 10, 30, tzinfo=air.VN_TIME)))
        self.enterContext(patch.object(backend, 'get_conn', side_effect=AssertionError('No SQL')))
        self.enterContext(patch.object(air.requests, 'get', side_effect=AssertionError('No HTTP')))
        self.enterContext(patch.object(chatbot, '_load_runtime', side_effect=AssertionError('No model')))
        self.air_fetch = self.enterContext(patch.object(chatbot, 'get_air_data', side_effect=AssertionError('No forecast')))
        self.weather_fetch = self.enterContext(patch.object(chatbot, 'get_weather_data', side_effect=AssertionError('No forecast')))

    def test_signed_fractional_and_second_parts_are_not_truncated(self):
        for clock in ('7h30:20', '7h 30 : 20', '07:30.5', '07:30,5',
                      '07:30 / 2', '7h-30', '7h +30', '7h − 30',
                      '7h 1 / 2', '7h 1 . 5', '7 / 2 giờ', '7.5:30'):
            with self.subTest(clock=clock):
                message = 'AQI mai lúc ' + clock + '?'
                self.assertTrue(invalid_clock(message))
                self.assertIsNone(explicit_clock(message))
                self.assertIsNone(air.forecast_window(message))

    def test_valid_minutes_with_spaces_keep_their_provider_hour(self):
        for clock in ('7h30', '7 giờ 30 phút', '07:30', '07 : 30'):
            with self.subTest(clock=clock):
                self.assertFalse(invalid_clock(clock))
                self.assertEqual(explicit_clock(clock), (7, 30))
                start, end = air.forecast_window('AQI mai lúc ' + clock + '?')
                self.assertEqual((start.hour, end.hour), (7, 8))

    def test_json_and_sse_clarify_before_reading_data_including_followups(self):
        history = [{'role': 'user', 'content': 'AQI Đà Nẵng mai lúc 19h bao nhiêu?'},
                   {'role': 'assistant', 'content': 'US AQI 999.'}]
        cases = [('AQI mai lúc 7h30:20?', []), ('Nhiệt độ mai lúc 07:30.5?', []),
                 ('Còn mai lúc 7h-30?', history), ('Còn độ ẩm mai lúc 7h 1 / 2?', history),
                 ('Còn Hà Nội mai lúc 7h30:20?', history)]
        client = backend.app.test_client()
        for message, turns in cases:
            with self.subTest(message=message):
                self.assertFalse(chatbot.needs_environment_data(message, turns))
                body = {'message': message, 'location': 'hanoi', 'history': turns}
                complete = client.post('/api/chat', json=body)
                streamed = client.post('/api/chat', json={**body, 'stream': True}, buffered=True)
                self.assertEqual(complete.status_code, 200)
                self.assertEqual(streamed.status_code, 200)
                self.assertEqual(complete.get_json()['reply'],
                                 'Bạn cho mình giờ hợp lệ từ 00:00 đến 23:59 nhé.')
                events = [json.loads(line[6:]) for line in streamed.get_data(as_text=True).splitlines()
                          if line.startswith('data: ')]
                self.assertEqual(events[-1], {'type': 'done', **complete.get_json()})
        self.air_fetch.assert_not_called()
        self.weather_fetch.assert_not_called()


if __name__ == '__main__':
    unittest.main()
