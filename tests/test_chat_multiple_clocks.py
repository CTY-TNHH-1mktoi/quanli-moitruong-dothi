"""Several clock times must not silently collapse to the first provider hour."""
from datetime import datetime
import json
import unittest
from unittest.mock import patch

import app as backend
import chat_air_data as air
import chatbot
from chat_scope import is_time_followup
from chat_time_context import explicit_clock, invalid_clock, multiple_clocks, without_clock


class MultipleClockTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(air, 'local_now', return_value=datetime(
            2026, 12, 12, 10, 30, tzinfo=air.VN_TIME)))
        self.enterContext(patch.object(backend, 'get_conn', side_effect=AssertionError('No SQL')))
        self.enterContext(patch.object(air.requests, 'get', side_effect=AssertionError('No HTTP')))
        self.enterContext(patch.object(chatbot, '_load_runtime', side_effect=AssertionError('No model')))
        self.air_fetch = self.enterContext(patch.object(chatbot, 'get_air_data', side_effect=AssertionError('No forecast')))
        self.weather_fetch = self.enterContext(patch.object(chatbot, 'get_weather_data', side_effect=AssertionError('No forecast')))

    def test_ranges_choices_and_repeated_clocks_are_not_reduced_to_one_hour(self):
        for clocks in ('từ 7h đến 9h', '7h-9h', '07:00-09:00', '7h–9h',
                       '7h hay 9h', '7 giờ sáng hoặc 7 giờ tối', '19h đến 7h',
                       '7h và 7h', '25h đến 9h'):
            with self.subTest(clocks=clocks):
                message = 'AQI mai ' + clocks + '?'
                self.assertTrue(multiple_clocks(message))
                self.assertTrue(invalid_clock(message))
                self.assertIsNone(explicit_clock(message))
                self.assertIsNone(air.forecast_window(message))

    def test_time_only_ranges_remain_followups_without_reusing_an_old_clock(self):
        for message in ('Còn mai từ 7h đến 9h?', 'Còn 07:00-09:00?',
                        'Còn 7h hay 9h?', 'Còn mai 7 giờ sáng hoặc 7 giờ tối?'):
            with self.subTest(message=message):
                self.assertTrue(is_time_followup(message))
                stripped = without_clock(message)
                self.assertNotIn('7', stripped)
                self.assertNotIn('9', stripped)

    def test_relative_duration_is_not_a_second_clock_or_a_reason_to_skip_a_later_clock(self):
        self.assertFalse(multiple_clocks('2 giờ nữa, lúc 12h30'))
        self.assertEqual(explicit_clock('2 giờ nữa, lúc 12h30'), (12, 30))
        self.assertIn('2 gio nua', without_clock('2 giờ nữa, lúc 12h30'))

    def test_json_and_sse_ask_for_one_time_before_current_or_forecast_sources(self):
        single = [{'role': 'user', 'content': 'AQI Đà Nẵng mai lúc 19h bao nhiêu?'},
                  {'role': 'assistant', 'content': 'US AQI 999.'}]
        combined = [{'role': 'user', 'content': 'Thời tiết và AQI Đà Nẵng mai thế nào?'},
                    {'role': 'assistant', 'content': '99 °C, US AQI 999.'}]
        cases = [('AQI mai từ 7h đến 9h?', []), ('Nhiệt độ hôm nay 12h-14h?', []),
                 ('Thời tiết và AQI mai từ 7h đến 9h?', []),
                 ('Còn mai 7h–9h?', single), ('Còn nhiệt độ mai từ 7h đến 9h?', single),
                 ('Còn Hà Nội mai từ 7h đến 9h?', single),
                 ('Còn mai từ 7h đến 9h?', combined)]
        client = backend.app.test_client()
        for message, history in cases:
            with self.subTest(message=message, combined=history == combined):
                self.assertFalse(chatbot.needs_environment_data(message, history))
                body = {'message': message, 'location': 'hanoi', 'history': history}
                complete = client.post('/api/chat', json=body)
                streamed = client.post('/api/chat', json={**body, 'stream': True}, buffered=True)
                self.assertEqual(complete.status_code, 200)
                self.assertEqual(streamed.status_code, 200)
                self.assertIn('một giờ cụ thể hoặc một buổi', complete.get_json()['reply'])
                self.assertNotIn('999', complete.get_json()['reply'])
                events = [json.loads(line[6:]) for line in streamed.get_data(as_text=True).splitlines()
                          if line.startswith('data: ')]
                self.assertEqual(events[-1], {'type': 'done', **complete.get_json()})
        self.air_fetch.assert_not_called()
        self.weather_fetch.assert_not_called()


if __name__ == '__main__':
    unittest.main()
