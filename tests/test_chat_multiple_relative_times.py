"""Several relative times need a choice before any current or forecast read."""
from datetime import datetime, timedelta
import json
import unittest
from unittest.mock import patch

import app as backend
import chat_air_data as air
import chatbot
from chat_scope import is_time_followup
from chat_time_context import multiple_relative_durations


class MultipleRelativeTimeTests(unittest.TestCase):
    now = datetime(2026, 12, 13, 10, 30, tzinfo=air.VN_TIME)

    def setUp(self):
        self.enterContext(patch.object(air, 'local_now', return_value=self.now))
        self.enterContext(patch.object(backend, 'get_conn', side_effect=AssertionError('No SQL')))
        self.enterContext(patch.object(backend.location_store, 'ensure_schema', side_effect=AssertionError('No schema')))
        self.enterContext(patch.object(air.requests, 'get', side_effect=AssertionError('No HTTP')))
        self.enterContext(patch.object(chatbot, '_load_runtime', side_effect=AssertionError('No model')))
        self.air_fetch = self.enterContext(patch.object(chatbot, 'get_air_data', side_effect=AssertionError('No forecast')))
        self.weather_fetch = self.enterContext(patch.object(chatbot, 'get_weather_data', side_effect=AssertionError('No forecast')))

    def test_choices_ranges_and_repeated_amounts_do_not_select_the_first(self):
        for times in ('2 giờ nữa hay 4 giờ nữa', '1 ngày nữa và 2 ngày nữa',
                      'từ 30 phút nữa đến 90 phút nữa', 'hai gio nua hoac ba gio nua',
                      '2 giờ nữa và 2 giờ nữa', '-2 giờ nữa hay 4 giờ nữa',
                      '1,5 giờ nữa hay 2 giờ nữa'):
            with self.subTest(times=times):
                message = 'AQI ' + times + '?'
                self.assertTrue(multiple_relative_durations(message))
                self.assertIsNone(air.forecast_window(message))

    def test_time_only_choices_can_refer_to_an_environmental_topic(self):
        history = [{'role': 'user', 'content': 'AQI Đà Nẵng mai lúc 19h bao nhiêu?'},
                   {'role': 'assistant', 'content': 'US AQI 999.'}]
        for message in ('Còn 2 giờ nữa hay 4 giờ nữa?',
                        'Còn Hà Nội 1 ngày nữa và 2 ngày nữa?',
                        'Còn từ 30 phút nữa đến 90 phút nữa?'):
            with self.subTest(message=message):
                self.assertTrue(is_time_followup(message))
                self.assertEqual(chatbot._dialogue_question(message, history), message)
        self.assertFalse(is_time_followup('Nấu cơm 2 giờ nữa hay 4 giờ nữa?'))

    def test_one_duration_still_selects_the_original_hour(self):
        for text in ('2 giờ nữa', '0002 giờ nữa', 'hai gio nua'):
            with self.subTest(text=text):
                self.assertFalse(multiple_relative_durations(text))
                start = self.now.replace(minute=0) + timedelta(hours=2)
                self.assertEqual(air.forecast_window('AQI ' + text + '?'),
                                 (start, start + timedelta(hours=1)))
        self.assertIsNone(chatbot._consultation_reply('Nấu cơm 2 giờ nữa hay 4 giờ nữa?', []))

    def test_json_and_sse_ask_for_one_time_before_selecting_a_source(self):
        single = [{'role': 'user', 'content': 'AQI Đà Nẵng mai lúc 19h bao nhiêu?'},
                  {'role': 'assistant', 'content': 'US AQI 999.'}]
        combined = [{'role': 'user', 'content': 'Thời tiết và AQI Đà Nẵng mai thế nào?'},
                    {'role': 'assistant', 'content': '99 °C, US AQI 999.'}]
        cases = [('AQI 2 giờ nữa hay 4 giờ nữa?', []),
                 ('Nhiệt độ 1 ngày nữa và 2 ngày nữa?', []),
                 ('Thời tiết và AQI 2 giờ nữa hay 4 giờ nữa?', []),
                 ('Còn 2 giờ nữa hay 4 giờ nữa?', single),
                 ('Còn Hà Nội 2 giờ nữa hay 4 giờ nữa?', single),
                 ('Còn độ ẩm 2 giờ nữa hay 4 giờ nữa?', single),
                 ('Còn 2 giờ nữa hay 4 giờ nữa?', combined)]
        client = backend.app.test_client()
        for message, history in cases:
            with self.subTest(message=message, combined=history == combined):
                self.assertFalse(chatbot.needs_environment_data(message, history))
                body = {'message': message, 'location': 'hanoi', 'history': history}
                complete = client.post('/api/chat', json=body)
                streamed = client.post('/api/chat', json={**body, 'stream': True}, buffered=True)
                self.assertEqual(complete.status_code, 200)
                self.assertEqual(streamed.status_code, 200)
                self.assertIn('chọn giúp mình một thời điểm', complete.get_json()['reply'])
                self.assertNotIn('999', complete.get_json()['reply'])
                events = [json.loads(line[6:]) for line in streamed.get_data(as_text=True).splitlines()
                          if line.startswith('data: ')]
                self.assertEqual(events[-1], {'type': 'done', **complete.get_json()})
        self.air_fetch.assert_not_called()
        self.weather_fetch.assert_not_called()


if __name__ == '__main__':
    unittest.main()
