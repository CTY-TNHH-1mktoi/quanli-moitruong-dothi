"""NoiseCapture fixtures use in-memory ZIPs and a temporary cache, without network."""

from copy import deepcopy
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch
import zipfile

from noise_data import NoiseData, read_cells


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


if __name__ == '__main__':
    unittest.main()
