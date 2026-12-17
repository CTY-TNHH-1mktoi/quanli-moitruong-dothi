from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
import json
import math
import unittest
from unittest.mock import MagicMock, patch

from flask import Flask
import requests

from air_quality_map import (AirMapRepository, AirMapUnavailable, MAX_POINTS, VN_TIME,
                             create_air_map_blueprint, make_grid, normalize_samples, point_key)


class AirGridTests(unittest.TestCase):
    def test_grid_covers_viewport_with_bounded_work(self):
        for bounds in [(20, 103, 22, 109), (6, 99, 26, 115), (21.01, 105.01, 21.02, 105.02)]:
            lats, lons, step = make_grid(bounds)
            self.assertLessEqual(len(lats) * len(lons), MAX_POINTS)
            self.assertGreaterEqual(len(lats), 2)
            self.assertGreaterEqual(len(lons), 2)
            self.assertGreaterEqual(step, .4)
        lats, lons, _ = make_grid((20, 103, 22, 109))
        self.assertLessEqual(lats[0], 20)
        self.assertGreaterEqual(lats[-1], 22)
        self.assertLessEqual(lons[0], 103)
        self.assertGreaterEqual(lons[-1], 109)

    def test_aligned_bounds_keep_full_resolution_at_the_point_limit(self):
        lats, lons, step = make_grid((20.4, 103.2, 25.6, 108.4))

        self.assertEqual(step, .4)
        self.assertEqual(len(lats) * len(lons), MAX_POINTS)
        self.assertEqual((lats[0], lons[0], lats[-1], lons[-1]), (20.4, 103.2, 25.6, 108.4))

    def test_distinct_bounds_next_to_grid_lines_keep_two_samples_per_axis(self):
        lats, lons, step = make_grid((6.8, 103.2, math.nextafter(6.8, math.inf),
                                      math.nextafter(103.2, math.inf)))

        self.assertEqual(step, .4)
        self.assertEqual(lats, [6.8, 7.2])
        self.assertEqual(lons, [103.2, 103.6])

    def test_invalid_and_outside_bounds_do_not_trigger_country_wide_sampling(self):
        for bounds in [(True, 100, 22, 108), (float('nan'), 100, 22, 108), (24, 100, 20, 108), (20, 100, 91, 108)]:
            with self.assertRaises(ValueError):
                make_grid(bounds)
        self.assertEqual(make_grid((40, -80, 45, -70))[:2], ([], []))

    def test_samples_preserve_requested_coordinates_source_time_and_missing_values(self):
        samples = normalize_samples([(21, 105), (22, 106)], [
            {'current': {'time': '2026-10-07T22:00', 'us_aqi': 0, 'pm2_5': 3}},
            {'location_id': 1, 'current': {'time': '2026-10-07T22:00', 'us_aqi': None, 'pm2_5': float('nan')}},
        ], datetime(2026, 10, 7, 22))
        self.assertEqual(samples[0]['US_AQI'], 0)
        self.assertEqual(samples[1]['ViDo'], 22)
        self.assertIsNone(samples[1]['US_AQI'])
        self.assertIsNone(samples[1]['PM25'])
        self.assertEqual(samples[0]['ThoiGianNguon'], '2026-10-07T22:00:00')

    def test_partial_or_misordered_source_responses_are_not_assigned_to_wrong_places(self):
        for payload in [[], [{'location_id': 9}], [{'current': 'bad'}],
                        [{'current': []}], [{'current': False}], [{'current': 0}]]:
            with self.assertRaises(AirMapUnavailable):
                normalize_samples([(21, 105)], payload, datetime(2026, 10, 7))

    def test_numeric_overflow_becomes_missing_instead_of_crashing(self):
        sample = normalize_samples([(21, 105)], {'current': {'us_aqi': 10**400, 'pm2_5': 0}},
                                   datetime(2026, 10, 7))[0]
        self.assertIsNone(sample['US_AQI'])
        self.assertEqual(sample['PM25'], 0)

    def test_numeric_strings_and_booleans_are_missing_in_source_samples(self):
        for field, saved_field in (('us_aqi', 'US_AQI'), ('pm2_5', 'PM25')):
            for value in ('75', '0', '', True, False, [], {}):
                with self.subTest(field=field, value=value):
                    current = {'us_aqi': 0, 'pm2_5': 0, field: value}
                    sample = normalize_samples([(21, 105)], {'current': current},
                                               datetime(2026, 10, 7))[0]
                    self.assertIsNone(sample[saved_field])
                    self.assertEqual(sample['ChiTietNguon']['current'][field], value)

    def test_source_location_ids_must_be_integers_in_the_requested_order(self):
        for index, values in ((0, (False, 0.0, '0', None)), (1, (True, 1.0, '1', None))):
            for value in values:
                with self.subTest(index=index, value=value):
                    payload = [{'location_id': 0}, {'location_id': 1}]
                    payload[index]['location_id'] = value
                    with self.assertRaises(AirMapUnavailable):
                        normalize_samples([(21, 105), (22, 106)], payload, datetime(2026, 10, 7))

    def test_date_only_or_invalid_source_clocks_do_not_become_midnight(self):
        for timestamp in ('2026-12-05', '20261205', '2026-W49-6', '2026-12-05X09:45',
                          'bad', [], {}, True, 123):
            with self.subTest(timestamp=timestamp):
                payload = {'current': {'time': timestamp, 'us_aqi': 0, 'pm2_5': 20}}
                sample = normalize_samples([(21, 105)], payload, datetime(2026, 12, 5))[0]
                self.assertIsNone(sample['ThoiGianNguon'])
                self.assertEqual((sample['US_AQI'], sample['PM25']), (0, 20))
                self.assertEqual(sample['ChiTietNguon'], payload)


class AirRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.conn = MagicMock()
        self.conn.__enter__.return_value = self.conn
        self.cur = self.conn.cursor.return_value
        self.cur.fetchall.return_value = []
        self.repo = AirMapRepository(lambda: self.conn)

    def test_parallel_same_points_fetch_and_save_once(self):
        response = MagicMock()
        response.json.return_value = {'current': {'time': datetime.now(VN_TIME).replace(tzinfo=None).isoformat(), 'us_aqi': 75, 'pm2_5': 20}}
        with patch('air_quality_map.requests.get', return_value=response) as get:
            with ThreadPoolExecutor(max_workers=4) as pool:
                results = list(pool.map(lambda _: self.repo.get_samples([(21, 105)]), range(4)))
        get.assert_called_once()
        inserts = [call for call in self.cur.execute.call_args_list if 'INSERT INTO' in call.args[0]]
        self.assertEqual(len(inserts), 1)
        self.assertTrue(all(next(iter(result[0].values()))['US_AQI'] == 75 for result in results))

    def test_source_failure_does_not_invent_values_or_write_samples(self):
        with patch('air_quality_map.requests.get', side_effect=requests.ConnectionError('test')):
            with self.assertLogs('air_quality_map', level='ERROR'), self.assertRaises(AirMapUnavailable):
                self.repo.get_samples([(21, 105)])
        self.assertFalse(any('INSERT INTO' in call.args[0] for call in self.cur.execute.call_args_list))


class AirSourcePayloadTests(unittest.TestCase):
    def setUp(self):
        self.conn = MagicMock()
        self.conn.__enter__.return_value = self.conn
        self.cursor = self.conn.cursor.return_value
        self.cursor.fetchall.return_value = []
        self.repo = AirMapRepository(lambda: self.conn)
        self.repo.ready = True

    def test_source_without_any_usable_aqi_is_not_saved_as_a_successful_map(self):
        for current in ({}, {"us_aqi": None, "pm2_5": 20}, {"us_aqi": -1}, {"us_aqi": True},
                        {"us_aqi": "75"}, {"us_aqi": "0"}):
            with self.subTest(current=current):
                self.conn.reset_mock()
                response = MagicMock()
                response.json.return_value = {"current": current}
                with patch('air_quality_map.requests.get', return_value=response), \
                        self.assertLogs('air_quality_map', level='ERROR'), self.assertRaises(AirMapUnavailable):
                    self.repo.get_samples([(21, 105)])
                self.assertFalse(any('INSERT INTO' in call.args[0] for call in self.cursor.execute.call_args_list))
                self.assertEqual(self.repo.cache, {})

    def test_partial_aqi_batch_keeps_zero_and_warns_without_filling_missing_cells(self):
        response = MagicMock()
        response.json.return_value = [
            {"current": {"us_aqi": 0, "pm2_5": 0}},
            {"location_id": 1, "current": {"us_aqi": None, "pm2_5": 20}},
        ]
        with patch('air_quality_map.requests.get', return_value=response):
            samples, warning = self.repo.get_samples([(21, 105), (22, 106)])
        self.assertEqual(samples['21.000000:105.000000']['US_AQI'], 0)
        self.assertIsNone(samples['22.000000:106.000000']['US_AQI'])
        self.assertEqual(samples['22.000000:106.000000']['PM25'], 20)
        self.assertTrue(warning)

        # Retry the missing cell on the next request; retain the good cell.
        response.json.return_value = {"current": {"us_aqi": 75}}
        with patch('air_quality_map.requests.get', return_value=response) as get:
            samples, warning = self.repo.get_samples([(21, 105), (22, 106)])
        self.assertEqual(get.call_args.kwargs['params']['latitude'], '22')
        self.assertEqual(samples['21.000000:105.000000']['US_AQI'], 0)
        self.assertEqual(samples['22.000000:106.000000']['US_AQI'], 75)
        self.assertIsNone(warning)

    def test_nonfinite_source_json_is_rejected_before_any_sample_insert(self):
        for value in (float('nan'), float('inf'), -float('inf')):
            with self.subTest(value=value):
                self.conn.reset_mock()
                self.repo.cache.clear()
                response = MagicMock()
                response.json.return_value = [
                    {'current': {'us_aqi': 75, 'pm2_5': 20}},
                    {'location_id': 1, 'current': {'us_aqi': 90}, 'metadata': {'bad': value}}
                ]
                with patch('air_quality_map.requests.get', return_value=response), \
                        self.assertLogs('air_quality_map', level='ERROR'), self.assertRaises(AirMapUnavailable):
                    self.repo.get_samples([(21, 105), (22, 106)])
                self.assertFalse(any('INSERT INTO' in call.args[0] for call in self.cursor.execute.call_args_list))
                self.assertEqual(self.repo.cache, {})

    def test_failed_source_keeps_valid_cached_cells_and_warns_about_missing_cells(self):
        sample = normalize_samples([(21, 105)], {'current': {'us_aqi': 0}},
                                   datetime.now(VN_TIME).replace(tzinfo=None))[0]
        self.repo.cache[sample['MaViTri']] = sample
        response = MagicMock()
        response.json.return_value = {'current': {'us_aqi': float('nan')}}
        with patch('air_quality_map.requests.get', return_value=response), \
                self.assertLogs('air_quality_map', level='ERROR'):
            samples, warning = self.repo.get_samples([(21, 105), (22, 106)])
        self.assertEqual(samples[sample['MaViTri']], sample)
        self.assertIsNone(samples['22.000000:106.000000'])
        self.assertTrue(warning)
        self.assertFalse(any('INSERT INTO' in call.args[0] for call in self.cursor.execute.call_args_list))

    def test_valid_batch_is_saved_as_standard_json_with_original_metadata(self):
        response = MagicMock()
        response.json.return_value = {'current': {'us_aqi': 0, 'pm2_5': None}, 'elevation': 12}
        with patch('air_quality_map.requests.get', return_value=response):
            samples, warning = self.repo.get_samples([(21, 105)])
        sample = samples['21.000000:105.000000']
        inserts = [call for call in self.cursor.execute.call_args_list if 'INSERT INTO' in call.args[0]]
        self.assertEqual(len(inserts), 1)
        self.assertEqual(json.loads(inserts[0].args[-1]), sample)
        self.assertEqual(sample['ChiTietNguon'], response.json.return_value)
        self.assertIsNone(warning)

    def test_invalid_source_is_an_upstream_502_with_a_fixed_message(self):
        application = Flask(__name__)
        application.register_blueprint(create_air_map_blueprint(lambda: self.conn))
        response = MagicMock()
        response.json.return_value = [{'current': {'us_aqi': float('nan')}, 'private': 'upstream'}] * 4
        with patch('air_quality_map.AirMapRepository._ensure_schema'), \
                patch('air_quality_map.requests.get', return_value=response), \
                self.assertLogs('air_quality_map', level='ERROR'):
            result = application.test_client().get('/api/bando/khongkhi?south=21&west=105&north=21.01&east=105.01')
        self.assertEqual(result.status_code, 502)
        self.assertNotIn('private', result.get_data(as_text=True))
        self.assertFalse(any('INSERT INTO' in call.args[0] for call in self.cursor.execute.call_args_list))

    def test_map_route_returns_502_when_every_source_cell_lacks_aqi(self):
        application = Flask(__name__)
        application.register_blueprint(create_air_map_blueprint(lambda: self.conn))
        response = MagicMock()
        response.json.return_value = [{'current': {'pm2_5': 20}}] * 4
        with patch('air_quality_map.AirMapRepository._ensure_schema'), \
                patch('air_quality_map.requests.get', return_value=response), \
                self.assertLogs('air_quality_map', level='ERROR'):
            result = application.test_client().get('/api/bando/khongkhi?south=21&west=105&north=21.01&east=105.01')
        self.assertEqual(result.status_code, 502)
        self.assertIn('loi', result.get_json())
        self.assertFalse(any('INSERT INTO' in call.args[0] for call in self.cursor.execute.call_args_list))


class AirStoredSampleTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 7, 10, 15)
        clock = patch('air_quality_map.datetime', wraps=datetime)
        self.clock = clock.start()
        self.addCleanup(clock.stop)
        self.clock.now.return_value = self.now.replace(tzinfo=VN_TIME)
        self.conn = MagicMock()
        self.conn.__enter__.return_value = self.conn
        self.cursor = self.conn.cursor.return_value
        self.repo = AirMapRepository(lambda: self.conn)
        self.repo.ready = True
        self.sample = normalize_samples([(21, 105)], {
            'current': {'time': '2023-01-02T00:00:00+07:00', 'us_aqi': 0, 'pm2_5': None}
        }, self.now)[0]
        self.key = self.sample['MaViTri']
        self.response = MagicMock()
        self.response.json.return_value = {'current': {'us_aqi': 75, 'pm2_5': 20}}

    def test_valid_saved_sample_keeps_original_values_and_source_time(self):
        self.cursor.fetchall.return_value = [(self.key, json.dumps(self.sample))]
        with patch('air_quality_map.requests.get') as get:
            samples, warning = self.repo.get_samples([(21, 105)])
        self.assertEqual(samples[self.key], self.sample)
        self.assertIsNone(warning)
        get.assert_not_called()
        self.assertFalse(any('INSERT INTO' in call.args[0] for call in self.cursor.execute.call_args_list))

    def test_saved_or_memory_cells_without_aqi_are_retried_even_when_pm_is_present(self):
        for memory in (False, True):
            with self.subTest(memory=memory):
                sample = {**self.sample, 'US_AQI': None, 'PM25': 20}
                self.repo.cache = {self.key: sample} if memory else {}
                self.cursor.fetchall.return_value = [(self.key, json.dumps(sample))]
                with patch('air_quality_map.requests.get', return_value=self.response) as get:
                    samples, warning = self.repo.get_samples([(21, 105)])
                get.assert_called_once()
                self.assertEqual(samples[self.key]['US_AQI'], 75)
                self.assertIsNone(warning)

    def test_corrupt_or_mismatched_saved_samples_are_fetched_again(self):
        bad_samples = [None, '{', 'null', '[]', '{}',
                       json.dumps({**self.sample, 'MaViTri': 'other'}),
                       json.dumps({**self.sample, 'ViDo': 22}),
                       json.dumps({**self.sample, 'ThoiGianNguon': []}),
                       json.dumps({**self.sample, 'ThoiGianNguon': '2026-12-07'})]
        for field in ('US_AQI', 'PM25'):
            bad_samples.extend(json.dumps({**self.sample, field: value})
                               for value in (True, -1, '75', float('nan'), float('inf'), 10**400))
        for content in bad_samples:
            with self.subTest(content=content):
                self.repo.cache.clear()
                self.cursor.fetchall.return_value = [(self.key, content)]
                with patch('air_quality_map.requests.get', return_value=self.response) as get:
                    samples, _ = self.repo.get_samples([(21, 105)])
                get.assert_called_once()
                self.assertEqual(samples[self.key]['US_AQI'], 75)

    def test_future_expired_and_invalid_capture_times_are_not_reused(self):
        for timestamp in ('bad', None, (self.now + timedelta(seconds=1)).isoformat(),
                          (self.now - timedelta(hours=1)).isoformat()):
            with self.subTest(timestamp=timestamp):
                self.repo.cache.clear()
                sample = {**self.sample, 'ThoiGianLay': timestamp}
                self.cursor.fetchall.return_value = [(self.key, json.dumps(sample))]
                with patch('air_quality_map.requests.get', return_value=self.response) as get:
                    samples, _ = self.repo.get_samples([(21, 105)])
                get.assert_called_once()
                self.assertEqual(samples[self.key]['US_AQI'], 75)

    def test_corrupt_row_does_not_hide_other_valid_samples(self):
        second = normalize_samples([(22, 106)], {'current': {'us_aqi': 90}}, self.now)[0]
        self.cursor.fetchall.return_value = [(self.key, '{'), (second['MaViTri'], json.dumps(second))]
        with patch('air_quality_map.requests.get', return_value=self.response) as get:
            samples, _ = self.repo.get_samples([(21, 105), (22, 106)])
        self.assertEqual(samples[second['MaViTri']], second)
        self.assertEqual(get.call_args.kwargs['params']['latitude'], '21')

    def test_corrupt_newest_row_reuses_latest_good_sample_in_the_same_hour(self):
        newest_good = {**self.sample, 'ThoiGianLay': (self.now - timedelta(minutes=5)).isoformat()}
        older_good = normalize_samples([(21, 105)], {'current': {'us_aqi': 85}},
                                       self.now - timedelta(minutes=10))[0]
        self.cursor.fetchall.return_value = [
            (self.key, '{'), (self.key, json.dumps(newest_good)), (self.key, json.dumps(older_good)),
        ]

        with patch('air_quality_map.requests.get', side_effect=requests.ConnectionError('offline')) as get:
            samples, warning = self.repo.get_samples([(21, 105)])

        get.assert_not_called()
        self.assertIsNone(warning)
        self.assertEqual(samples[self.key], newest_good)
        self.assertEqual(self.repo.cache[self.key], newest_good)
        query = self.cursor.execute.call_args.args[0]
        self.assertIn('ORDER BY MaViTri, ThoiGianLay DESC, MaMau DESC', query)

    def test_future_memory_sample_is_not_served_after_clock_moves_back(self):
        self.repo.cache[self.key] = {**self.sample, 'ThoiGianLay': (self.now + timedelta(seconds=1)).isoformat()}
        self.cursor.fetchall.return_value = []
        with patch('air_quality_map.requests.get', return_value=self.response) as get:
            samples, _ = self.repo.get_samples([(21, 105)])
        get.assert_called_once()
        self.assertEqual(samples[self.key]['US_AQI'], 75)

    def test_capture_offset_is_compared_in_vietnam_time_without_changing_it(self):
        sample = {**self.sample, 'ThoiGianLay': '2026-12-07T03:10:00+00:00'}
        self.cursor.fetchall.return_value = [(self.key, json.dumps(sample))]
        with patch('air_quality_map.requests.get') as get:
            samples, _ = self.repo.get_samples([(21, 105)])
        get.assert_not_called()
        self.assertEqual(samples[self.key], sample)


class AirGridTimeTests(unittest.TestCase):
    """Exercise grid JSON with sample/SQL retrieval mocked, without a server."""

    def setUp(self):
        self.connect = MagicMock(side_effect=AssertionError("SQL must stay mocked"))
        application = Flask(__name__)
        application.register_blueprint(create_air_map_blueprint(self.connect))
        self.client = application.test_client()

    def grid(self, readings):
        samples = {point_key(lat, 105): {"US_AQI": aqi, "PM25": None, "ThoiGianNguon": timestamp}
                   for lat, (timestamp, aqi) in zip((21, 22), readings)}
        with patch('air_quality_map.make_grid', return_value=([21, 22], [105], .4)), \
                patch.object(AirMapRepository, 'get_samples', return_value=(samples, None)):
            response = self.client.get('/api/bando/khongkhi?location=hanoi')
        self.assertEqual(response.status_code, 200)
        self.connect.assert_not_called()
        return response.get_json()

    def test_offsets_and_different_dates_are_ordered_by_instant(self):
        early = '2026-12-09T08:00:00+07:00'
        late = '2026-12-08T23:45:00-02:00'
        for readings in (((late, 75), (early, 0)), ((early, 0), (late, 75))):
            with self.subTest(readings=readings):
                result = self.grid(readings)
                self.assertEqual(result['ThoiGianNguonDau'], early)
                self.assertEqual(result['ThoiGianNguonCuoi'], late)
                self.assertEqual(result['SoDiem'], 2)

    def test_naive_source_time_is_interpreted_in_vietnam_timezone(self):
        early = '2026-12-09T08:00:00'
        late = '2026-12-09T02:00:00+00:00'
        result = self.grid(((early, 0), (late, 75)))
        self.assertEqual(result['ThoiGianNguonDau'], early)
        self.assertEqual(result['ThoiGianNguonCuoi'], late)
        self.assertEqual(result['AQI'], [[0], [75]])

    def test_missing_times_and_cells_without_aqi_do_not_define_the_time_range(self):
        for timestamp in (None, '2023-01-02T00:00:00Z'):
            with self.subTest(timestamp=timestamp):
                result = self.grid((('2022-01-01T00:00:00Z', None), (timestamp, 0)))
                self.assertEqual(result['ThoiGianNguonDau'], timestamp)
                self.assertEqual(result['ThoiGianNguonCuoi'], timestamp)
                self.assertEqual(result['SoDiem'], 1)
                self.assertEqual(result['AQI'], [[None], [0]])


class AirRouteTests(unittest.TestCase):
    def test_invalid_bounds_and_unknown_location_return_400_without_fetching(self):
        app = Flask(__name__)
        app.register_blueprint(create_air_map_blueprint(lambda: None))
        with patch('air_quality_map.requests.get') as get:
            for query in ['location=unknown', 'south=nan&west=100&north=23&east=108', 'south=20', 'south=23&west=100&north=20&east=108']:
                self.assertEqual(app.test_client().get('/api/bando/khongkhi?' + query).status_code, 400)
        get.assert_not_called()


if __name__ == '__main__':
    unittest.main()
