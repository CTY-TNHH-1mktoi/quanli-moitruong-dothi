"""Invalid relative amounts must never select a different forecast hour."""
from datetime import datetime, timedelta
import json
import unittest
from unittest.mock import patch

import app as backend
import chat_air_data as air
import chatbot
from chat_scope import future_period, is_time_followup, strip_time_references
from location_catalog import named_location


class RelativeTimeTokenTests(unittest.TestCase):
    now = datetime(2026, 12, 12, 10, 30, tzinfo=air.VN_TIME)

    def setUp(self):
        self.enterContext(patch.object(air, 'local_now', return_value=self.now))
        self.enterContext(patch.object(backend, 'get_conn', side_effect=AssertionError('No SQL')))
        self.enterContext(patch.object(air.requests, 'get', side_effect=AssertionError('No HTTP')))
        self.enterContext(patch.object(chatbot, '_load_runtime', side_effect=AssertionError('No model')))
        self.air_fetch = self.enterContext(patch.object(chatbot, 'get_air_data', side_effect=AssertionError('No forecast')))
        self.weather_fetch = self.enterContext(patch.object(chatbot, 'get_weather_data', side_effect=AssertionError('No forecast')))

    def test_signed_decimal_and_fractional_amounts_do_not_become_integer_suffixes(self):
        for amount in ('-2', '−2', '- 2', '+2', '1,5', '1.5', '1/2', '1 / 2', '1.2.3'):
            for unit in ('giờ', 'phút', 'ngày'):
                with self.subTest(amount=amount, unit=unit):
                    self.assertIsNone(air.forecast_window(f'AQI {amount} {unit} nữa?'))

    def test_context_keeps_the_invalid_amount_until_clarification(self):
        history = [{'role': 'user', 'content': 'AQI Đà Nẵng hiện tại bao nhiêu?'},
                   {'role': 'assistant', 'content': 'US AQI 999.'}]
        for text in ('Còn -2 giờ nữa?', 'Còn 1,5 giờ nữa?', 'Còn 1 / 2 giờ nữa?'):
            with self.subTest(text=text):
                self.assertTrue(is_time_followup(text))
                self.assertEqual(strip_time_references(text), 'con')
                resolved = chatbot._dialogue_question(text, history)
                self.assertEqual(named_location(resolved)['MaDiaDiem'], 'danang')
                self.assertIsNotNone(future_period(resolved))
                self.assertIsNone(air.forecast_window(resolved))

    def test_valid_integer_amounts_keep_their_original_hour(self):
        for amount in ('2', '0002', 'hai'):
            with self.subTest(amount=amount):
                start = self.now.replace(minute=0) + timedelta(hours=2)
                self.assertEqual(air.forecast_window(f'AQI {amount} giờ nữa?'),
                                 (start, start + timedelta(hours=1)))

    def test_json_and_sse_clarify_direct_and_followup_requests_without_sources(self):
        client = backend.app.test_client()
        history = [{'role': 'user', 'content': 'Nhiệt độ Đà Nẵng hiện tại bao nhiêu?'},
                   {'role': 'assistant', 'content': '99 °C.'}]
        for message, turns in (('AQI -2 giờ nữa?', []), ('Nhiệt độ 1,5 giờ nữa?', []),
                               ('Còn -2 giờ nữa?', history), ('Còn 1,5 giờ nữa?', history),
                               ('Còn độ ẩm 1,5 giờ nữa?', history)):
            with self.subTest(message=message):
                body = {'message': message, 'location': 'hanoi', 'history': turns}
                complete = client.post('/api/chat', json=body)
                streamed = client.post('/api/chat', json={**body, 'stream': True}, buffered=True)
                self.assertEqual(complete.status_code, 200)
                self.assertEqual(streamed.status_code, 200)
                self.assertIn('5 ngày tới', complete.get_json()['reply'])
                self.assertNotIn('99', complete.get_json()['reply'])
                events = [json.loads(line[6:]) for line in streamed.get_data(as_text=True).splitlines()
                          if line.startswith('data: ')]
                self.assertEqual(events[-1], {'type': 'done', **complete.get_json()})
        self.air_fetch.assert_not_called()
        self.weather_fetch.assert_not_called()


if __name__ == '__main__':
    unittest.main()
