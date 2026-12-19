"""NoiseCapture fixtures use in-memory ZIPs and a temporary cache, without network."""

from copy import deepcopy
import io
import json
import lzma
import math
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch
import zipfile
import zlib

import requests

from noise_data import NoiseData, aggregate_noise, read_cells


def archive_bytes(document):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, 'w') as archive:
        archive.writestr('test.areas.geojson', json.dumps(document))
    return stream.getvalue()


class NoiseGeoJSONTests(unittest.TestCase):
    def setUp(self):
        self.feature = {
            'type': 'Feature', 'geometry': {'type': 'Point', 'coordinates': [105, 21]},
            'properties': {'laeq': 60, 'measure_count': 2,
                           'first_measure_ISO_8601': '2023-01-01T00:00:00Z',
                           'last_measure_ISO_8601': '2023-01-02T00:00:00Z'}
        }

    def read(self, features):
        with zipfile.ZipFile(io.BytesIO(archive_bytes({'type': 'FeatureCollection', 'features': features}))) as archive:
            return read_cells(archive)

    def test_malformed_features_do_not_discard_a_valid_historical_cell(self):
        features = [None, [], 'bad', 12, {},
                    {**self.feature, 'properties': []}, {**self.feature, 'properties': 'bad'},
                    {**self.feature, 'geometry': 'bad'}, {**self.feature, 'geometry': [1]}]
        cells = self.read([*features, self.feature])
        self.assertEqual(len(cells), 1)
        self.assertEqual((cells[0]['lat'], cells[0]['lon'], cells[0]['value'], cells[0]['weight']), (21, 105, 60, 2))
        self.assertEqual(cells[0]['first'], '2023-01-01T00:00:00Z')
        self.assertEqual(cells[0]['last'], '2023-01-02T00:00:00Z')

    def test_invalid_collection_shape_is_reported_as_bad_source_data(self):
        for document in (None, [], 'bad', 12, {}, {'features': None}, {'features': {}}, {'features': 'bad'}):
            with self.subTest(document=document):
                with zipfile.ZipFile(io.BytesIO(archive_bytes(document))) as archive:
                    with self.assertRaises(ValueError):
                        read_cells(archive)

    def test_unreadable_areas_members_are_reported_as_bad_source_data(self):
        raw = archive_bytes({'features': []})
        errors = (EOFError, lzma.LZMAError, RuntimeError, zlib.error)
        for error in errors:
            with self.subTest(error=error), zipfile.ZipFile(io.BytesIO(raw)) as archive:
                with patch.object(archive, 'read', side_effect=error('unreadable member')):
                    with self.assertRaises(ValueError) as caught:
                        read_cells(archive)
                self.assertIsInstance(caught.exception.__cause__, error)

    def test_zip_without_an_areas_geojson_file_is_not_valid_noise_data(self):
        for files in ({}, {'README.txt': 'private response'}, {'track.geojson': '{"features": []}'}):
            with self.subTest(files=files):
                stream = io.BytesIO()
                with zipfile.ZipFile(stream, 'w') as archive:
                    for name, content in files.items():
                        archive.writestr(name, content)
                with zipfile.ZipFile(io.BytesIO(stream.getvalue())) as archive:
                    with self.assertRaises(ValueError):
                        read_cells(archive)

    def test_valid_empty_collection_still_means_missing_measurements(self):
        self.assertEqual(self.read([]), [])

    def test_invalid_geometry_and_overflow_are_skipped_without_inventing_a_cell(self):
        geometries = [None, {}, {'type': 'Point', 'coordinates': []},
                      {'type': 'Point', 'coordinates': [181, 21]},
                      {'type': 'Point', 'coordinates': [105, 91]},
                      {'type': 'Point', 'coordinates': [True, 21]},
                      {'type': 'LineString', 'coordinates': [[105, 21], [105, 22]]}]
        features = [{**self.feature, 'geometry': geometry} for geometry in geometries]
        for field in ('laeq', 'measure_count'):
            for value in (True, 10**400, float('nan'), float('inf')):
                feature = deepcopy(self.feature)
                feature['properties'][field] = value
                features.append(feature)
        self.assertEqual(self.read(features), [])

    def test_zero_polygon_and_multipolygon_cells_remain_valid(self):
        ring = [[104, 20], [106, 20], [106, 22], [104, 22], [104, 20]]
        features = [{**self.feature, 'geometry': {'type': kind, 'coordinates': coordinates},
                     'properties': {'LAeq': 0}}
                    for kind, coordinates in [('Polygon', [ring]), ('MultiPolygon', [[ring]])]]
        cells = self.read(features)
        self.assertEqual(len(cells), 2)
        for cell in cells:
            self.assertEqual((cell['lat'], cell['lon'], cell['value'], cell['weight']), (21, 105, 0, 1))

    def test_non_string_time_metadata_is_missing_without_losing_the_measurement(self):
        self.feature['properties']['first_measure_ISO_8601'] = []
        self.feature['properties']['last_measure_ISO_8601'] = {'bad': 'time'}
        cell = self.read([self.feature])[0]
        self.assertEqual(cell['value'], 60)
        self.assertIsNone(cell['first'])
        self.assertIsNone(cell['last'])

    def test_invalid_or_timezone_missing_clocks_do_not_replace_historical_measurements(self):
        for timestamp in ('', 'private-invalid', '2023-01-01', '2023-01-01T09:00',
                          '2023-02-30T09:00:00Z', '2023-01-01T09:00:00+25:00'):
            with self.subTest(timestamp=timestamp):
                feature = deepcopy(self.feature)
                feature['properties']['first_measure_ISO_8601'] = timestamp
                feature['properties']['last_measure_ISO_8601'] = timestamp
                cell = self.read([feature])[0]
                self.assertEqual(cell['value'], 60)
                self.assertIsNone(cell['first'])
                self.assertIsNone(cell['last'])

    def test_noise_time_range_uses_instants_and_preserves_original_offset_strings(self):
        early = '2023-01-02T08:00:00+07:00'
        late = '2023-01-01T23:45:00-02:00'
        features = []
        for timestamp in (late, early):
            feature = deepcopy(self.feature)
            feature['properties']['first_measure_ISO_8601'] = timestamp
            feature['properties']['last_measure_ISO_8601'] = timestamp
            features.append(feature)
        cells = self.read(features)
        location = {'ViDo': 21, 'KinhDo': 105, 'TenKhuVucTiengOn': 'Khu thử'}
        for ordered in (cells, list(reversed(cells))):
            with self.subTest(ordered=ordered):
                result = aggregate_noise(ordered, location, 2)
                self.assertEqual((result['DoDauTien'], result['DoGanNhat']), (early, late))
                self.assertEqual((result['TiengOn'], result['SoLanDo']), (60, 4))

    def test_missing_noise_time_range_does_not_remove_cells_or_fill_refresh_time(self):
        self.feature['properties']['first_measure_ISO_8601'] = None
        self.feature['properties']['last_measure_ISO_8601'] = 'bad'
        result = aggregate_noise(self.read([self.feature]),
                                 {'ViDo': 21, 'KinhDo': 105, 'TenKhuVucTiengOn': 'Khu thử'}, 2)
        self.assertEqual(result['TiengOn'], 60)
        self.assertIsNone(result['DoDauTien'])
        self.assertIsNone(result['DoGanNhat'])

    def test_large_finite_counts_do_not_overflow_noise_energy_or_total(self):
        for weight in (1e300, 1e308):
            with self.subTest(weight=weight):
                features = []
                for value in (200, 180):
                    feature = deepcopy(self.feature)
                    feature['properties'].update(laeq=value, measure_count=weight)
                    features.append(feature)
                result = aggregate_noise(self.read(features),
                                         {'ViDo': 21, 'KinhDo': 105, 'TenKhuVucTiengOn': 'Khu thử'}, 2)
                self.assertEqual(result['TiengOn'], round(200 + 10 * math.log10((1 + .01) / 2), 2))
                self.assertEqual(result['SoLanDo'], 2 * int(weight))
                self.assertEqual(result['SoO'], 2)
                self.assertEqual(result['DoDauTien'], '2023-01-01T00:00:00Z')
                self.assertEqual(result['DoGanNhat'], '2023-01-02T00:00:00Z')
                json.dumps(result, allow_nan=False)

    def test_rescaling_weights_preserves_the_same_energy_average(self):
        for scale in (1e-300, 1, 1e300):
            with self.subTest(scale=scale):
                features = []
                for value, weight in ((60, 1), (80, 3)):
                    feature = deepcopy(self.feature)
                    feature['properties'].update(laeq=value, measure_count=weight * scale)
                    features.append(feature)
                result = aggregate_noise(self.read(features),
                                         {'ViDo': 21, 'KinhDo': 105, 'TenKhuVucTiengOn': 'Khu thử'}, 2)
                expected = round(10 * math.log10((10**6 + 3 * 10**8) / 4), 2)
                self.assertEqual(result['TiengOn'], expected)

    def test_fractional_weights_are_summed_before_converting_the_measurement_count(self):
        feature = deepcopy(self.feature)
        feature['properties']['measure_count'] = 1.5
        result = aggregate_noise(self.read([feature, feature]),
                                 {'ViDo': 21, 'KinhDo': 105, 'TenKhuVucTiengOn': 'Khu thử'}, 2)
        self.assertEqual((result['TiengOn'], result['SoLanDo']), (60, 3))

    def test_bad_download_keeps_the_previous_cache_and_its_historical_times(self):
        cached = archive_bytes({'type': 'FeatureCollection', 'features': [self.feature]})
        response = MagicMock()
        response.content = archive_bytes({'features': None})
        with tempfile.TemporaryDirectory() as folder:
            store = NoiseData()
            store.path = Path(folder) / 'noise.zip'
            store.path.write_bytes(cached)
            now = store.path.stat().st_mtime + 86401
            location = {'ViDo': 21, 'KinhDo': 105, 'TenKhuVucTiengOn': 'Khu thử'}
            with patch('noise_data.time.time', return_value=now), \
                    patch('noise_data.requests.get', return_value=response) as get, \
                    self.assertLogs('noise_data', level='ERROR'):
                result = store.get(location, 2)
            get.assert_called_once()
            self.assertEqual(store.path.read_bytes(), cached)
            self.assertEqual(result['TiengOn'], 60)
            self.assertEqual(result['DoGanNhat'], '2023-01-02T00:00:00Z')
            self.assertEqual(result['SoLanDo'], 2)

    def test_future_cache_retries_by_elapsed_time_and_keeps_history_on_failure(self):
        cached = archive_bytes({'features': [self.feature]})
        updated_feature = deepcopy(self.feature)
        updated_feature['properties'].update(laeq=64, last_measure_ISO_8601='2023-02-01T00:00:00Z')
        replacement = archive_bytes({'features': [updated_feature]})
        response = MagicMock(content=replacement)
        location = {'ViDo': 21, 'KinhDo': 105, 'TenKhuVucTiengOn': 'Khu thử'}
        with tempfile.TemporaryDirectory() as folder:
            store = NoiseData()
            store.path = Path(folder) / 'noise.zip'
            store.path.write_bytes(cached)
            mtime = 1_700_000_000
            os.utime(store.path, (mtime, mtime))
            with patch('noise_data.time.time', return_value=mtime - 60) as wall_clock, \
                    patch('noise_data.time.monotonic', return_value=0) as elapsed_clock, \
                    patch('noise_data.requests.get', side_effect=[requests.ConnectionError('offline'), response]) as get:
                with self.assertLogs('noise_data', level='ERROR'):
                    original = store.get(location, 2)
                get.assert_called_once()
                self.assertEqual((original['TiengOn'], original['DoGanNhat']), (60, '2023-01-02T00:00:00Z'))
                self.assertEqual(store.path.read_bytes(), cached)

                wall_clock.return_value = mtime + 86400 + 1200
                elapsed_clock.return_value = 599
                self.assertEqual(store.get(location, 2), original)
                get.assert_called_once()

                wall_clock.return_value = mtime - 120
                elapsed_clock.return_value = 600
                refreshed = store.get(location, 2)
                self.assertEqual(get.call_count, 2)
                self.assertEqual((refreshed['TiengOn'], refreshed['DoGanNhat']), (64, '2023-02-01T00:00:00Z'))
                self.assertEqual(store.path.read_bytes(), replacement)

    def test_unreadable_download_keeps_the_previous_cache_and_its_historical_times(self):
        cached = archive_bytes({'features': [self.feature]})
        response = MagicMock(content=archive_bytes({'features': []}))
        location = {'ViDo': 21, 'KinhDo': 105, 'TenKhuVucTiengOn': 'Khu thử'}
        read = zipfile.ZipFile.read

        def read_member(archive, name):
            if archive.filename is None:
                raise zlib.error('damaged compression stream')
            return read(archive, name)

        with tempfile.TemporaryDirectory() as folder:
            store = NoiseData()
            store.path = Path(folder) / 'noise.zip'
            store.path.write_bytes(cached)
            now = store.path.stat().st_mtime + 86401
            with patch('noise_data.time.time', return_value=now), \
                    patch('noise_data.requests.get', return_value=response) as get, \
                    patch.object(zipfile.ZipFile, 'read', autospec=True, side_effect=read_member), \
                    self.assertLogs('noise_data', level='ERROR'):
                result = store.get(location, 2)
            get.assert_called_once()
            self.assertEqual(store.path.read_bytes(), cached)
            self.assertEqual((result['TiengOn'], result['DoGanNhat']), (60, '2023-01-02T00:00:00Z'))

    def test_unrelated_zip_download_does_not_replace_a_usable_cache(self):
        cached = archive_bytes({'type': 'FeatureCollection', 'features': [self.feature]})
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, 'w') as archive:
            archive.writestr('README.txt', 'No areas data')
        response = MagicMock()
        response.content = stream.getvalue()
        with tempfile.TemporaryDirectory() as folder:
            store = NoiseData()
            store.path = Path(folder) / 'noise.zip'
            store.path.write_bytes(cached)
            now = store.path.stat().st_mtime + 86401
            location = {'ViDo': 21, 'KinhDo': 105, 'TenKhuVucTiengOn': 'Khu thử'}
            with patch('noise_data.time.time', return_value=now), \
                    patch('noise_data.requests.get', return_value=response), \
                    self.assertLogs('noise_data', level='ERROR'):
                result = store.get(location, 2)
            self.assertEqual(store.path.read_bytes(), cached)
            self.assertEqual(result['TiengOn'], 60)
            self.assertEqual(result['DoGanNhat'], '2023-01-02T00:00:00Z')
            self.assertFalse(store.path.with_suffix('.tmp').exists())

    def test_corrupt_disk_cache_keeps_loaded_cells_then_recovers_from_valid_zip(self):
        cached = archive_bytes({'type': 'FeatureCollection', 'features': [self.feature]})
        location = {'ViDo': 21, 'KinhDo': 105, 'TenKhuVucTiengOn': 'Khu thử'}
        with tempfile.TemporaryDirectory() as folder:
            store = NoiseData()
            store.path = Path(folder) / 'noise.zip'
            store.path.write_bytes(cached)
            with patch('noise_data.time.time', return_value=store.path.stat().st_mtime + 10), \
                    patch('noise_data.requests.get') as get:
                expected = store.get(location, 2)
                cells = store.cells
                with zipfile.ZipFile(store.path, 'w') as archive:
                    depth = sys.getrecursionlimit() * 2
                    archive.writestr('test.areas.geojson', '[' * depth + '0' + ']' * depth)
                # Force a reload even on filesystems with coarse mtime resolution.
                store.loaded_mtime = -1
                with self.assertLogs('noise_data', level='ERROR'):
                    self.assertEqual(store.get(location, 2), expected)
                self.assertIs(store.cells, cells)
                self.assertEqual(store.loaded_mtime, -1)

                store.path.write_bytes(b'corrupt zip')
                with self.assertLogs('noise_data', level='ERROR'):
                    self.assertEqual(store.get(location, 2), expected)
                self.assertIs(store.cells, cells)
                self.assertEqual(store.loaded_mtime, -1)
                self.assertEqual(store.path.read_bytes(), b'corrupt zip')

                feature = deepcopy(self.feature)
                feature['properties']['laeq'] = 80
                feature['properties']['last_measure_ISO_8601'] = '2023-02-01T00:00:00Z'
                store.path.write_bytes(archive_bytes({'features': [feature]}))
                recovered = store.get(location, 2)
                self.assertEqual(recovered['TiengOn'], 80)
                self.assertEqual(recovered['DoGanNhat'], '2023-02-01T00:00:00Z')
                self.assertEqual(store.loaded_mtime, store.path.stat().st_mtime)
                get.assert_not_called()

    def test_missing_disk_cache_and_failed_download_keep_only_preloaded_cells(self):
        cached = archive_bytes({'features': [self.feature]})
        location = {'ViDo': 21, 'KinhDo': 105, 'TenKhuVucTiengOn': 'Khu thử'}
        with tempfile.TemporaryDirectory() as folder:
            store = NoiseData()
            store.path = Path(folder) / 'noise.zip'
            store.path.write_bytes(cached)
            now = store.path.stat().st_mtime + 10
            with patch('noise_data.time.time', return_value=now), \
                    patch('noise_data.time.monotonic', return_value=100):
                expected = store.get(location, 2)
                store.path.unlink()
                with patch('noise_data.requests.get', side_effect=requests.ConnectionError('offline')) as get:
                    with self.assertLogs('noise_data', level='ERROR'):
                        self.assertEqual(store.get(location, 2), expected)
                    self.assertEqual(store.get(location, 2), expected)
                    get.assert_called_once()
                self.assertFalse(store.path.exists())

                cold = NoiseData()
                cold.path = store.path
                cold.last_attempt = store.last_attempt
                self.assertIsNone(cold.get(location, 2))

    def test_cache_metadata_error_keeps_loaded_cells(self):
        location = {'ViDo': 21, 'KinhDo': 105, 'TenKhuVucTiengOn': 'Khu thử'}
        with tempfile.TemporaryDirectory() as folder:
            store = NoiseData()
            store.path = Path(folder) / 'noise.zip'
            store.path.write_bytes(archive_bytes({'features': [self.feature]}))
            mtime = store.path.stat().st_mtime
            with patch('noise_data.time.time', return_value=mtime + 10), \
                    patch('noise_data.requests.get') as get:
                expected = store.get(location, 2)
                self.assertEqual(expected['TiengOn'], 60)
                cells = store.cells
                with patch.object(type(store.path), 'stat', side_effect=PermissionError('cache unavailable')), \
                        self.assertLogs('noise_data', level='ERROR'):
                    self.assertEqual(store.get(location, 2), expected)
                self.assertIs(store.cells, cells)
                self.assertEqual(store.loaded_mtime, mtime)
                self.assertEqual(store.get(location, 2), expected)
                get.assert_not_called()

    def test_successful_download_populates_disk_and_loaded_cells(self):
        raw = archive_bytes({'features': [self.feature]})
        response = MagicMock(content=raw)
        location = {'ViDo': 21, 'KinhDo': 105, 'TenKhuVucTiengOn': 'Khu thử'}
        with tempfile.TemporaryDirectory() as folder:
            store = NoiseData()
            store.path = Path(folder) / 'noise.zip'
            with patch('noise_data.requests.get', return_value=response) as get:
                result = store.get(location, 2)
                self.assertEqual((result['TiengOn'], result['DoGanNhat']), (60, '2023-01-02T00:00:00Z'))
                self.assertEqual(store.path.read_bytes(), raw)
                self.assertEqual(store.loaded_mtime, store.path.stat().st_mtime)
                self.assertEqual(store.get(location, 2), result)
                get.assert_called_once()

    def test_corrupt_disk_without_loaded_cells_still_means_missing_noise(self):
        with tempfile.TemporaryDirectory() as folder:
            store = NoiseData()
            store.path = Path(folder) / 'noise.zip'
            store.path.write_bytes(b'corrupt zip')
            with patch('noise_data.time.time', return_value=store.path.stat().st_mtime + 10), \
                    patch('noise_data.requests.get') as get, self.assertLogs('noise_data', level='ERROR'):
                result = store.get({'ViDo': 21, 'KinhDo': 105, 'TenKhuVucTiengOn': 'Khu thử'}, 2)
            self.assertIsNone(result)
            self.assertIsNone(store.cells)
            get.assert_not_called()

    def test_valid_empty_zip_replaces_preloaded_noise_instead_of_reusing_old_cells(self):
        location = {'ViDo': 21, 'KinhDo': 105, 'TenKhuVucTiengOn': 'Khu thử'}
        with tempfile.TemporaryDirectory() as folder:
            store = NoiseData()
            store.path = Path(folder) / 'noise.zip'
            store.path.write_bytes(archive_bytes({'features': [self.feature]}))
            with patch('noise_data.time.time', return_value=store.path.stat().st_mtime + 10), \
                    patch('noise_data.requests.get') as get:
                self.assertEqual(store.get(location, 2)['TiengOn'], 60)
                store.path.write_bytes(archive_bytes({'features': []}))
                store.loaded_mtime = -1
                self.assertIsNone(store.get(location, 2))
                self.assertEqual(store.cells, [])
                self.assertEqual(store.loaded_mtime, store.path.stat().st_mtime)
                get.assert_not_called()


if __name__ == '__main__':
    unittest.main()
