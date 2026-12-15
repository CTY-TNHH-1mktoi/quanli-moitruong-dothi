"""A changed reading/place must not turn an unresolved time into a forecast."""
from copy import deepcopy
from datetime import datetime, timedelta
import json
import unittest
from unittest.mock import patch

import app as backend
import chat_air_data as air
import chatbot
from location_catalog import named_location


class PendingTimeContextTests(unittest.TestCase):
    now = datetime(2026, 12, 16, 10, 30, tzinfo=air.VN_TIME)

    def setUp(self):
        self.enterContext(patch.object(air, 'local_now', return_value=self.now))
        self.enterContext(patch.object(backend, 'get_conn', side_effect=AssertionError('No SQL')))
        self.enterContext(patch.object(backend.location_store, 'ensure_schema', side_effect=AssertionError('No schema')))
        self.enterContext(patch.object(air.requests, 'get', side_effect=AssertionError('No HTTP')))
        self.enterContext(patch.object(chatbot, '_load_runtime', side_effect=AssertionError('No model')))
        self.air_fetch = self.enterContext(patch.object(chatbot, 'get_air_data', side_effect=AssertionError('No forecast')))
        self.weather_fetch = self.enterContext(patch.object(chatbot, 'get_weather_data', side_effect=AssertionError('No forecast')))

    def assert_clarifies(self, message, history, expected):
        self.assertFalse(chatbot.needs_environment_data(message, history))
        self.assertFalse(chatbot.needs_air_data(message, history))
        client = backend.app.test_client()
        body = {'message': message, 'history': history, 'location': 'hanoi'}
        complete = client.post('/api/chat', json=body)
        streamed = client.post('/api/chat', json={**body, 'stream': True}, buffered=True)
        self.assertEqual(complete.status_code, 200)
        self.assertEqual(streamed.status_code, 200)
        reply = complete.get_json()['reply']
        self.assertIn(expected, reply)
        self.assertNotIn('999', reply)
        events = [json.loads(line[6:]) for line in streamed.get_data(as_text=True).splitlines()
                  if line.startswith('data: ')]
        self.assertEqual(events[-1], {'type': 'done', **complete.get_json()})
        return reply

    def test_metric_and_place_changes_keep_invalid_or_multiple_times_in_json_and_sse(self):
        cases = [
            ('mai lúc 7h300', 'Còn độ ẩm?', 'giờ hợp lệ'),
            ('mai từ 7h đến 9h', 'Còn độ ẩm?', 'một giờ cụ thể hoặc một buổi'),
            ('mai lúc 07:30.5', 'Còn Hà Nội?', 'giờ hợp lệ'),
            ('-2 giờ nữa', 'Còn Hà Nội?', '5 ngày tới'),
            ('−2 giờ nữa', 'Còn nhiệt độ?', '5 ngày tới'),
            ('1,5 giờ nữa', 'Còn Hà Nội?', '5 ngày tới'),
            ('1 / 2 giờ nữa', 'Còn độ ẩm?', '5 ngày tới'),
            ('mai 7h–9h', 'Còn Hà Nội?', 'một giờ cụ thể hoặc một buổi'),
        ]
        for time, message, expected in cases:
            with self.subTest(time=time, message=message):
                question = 'AQI Đà Nẵng ' + time + '?'
                initial = self.assert_clarifies(question, [], expected)
                history = [{'role': 'user', 'content': question},
                           {'role': 'assistant', 'content': initial}]
                original = deepcopy(history)
                self.assert_clarifies(message, history, expected)
                self.assertEqual(history, original)
        self.air_fetch.assert_not_called()
        self.weather_fetch.assert_not_called()

    def test_pending_clock_survives_another_followup_and_accepts_a_complete_correction(self):
        question = 'AQI Đà Nẵng mai lúc 07:30.5?'
        initial = self.assert_clarifies(question, [], 'giờ hợp lệ')
        history = [{'role': 'user', 'content': question},
                   {'role': 'assistant', 'content': initial}]
        reply = self.assert_clarifies('Còn độ ẩm?', history, 'giờ hợp lệ')
        history += [{'role': 'user', 'content': 'Còn độ ẩm?'},
                    {'role': 'assistant', 'content': reply}]
        self.assert_clarifies('Còn Hà Nội?', history, 'giờ hợp lệ')
        resolved = chatbot._dialogue_question('Còn độ ẩm ngày mai lúc 9h?', history)
        start = (self.now + timedelta(days=1)).replace(hour=9, minute=0)
        self.assertEqual(air.forecast_window(resolved), (start, start + timedelta(hours=1)))
        self.assertEqual(named_location(resolved)['MaDiaDiem'], 'danang')
        self.assertNotIn('07:30.5', resolved)
        self.air_fetch.assert_not_called()
        self.weather_fetch.assert_not_called()


if __name__ == '__main__':
    unittest.main()
