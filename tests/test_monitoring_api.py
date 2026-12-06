"""Monitoring routes use SQL/API mocks and never start a server or collector."""

import unittest
from unittest.mock import patch

import pyodbc

import app as backend


class MonitoringLocationTests(unittest.TestCase):
    def setUp(self):
        self.client = backend.app.test_client()

    def test_invalid_place_is_rejected_before_schema_or_query(self):
        paths = ["/api/dulieu/moinhat", "/api/dulieu/lichsu", "/api/canhbao", "/api/phantich"]
        with patch.object(backend.location_store, "ensure_schema", side_effect=pyodbc.Error("offline")) as schema, \
                patch.object(backend, "query") as query:
            for path in paths:
                for identifier in ("unknown", ""):
                    with self.subTest(path=path, identifier=identifier):
                        response = self.client.get(path, query_string={"location": identifier})
                        self.assertEqual(response.status_code, 400)
                        self.assertIn("Địa điểm không hợp lệ", response.get_json()["loi"])
            schema.assert_not_called()
            query.assert_not_called()


if __name__ == "__main__":
    unittest.main()
