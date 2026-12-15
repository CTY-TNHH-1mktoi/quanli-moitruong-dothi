"""Several named periods cannot silently become one morning/evening forecast."""
from datetime import datetime, timedelta
import json
import unittest
import unicodedata
from unittest.mock import patch

import app as backend
import chat_air_data as air
import chatbot
from chat_scope import is_time_followup


class MultipleDayPeriodTests(unittest.TestCase):
    now = datetime(2026, 12, 14, 10, 30, tzinfo=air.VN_TIME)

    def setUp(self):
        self.enterContext(patch.object(air, 'local_now', return_value=self.now))
        self.enterContext(patch.object(backend, 'get_conn', side_effect=AssertionError('No SQL')))
        self.enterContext(patch.object(backend.location_store, 'ensure_schema', side_effect=AssertionError('No schema')))
        self.enterContext(patch.object(air.requests, 'get', side_effect=AssertionError('No HTTP')))
        self.enterContext(patch.object(chatbot, '_load_runtime', side_effect=AssertionError('No model')))
        self.air_fetch = self.enterContext(patch.object(chatbot, 'get_air_data', side_effect=AssertionError('No forecast')))
        self.weather_fetch = self.enterContext(patch.object(chatbot, 'get_weather_data', side_effect=AssertionError('No forecast')))

    def test_multiple_periods_do_not_select_the_last_period_next_to_the_day(self):
        for periods in ('sáng và chiều mai', 'từ sáng đến tối mai', 'sáng mai hay chiều',
                        'mai vào buổi trưa hoặc buổi tối', 'sang va chieu mai',
                        'sáng và sáng mai'):
            with self.subTest(periods=periods):
                self.assertIsNone(air.forecast_window('AQI ' + periods + '?'))
        self.assertTrue(is_time_followup(unicodedata.normalize('NFD', 'Còn sáng và chiều mai?')))

    def test_single_period_clock_and_ordinary_words_keep_their_meaning(self):
        start = self.now.replace(hour=5, minute=0) + timedelta(days=1)
        for message in ('AQI sáng mai?', 'Tôi xem AQI sáng mai?', 'toi xem AQI sang mai?',
                        'Tôi đổi sang độ ẩm sáng mai?', 'Ánh sáng ảnh hưởng AQI sáng mai?'):
            with self.subTest(message=message):
                self.assertEqual(air.forecast_window(message), (start, start.replace(hour=12)))
        for message in ('AQI sáng mai lúc 7h30?', 'AQI mai lúc 7 giờ sáng?'):
            with self.subTest(message=message):
                self.assertEqual(air.forecast_window(message),
                                 (start.replace(hour=7), start.replace(hour=8)))
        self.assertIsNotNone(air.forecast_window('toi xem AQI cuoi tuan toi?', self.now + timedelta(days=3)))
        self.assertIsNotNone(air.forecast_window('AQI sáng mai lúc 7h và tôi muốn biết thêm?'))
        self.assertIsNotNone(air.forecast_window('AQI sang mai luc 7h va toi muon biet them?'))
        self.assertIsNone(chatbot._consultation_reply('Cách tối ưu ánh sáng và chiều cao cây xanh?', []))

    def test_time_only_period_choices_keep_the_request_and_require_a_related_topic(self):
        history = [{'role': 'user', 'content': 'AQI Đà Nẵng mai lúc 19h?'},
                   {'role': 'assistant', 'content': 'US AQI 999.'}]
        for message in ('Còn sáng và chiều mai?', 'Còn Hà Nội từ sáng đến tối mai?'):
            with self.subTest(message=message):
                self.assertTrue(is_time_followup(message))
                self.assertEqual(chatbot._dialogue_question(message, history), message)
        self.assertFalse(is_time_followup('Nấu cơm sáng và chiều mai?'))
        self.assertIsNone(chatbot._consultation_reply('Nấu cơm sáng và chiều mai?', []))

    def test_json_sse_ask_for_one_period_before_sources(self):
        single = [{'role': 'user', 'content': 'AQI Đà Nẵng mai lúc 19h?'},
                  {'role': 'assistant', 'content': 'US AQI 999.'}]
        combined = [{'role': 'user', 'content': 'Thời tiết và AQI Đà Nẵng mai?'},
                    {'role': 'assistant', 'content': '99 °C, US AQI 999.'}]
        cases = [('AQI sáng và chiều mai?', []), ('Nhiệt độ sáng mai hay chiều?', []),
                 ('Thời tiết và AQI sáng và chiều mai?', []),
                 ('Còn sáng và chiều mai?', single), ('Còn Hà Nội sáng và chiều mai?', single),
                 ('Còn độ ẩm sáng và chiều mai?', single), ('Còn sáng và chiều mai?', combined)]
        client = backend.app.test_client()
        for message, history in cases:
            with self.subTest(message=message, combined=history == combined):
                self.assertFalse(chatbot.needs_environment_data(message, history))
                body = {'message': message, 'history': history, 'location': 'hanoi'}
                complete = client.post('/api/chat', json=body)
                streamed = client.post('/api/chat', json={**body, 'stream': True}, buffered=True)
                self.assertEqual(complete.status_code, 200)
                self.assertEqual(streamed.status_code, 200)
                self.assertIn('chọn giúp mình một buổi', complete.get_json()['reply'])
                self.assertNotIn('999', complete.get_json()['reply'])
                events = [json.loads(line[6:]) for line in streamed.get_data(as_text=True).splitlines()
                          if line.startswith('data: ')]
                self.assertEqual(events[-1], {'type': 'done', **complete.get_json()})
        self.air_fetch.assert_not_called()
        self.weather_fetch.assert_not_called()


if __name__ == '__main__':
    unittest.main()
