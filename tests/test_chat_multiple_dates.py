"""A question with several dates must not use just one day's readings."""
from copy import deepcopy
from datetime import datetime, timedelta
import json
import unittest
from unittest.mock import patch

import app as backend
import chat_air_data as air
import chatbot
from chat_scope import is_time_followup


class MultipleDateTests(unittest.TestCase):
    now = datetime(2026, 12, 14, 10, 30, tzinfo=air.VN_TIME)

    def setUp(self):
        self.enterContext(patch.object(air, 'local_now', return_value=self.now))
        self.enterContext(patch.object(backend, 'get_conn', side_effect=AssertionError('No SQL')))
        self.enterContext(patch.object(backend.location_store, 'ensure_schema', side_effect=AssertionError('No schema')))
        self.enterContext(patch.object(air.requests, 'get', side_effect=AssertionError('No HTTP')))
        self.enterContext(patch.object(chatbot, '_load_runtime', side_effect=AssertionError('No model')))
        self.air_fetch = self.enterContext(patch.object(chatbot, 'get_air_data', side_effect=AssertionError('No forecast')))
        self.weather_fetch = self.enterContext(patch.object(chatbot, 'get_weather_data', side_effect=AssertionError('No forecast')))

    def test_several_dates_do_not_select_one_day(self):
        for text in ('hôm nay và mai', 'ngày mai hay ngày kia', 'từ mai đến ngày kia',
                     'mai hoặc cuối tuần', 'ngay mai va ngay kia', 'mai và mai'):
            with self.subTest(text=text):
                self.assertIsNone(air.forecast_window('AQI ' + text + '?'))

    def test_followups_keep_the_complete_request_and_do_not_inherit_an_old_clock(self):
        history = [{'role': 'user', 'content': 'AQI Đà Nẵng mai lúc 19h?'},
                   {'role': 'assistant', 'content': 'US AQI 999.'}]
        original = deepcopy(history)
        for message in ('Còn mai hay ngày kia?', 'Còn Hà Nội từ mai đến ngày kia?'):
            with self.subTest(message=message):
                self.assertTrue(is_time_followup(message))
                self.assertEqual(chatbot._dialogue_question(message, history), message)
        self.assertEqual(history, original)
        self.assertFalse(is_time_followup('Nấu cơm hôm nay hay mai?'))
        self.assertIsNone(chatbot._consultation_reply('Nấu cơm hôm nay hay mai?', []))

    def test_one_day_and_plant_names_still_work(self):
        start = self.now.replace(hour=0, minute=0) + timedelta(days=1)
        for message in ('AQI ngày mai?', 'AQI mai ở vườn cây mai?', 'AQI mai ở vườn hoa mai?'):
            with self.subTest(message=message):
                self.assertEqual(air.forecast_window(message), (start, start + timedelta(days=1)))

    def test_json_sse_clarify_dates_before_any_source_or_model(self):
        single = [{'role': 'user', 'content': 'AQI Đà Nẵng mai lúc 19h?'},
                  {'role': 'assistant', 'content': 'US AQI 999.'}]
        combined = [{'role': 'user', 'content': 'Thời tiết và AQI Đà Nẵng mai?'},
                    {'role': 'assistant', 'content': '99 °C, US AQI 999.'}]
        cases = [('AQI hôm nay và mai?', []), ('Nhiệt độ mai hay ngày kia?', []),
                 ('Thời tiết và AQI từ mai đến ngày kia?', []),
                 ('Còn mai hay ngày kia?', single), ('Còn Hà Nội mai hay ngày kia?', single),
                 ('Còn độ ẩm mai hay ngày kia?', single), ('Còn mai hay ngày kia?', combined)]
        client = backend.app.test_client()
        for message, history in cases:
            with self.subTest(message=message, combined=history == combined):
                self.assertFalse(chatbot.needs_environment_data(message, history))
                body = {'message': message, 'history': history, 'location': 'hanoi'}
                complete = client.post('/api/chat', json=body)
                streamed = client.post('/api/chat', json={**body, 'stream': True}, buffered=True)
                self.assertEqual(complete.status_code, 200)
                self.assertEqual(streamed.status_code, 200)
                self.assertIn('chọn giúp mình một ngày', complete.get_json()['reply'])
                self.assertNotIn('999', complete.get_json()['reply'])
                events = [json.loads(line[6:]) for line in streamed.get_data(as_text=True).splitlines()
                          if line.startswith('data: ')]
                self.assertEqual(events[-1], {'type': 'done', **complete.get_json()})
        self.air_fetch.assert_not_called()
        self.weather_fetch.assert_not_called()


if __name__ == '__main__':
    unittest.main()
