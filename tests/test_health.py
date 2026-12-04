"""Readiness checks use mocked SQL connections, not the monitoring database."""

import unittest
from unittest.mock import MagicMock, patch

import pyodbc

import app as backend


class HealthTests(unittest.TestCase):
    def setUp(self):
        self.client = backend.app.test_client()

    def test_database_login_has_a_finite_timeout(self):
        with patch.object(backend.pyodbc, "connect") as connect, \
                patch.object(backend, "DB_CONNECT_TIMEOUT", 3):
            backend.get_conn()
        self.assertEqual(connect.call_args.kwargs["timeout"], 3)

    def test_ready_database_returns_200_and_closes_connection(self):
        conn = MagicMock()
        conn.cursor.return_value.execute.return_value.fetchone.return_value = (1,)
        with patch.object(backend, "get_conn", return_value=conn), \
                patch.object(backend, "fetch_environment") as fetch, \
                patch.object(backend.location_store, "ensure_schema") as schema:
            response = self.client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {"Flask": "ok", "Database": "ok"})
        conn.cursor.return_value.execute.assert_called_once_with("SELECT 1")
        conn.close.assert_called_once()
        self.assertEqual(conn.timeout, backend.DB_CONNECT_TIMEOUT)
        fetch.assert_not_called()
        schema.assert_not_called()

    def test_missing_or_unexpected_probe_result_is_not_healthy(self):
        for row in (None, (), (0,)):
            with self.subTest(row=row):
                conn = MagicMock()
                conn.cursor.return_value.execute.return_value.fetchone.return_value = row
                with patch.object(backend, "get_conn", return_value=conn):
                    response = self.client.get("/api/health")
                self.assertEqual(response.status_code, 503)
                self.assertEqual(response.get_json()["Database"], "unavailable")
                conn.close.assert_called_once()

    def test_connection_failure_returns_503_without_connection_details(self):
        with patch.object(backend, "get_conn", side_effect=pyodbc.Error("PWD=private-value;SERVER=private-host")):
            response = self.client.get("/api/health")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.get_json(), {"Flask": "ok", "Database": "unavailable"})
        self.assertNotIn("private", response.get_data(as_text=True))

    def test_query_failure_still_closes_connection(self):
        conn = MagicMock()
        conn.cursor.return_value.execute.side_effect = pyodbc.Error("private SQL details")
        with patch.object(backend, "get_conn", return_value=conn):
            response = self.client.get("/api/health")
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("private", response.get_data(as_text=True))
        conn.close.assert_called_once()

    def test_close_failure_returns_unavailable(self):
        conn = MagicMock()
        conn.cursor.return_value.execute.return_value.fetchone.return_value = (1,)
        conn.close.side_effect = pyodbc.Error("private cleanup details")
        with patch.object(backend, "get_conn", return_value=conn):
            response = self.client.get("/api/health")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.get_json()["Database"], "unavailable")
        conn.close.assert_called_once()

    def test_head_probes_database_without_returning_a_body(self):
        conn = MagicMock()
        conn.cursor.return_value.execute.return_value.fetchone.return_value = (1,)
        with patch.object(backend, "get_conn", return_value=conn):
            response = self.client.head("/api/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, b"")
        conn.close.assert_called_once()

    def test_post_is_rejected_without_opening_a_connection(self):
        with patch.object(backend, "get_conn") as connect:
            response = self.client.post("/api/health")
        self.assertEqual(response.status_code, 405)
        connect.assert_not_called()


if __name__ == "__main__":
    unittest.main()
