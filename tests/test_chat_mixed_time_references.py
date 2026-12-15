"""Relative amounts cannot silently override another explicit time reference."""
from copy import deepcopy
from datetime import datetime, timedelta
import json
import unittest
from unittest.mock import patch

import app as backend
import chat_air_data as air
import chatbot
from chat_clarification import clarification_reply
from chat_scope import is_time_followup
from location_catalog import get_location


class MixedTimeReferenceTests(unittest.TestCase):
    now = datetime(2026, 12, 14, 10, 30, tzinfo=air.VN_TIME)

    def setUp(self):
        self.enterContext(patch.object(air, 'local_now', return_value=self.now))
        self.enterContext(patch.object(backend, 'get_conn', side_effect=AssertionError('No SQL')))
        self.enterContext(patch.object(backend.location_store, 'ensure_schema', side_effect=AssertionError('No schema')))
        self.enterContext(patch.object(air.requests, 'get', side_effect=AssertionError('No HTTP')))
        self.enterContext(patch.object(chatbot, '_load_runtime', side_effect=AssertionError('No model')))
        self.air_fetch = self.enterContext(patch.object(chatbot, 'get_air_data', side_effect=AssertionError('No forecast')))
        self.weather_fetch = self.enterContext(patch.object(chatbot, 'get_weather_data', side_effect=AssertionError('No forecast')))

    def test_relative_time_does_not_override_a_date_clock_or_named_period(self):
        for text in ('mai hay 2 giờ nữa', '2 giờ nữa lúc 19h', 'lúc 19h hay 2 giờ nữa',
                     'ngày kia hoặc 30 phút nữa', '2 giờ nữa vào buổi chiều',
                     '1 ngày nữa hay cuối tuần', 'ngay mai hay hai gio nua'):
            with self.subTest(text=text):
                self.assertIsNone(air.forecast_window('AQI ' + text + '?'))

    def test_time_only_mixed_choices_keep_all_references(self):
        history = [{'role': 'user', 'content': 'AQI Đà Nẵng mai lúc 19h?'},
                   {'role': 'assistant', 'content': 'US AQI 999.'}]
        original = deepcopy(history)
        for message in ('Còn mai hay 2 giờ nữa?', 'Còn Hà Nội lúc 19h hay 2 giờ nữa?',
                        'Còn 2 giờ nữa vào buổi chiều?'):
            with self.subTest(message=message):
                self.assertTrue(is_time_followup(message))
                self.assertEqual(chatbot._dialogue_question(message, history), message)
        self.assertEqual(history, original)
        self.assertFalse(is_time_followup('Nấu cơm mai hay 2 giờ nữa?'))
        self.assertIsNone(chatbot._consultation_reply('Nấu cơm mai hay 2 giờ nữa?', []))

    def test_one_time_reference_still_selects_the_requested_hour(self):
        start = self.now.replace(hour=12, minute=0)
        self.assertEqual(air.forecast_window('AQI 2 giờ nữa?'), (start, start + timedelta(hours=1)))
        tomorrow = start.replace(hour=19) + timedelta(days=1)
        self.assertEqual(air.forecast_window('AQI mai lúc 19h?'), (tomorrow, tomorrow + timedelta(hours=1)))
        # A previous day/clock must not be carried into a new relative request.
        history = [{'role': 'user', 'content': 'AQI Đà Nẵng mai lúc 19h?'},
                   {'role': 'assistant', 'content': 'US AQI 999.'}]
        for message in ('Còn 2 giờ nữa?', 'Còn độ ẩm 2 giờ nữa?', 'Còn Hà Nội 2 giờ nữa?'):
            with self.subTest(message=message):
                resolved = chatbot._dialogue_question(message, history)
                self.assertEqual(air.forecast_window(resolved), (start, start + timedelta(hours=1)))
        combined = [{'role': 'user', 'content': 'Thời tiết và AQI Đà Nẵng mai lúc 19h?'},
                    {'role': 'assistant', 'content': '99 °C, US AQI 999.'}]
        prompt = clarification_reply('Còn 2 giờ nữa?', combined)
        self.assertIn('2 giờ nữa', prompt)
        self.assertNotIn('19:00', prompt)
        combined += [{'role': 'user', 'content': 'Còn 2 giờ nữa?'}, {'role': 'assistant', 'content': prompt}]
        resolved = chatbot._dialogue_question('thời tiết', combined)
        self.assertEqual(air.forecast_window(resolved), (start, start + timedelta(hours=1)))

    def test_json_sse_ask_for_one_time_before_sources(self):
        single = [{'role': 'user', 'content': 'AQI Đà Nẵng mai lúc 19h?'},
                  {'role': 'assistant', 'content': 'US AQI 999.'}]
        combined = [{'role': 'user', 'content': 'Thời tiết và AQI Đà Nẵng mai?'},
                    {'role': 'assistant', 'content': '99 °C, US AQI 999.'}]
        cases = [('AQI mai hay 2 giờ nữa?', []), ('Nhiệt độ 2 giờ nữa lúc 19h?', []),
                 ('Thời tiết và AQI mai hay 2 giờ nữa?', []),
                 ('Còn mai hay 2 giờ nữa?', single), ('Còn Hà Nội mai hay 2 giờ nữa?', single),
                 ('Còn độ ẩm mai hay 2 giờ nữa?', single), ('Còn mai hay 2 giờ nữa?', combined)]
        client = backend.app.test_client()
        for message, history in cases:
            with self.subTest(message=message, combined=history == combined):
                self.assertFalse(chatbot.needs_environment_data(message, history))
                body = {'message': message, 'history': history, 'location': 'hanoi'}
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

    def test_a_chosen_date_after_clarification_uses_that_day_and_original_city(self):
        history = [{'role': 'user', 'content': 'AQI Đà Nẵng mai hay 2 giờ nữa?'},
                   {'role': 'assistant', 'content': 'Bạn chọn giúp mình một thời điểm nhé.'}]
        start = self.now.replace(hour=0, minute=0) + timedelta(days=1)
        self.air_fetch.side_effect = None
        self.air_fetch.return_value = {'hourly': {
            'time': [(start + timedelta(hours=i)).isoformat() for i in range(24)], 'us_aqi': [42] * 24}}
        reply = chatbot.generate_reply('Ngày mai nhé', history, {'DiaDiem': get_location('hanoi')})['reply']
        for text in ('Đà Nẵng', '15/12', 'US AQI khoảng 42'):
            self.assertIn(text, reply)
        self.assertEqual(self.air_fetch.call_args.args[0]['MaDiaDiem'], 'danang')

    def test_changing_only_the_reading_keeps_unresolved_time_choices(self):
        start = self.now.replace(hour=0, minute=0) + timedelta(days=1)
        for question in ('AQI Đà Nẵng mai hay ngày kia?', 'AQI Đà Nẵng sáng và chiều mai?',
                         'AQI Đà Nẵng mai hay 2 giờ nữa?'):
            with self.subTest(question=question):
                self.weather_fetch.side_effect = AssertionError('No forecast before choosing a time')
                self.weather_fetch.reset_mock()
                history = [{'role': 'user', 'content': question},
                           {'role': 'assistant', 'content': 'Bạn chọn giúp mình một thời điểm nhé.'}]
                self.assertFalse(chatbot.needs_environment_data('Còn độ ẩm?', history))
                resolved = chatbot._dialogue_question('Còn độ ẩm?', history)
                self.assertIsNone(air.forecast_window(resolved))
                reply = chatbot.generate_reply('Còn độ ẩm?', history, {'DiaDiem': get_location('hanoi')})['reply']
                self.assertIn('chọn giúp mình', reply)
                self.weather_fetch.assert_not_called()
                history += [{'role': 'user', 'content': 'Còn độ ẩm?'}, {'role': 'assistant', 'content': reply}]
                self.weather_fetch.side_effect = None
                self.weather_fetch.return_value = {'hourly': {
                    'time': [(start + timedelta(hours=i)).isoformat() for i in range(24)],
                    'relative_humidity_2m': [50] * 24}}
                chosen = chatbot.generate_reply('Ngày mai nhé', history, {'DiaDiem': get_location('hanoi')})['reply']
                for text in ('Đà Nẵng', '15/12', 'độ ẩm khoảng 50%'):
                    self.assertIn(text, chosen)
                self.assertNotIn('US AQI', chosen)
                self.assertEqual(self.weather_fetch.call_args.args[0]['MaDiaDiem'], 'danang')
        self.air_fetch.assert_not_called()

    def test_chosen_period_replaces_all_old_periods_and_unchosen_clock(self):
        start = self.now.replace(hour=12, minute=0) + timedelta(days=1)
        self.air_fetch.side_effect = None
        self.air_fetch.return_value = {'hourly': {
            'time': [(start + timedelta(hours=i)).isoformat() for i in range(6)], 'us_aqi': [42] * 6}}
        for question in ('AQI Đà Nẵng sáng và chiều mai?', 'AQI Đà Nẵng 2 giờ nữa hay 19h?'):
            with self.subTest(question=question):
                history = [{'role': 'user', 'content': question},
                           {'role': 'assistant', 'content': 'Bạn chọn giúp mình một thời điểm nhé.'}]
                reply = chatbot.generate_reply('Chiều mai nhé', history, {'DiaDiem': get_location('hanoi')})['reply']
                for text in ('Đà Nẵng', '15/12', '12:00–17:00', 'US AQI khoảng 42'):
                    self.assertIn(text, reply)
                self.assertNotIn('19:00', reply)

    def test_json_sse_relative_followup_drops_old_date_and_clock(self):
        start = self.now.replace(hour=12, minute=0)
        self.air_fetch.side_effect = None
        self.air_fetch.return_value = {'hourly': {'time': [start.isoformat()], 'us_aqi': [42]}}
        body = {'message': 'Còn 2 giờ nữa?', 'location': 'hanoi', 'history': [
            {'role': 'user', 'content': 'AQI Đà Nẵng mai lúc 19h?'},
            {'role': 'assistant', 'content': 'US AQI 999.'}]}
        client = backend.app.test_client()
        complete = client.post('/api/chat', json=body)
        streamed = client.post('/api/chat', json={**body, 'stream': True}, buffered=True)
        self.assertEqual(complete.status_code, 200)
        self.assertEqual(streamed.status_code, 200)
        reply = complete.get_json()['reply']
        for text in ('Đà Nẵng', '14/12', '12:00', 'US AQI khoảng 42'):
            self.assertIn(text, reply)
        self.assertNotIn('999', reply)
        events = [json.loads(line[6:]) for line in streamed.get_data(as_text=True).splitlines()
                  if line.startswith('data: ')]
        self.assertEqual(events[-1], {'type': 'done', **complete.get_json()})

    def test_place_or_clock_alone_does_not_settle_pending_day_choices(self):
        for question in ('AQI Đà Nẵng mai hay ngày kia?', 'AQI Đà Nẵng sáng và chiều mai?',
                         'AQI Đà Nẵng mai hay 2 giờ nữa?', 'Thời tiết và AQI Đà Nẵng mai hay ngày kia?'):
            history = [{'role': 'user', 'content': question},
                       {'role': 'assistant', 'content': 'Bạn chọn giúp mình một thời điểm nhé.'}]
            for message in ('Còn Hà Nội?', 'Còn lúc 8h?', 'Còn Hà Nội lúc 8h?', 'Còn độ ẩm lúc 8h?'):
                with self.subTest(question=question, message=message):
                    self.assertFalse(chatbot.needs_environment_data(message, history))
                    resolved = chatbot._dialogue_question(message, history)
                    self.assertIsNone(air.forecast_window(resolved))
                    reply = chatbot.generate_reply(message, history, {'DiaDiem': get_location('hanoi')})['reply']
                    self.assertIn('chọn giúp mình', reply)
        self.air_fetch.assert_not_called()
        self.weather_fetch.assert_not_called()


if __name__ == '__main__':
    unittest.main()
