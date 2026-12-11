"""Source clocks are validated without reading SQL, APIs or model files."""

from datetime import datetime
import unittest

from source_time import parse_source_time


class SourceTimeTests(unittest.TestCase):
    def test_calendar_dates_need_an_explicit_clock(self):
        for value in (None, True, 123, [], {}, '', '2026-12-05', '20261205', '2026-W49-6',
                      '2026-12-05X09:45', '2026-12-05T0945', '2026-12-05T25:00',
                      '2026-02-30T09:00', '2026-12-05T09:45+25:00'):
            with self.subTest(value=value):
                self.assertIsNone(parse_source_time(value))

    def test_historical_clocks_and_offsets_keep_their_instants(self):
        for value in ('2023-01-02T09:45', '2023-01-02 09:45:12',
                      '2023-01-02T09:45:12.123456+07:00', '2023-01-02T02:45:12Z',
                      '2023-01-02T09:45:12+0700', '2023-01-02T00:45:12-02:00'):
            with self.subTest(value=value):
                self.assertEqual(parse_source_time(value), datetime.fromisoformat(value))


if __name__ == '__main__':
    unittest.main()
