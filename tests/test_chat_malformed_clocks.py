"""Malformed clock tokens need clarification instead of a whole-day forecast."""
from datetime import datetime
import json
import unittest
from unittest.mock import patch

import app as backend
import chat_air_data as air
import chatbot
from chat_time_context import explicit_clock, invalid_clock


class MalformedClockTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(air, 'local_now', return_value=datetime(
            2026, 12, 12, 10, 30, tzinfo=air.VN_TIME)))
        self.enterContext(patch.object(backend, 'get_conn', side_effect=AssertionError('No SQL')))
        self.enterContext(patch.object(air.requests, 'get', side_effect=AssertionError('No HTTP')))
        self.enterContext(patch.object(chatbot, '_load_runtime', side_effect=AssertionError('No model')))

    def test_invalid_tokens_are_not_ignored_or_parsed_as_a_valid_suffix(self):
        for clock in ('7h300', '123h', '7:3', '7:300', '7:30:20', '25h', '12h60',
                      '-7h', '+7h', '1.5h', '1,5h', '9' * 4500 + 'h'):
            with self.subTest(clock=clock[:30]):
                message = 'AQI mai lúc ' + clock + '?'
                self.assertTrue(invalid_clock(message))
                self.assertIsNone(explicit_clock(message))
                self.assertIsNone(air.forecast_window(message))

    def test_supported_clock_formats_and_relative_amounts_still_work(self):
        for text, expected in (('7h3', (7, 3)), ('07:03', (7, 3)),
                               ('7 giờ tối', (19, 0)), ('7h30 buổi tối', (19, 30))):
            with self.subTest(text=text):
                self.assertFalse(invalid_clock(text))
                self.assertEqual(explicit_clock(text), expected)
        for text in ('2 giờ nữa', '120 giờ nữa', '1,5 giờ nữa', 'AQI 75, độ ẩm 60%'):
            with self.subTest(text=text):
                self.assertFalse(invalid_clock(text))

    def test_json_and_sse_clarify_bad_clocks_in_current_forecast_and_followups(self):
        single = [{'role': 'user', 'content': 'AQI Đà Nẵng mai lúc 19h bao nhiêu?'},
                  {'role': 'assistant', 'content': 'US AQI 999.'}]
        combined = [{'role': 'user', 'content': 'Thời tiết và AQI Đà Nẵng mai thế nào?'},
                    {'role': 'assistant', 'content': '99 °C, US AQI 999.'}]
        cases = [('AQI mai lúc 7h300?', []), ('Nhiệt độ hôm nay lúc 123h?', []),
                 ('AQI lúc 7:3 bao nhiêu?', []), ('Còn mai lúc 7h300?', single),
                 ('Còn 7h300 tối?', single), ('Còn nhiệt độ lúc 7:3?', single),
                 ('Còn mai lúc 7h300?', combined)]
        client = backend.app.test_client()
        for message, history in cases:
            with self.subTest(message=message, combined=history == combined):
                self.assertFalse(chatbot.needs_environment_data(message, history))
                body = {'message': message, 'location': 'hanoi', 'history': history}
                complete = client.post('/api/chat', json=body)
                streamed = client.post('/api/chat', json={**body, 'stream': True}, buffered=True)
                self.assertEqual(complete.status_code, 200)
                self.assertEqual(streamed.status_code, 200)
                self.assertEqual(complete.get_json()['reply'],
                                 'Bạn cho mình giờ hợp lệ từ 00:00 đến 23:59 nhé.')
                events = [json.loads(line[6:]) for line in streamed.get_data(as_text=True).splitlines()
                          if line.startswith('data: ')]
                self.assertEqual(events[-1], {'type': 'done', **complete.get_json()})


if __name__ == '__main__':
    unittest.main()
