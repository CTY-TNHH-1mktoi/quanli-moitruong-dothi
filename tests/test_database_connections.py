"""Check connection cleanup and transaction boundaries without SQL Server."""

from datetime import datetime
import unittest
from unittest.mock import MagicMock, patch

import pyodbc

import app as backend
from air_quality_map import AirMapRepository
from environment_reports import ReportRepository
from location_catalog import LocationStore, get_location


class DatabaseConnectionTests(unittest.TestCase):
    def setUp(self):
        self.conn = MagicMock()
        self.conn.__enter__.return_value = self.conn
        self.cur = self.conn.cursor.return_value
        self.cur.fetchall.return_value = []
        self.cur.fetchone.return_value = (17,)
        self.cur.description = []
        self.readings = {"PM25": 50, "PM10": 20, "NhietDo": 25, "DoAm": 60, "TiengOn": None}

    def assert_closed_transaction(self, error=None):
        self.conn.close.assert_called_once_with()
        self.conn.__exit__.assert_called_once()
        self.assertIs(self.conn.__exit__.call_args.args[0], error)

    def test_queries_close_after_success_and_failure(self):
        for failure in (False, True):
            with self.subTest(failure=failure):
                self.conn.reset_mock()
                self.cur.execute.side_effect = pyodbc.Error("query failed") if failure else None
                with patch.object(backend, "get_conn", return_value=self.conn):
                    if failure:
                        with self.assertRaises(pyodbc.Error):
                            backend.query("SELECT 1")
                    else:
                        self.assertEqual(backend.query("SELECT 1"), [])
                self.assert_closed_transaction(pyodbc.Error if failure else None)

    def test_transaction_exit_failure_still_closes_connection(self):
        self.conn.__exit__.side_effect = pyodbc.Error("transaction failed")
        with patch.object(backend, "get_conn", return_value=self.conn), self.assertRaises(pyodbc.Error):
            backend.query("SELECT 1")
        self.conn.close.assert_called_once_with()

    def test_monitoring_save_closes_and_only_caches_after_commit(self):
        for failing_step in (None, "INSERT INTO CanhBao", "INSERT INTO PhanTichAI", "UPDATE NguonDL", "commit"):
            with self.subTest(failing_step=failing_step):
                self.conn.reset_mock()

                def execute(sql, *params):
                    if failing_step and failing_step in sql:
                        raise pyodbc.Error("write failed")
                    return self.cur

                cache = {}

                def end_transaction(exc_type, _exc, _traceback):
                    self.assertEqual(cache, {})
                    if exc_type is None and failing_step == "commit":
                        raise pyodbc.Error("commit failed")

                self.cur.execute.side_effect = execute
                self.conn.__exit__.side_effect = end_transaction
                with patch.object(backend, "get_conn", return_value=self.conn), \
                        patch.object(backend, "fetch_environment", return_value=self.readings), \
                        patch.object(backend, "predict_environment", return_value={"TrangThai": "mock"}), \
                        patch.object(backend, "environment_cache", cache), \
                        patch.object(backend.app.logger, "exception"), \
                        backend.app.test_request_context():
                    response = backend.update_environment(get_location("tphcm"))
                if failing_step:
                    self.assertEqual(response[1], 503)
                    self.assertEqual(cache, {})
                else:
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(cache["tphcm"]["result"]["Manguon"], 17)
                self.conn.commit.assert_not_called()
                write_error = failing_step and failing_step != "commit"
                self.assert_closed_transaction(pyodbc.Error if write_error else None)

    def test_report_operations_close_on_success_and_sql_failure(self):
        for operation in ("schema", "create", "list", "get"):
            for failure in (False, True):
                with self.subTest(operation=operation, failure=failure):
                    self.conn.reset_mock()
                    self.cur.execute.side_effect = pyodbc.Error("report failed") if failure else None
                    self.cur.fetchone.return_value = ('{}',) if operation == "get" else (17,)
                    repo = ReportRepository(lambda: self.conn, lambda cursor: [])
                    repo._schema_ready = operation != "schema"
                    run = {"schema": repo.ensure_schema, "create": lambda: repo.create(7),
                           "list": lambda: repo.list(10), "get": lambda: repo.get(17)}[operation]
                    if failure:
                        with self.assertRaises(pyodbc.Error):
                            run()
                    else:
                        run()
                    self.assert_closed_transaction(pyodbc.Error if failure else None)
                    self.conn.commit.assert_not_called()
                    if operation == "schema":
                        self.assertEqual(repo._schema_ready, not failure)

    def test_report_schema_stays_unready_when_commit_fails(self):
        self.conn.__exit__.side_effect = pyodbc.Error("report schema commit failed")
        repo = ReportRepository(lambda: self.conn, lambda cursor: [])
        with self.assertRaisesRegex(pyodbc.Error, "report schema commit failed"):
            repo.ensure_schema()
        self.conn.commit.assert_not_called()
        self.assert_closed_transaction()
        self.assertFalse(repo._schema_ready)

    def test_location_schema_failure_closes_and_can_be_retried(self):
        store = LocationStore(lambda: self.conn)
        self.cur.execute.side_effect = pyodbc.Error("migration failed")
        with self.assertRaises(pyodbc.Error):
            store.ensure_schema()
        self.assertFalse(store.ready)
        self.assert_closed_transaction(pyodbc.Error)
        self.conn.reset_mock()
        self.cur.execute.side_effect = None
        self.conn.__exit__.side_effect = pyodbc.Error("migration commit failed")
        with self.assertRaisesRegex(pyodbc.Error, "migration commit failed"):
            store.ensure_schema()
        self.assertFalse(store.ready)
        self.conn.commit.assert_not_called()
        self.assert_closed_transaction()
        self.conn.reset_mock()
        self.conn.__exit__.side_effect = None
        store.ensure_schema()
        self.assertTrue(store.ready)
        self.conn.commit.assert_not_called()
        self.assert_closed_transaction()

    def test_air_map_schema_and_read_close_on_sql_failure(self):
        for ready in (False, True):
            with self.subTest(schema_ready=ready):
                self.conn.reset_mock()
                repo = AirMapRepository(lambda: self.conn)
                repo.ready = ready
                self.cur.execute.side_effect = pyodbc.Error("map failed")
                with self.assertRaises(pyodbc.Error):
                    repo.get_samples([(21, 105)])
                self.assert_closed_transaction(pyodbc.Error)
                self.assertEqual(repo.cache, {})

    def test_air_map_schema_marks_ready_only_after_commit(self):
        repo = AirMapRepository(lambda: self.conn)
        self.conn.__exit__.side_effect = pyodbc.Error("map schema commit failed")
        with self.assertRaisesRegex(pyodbc.Error, "map schema commit failed"):
            repo._ensure_schema()
        self.assertFalse(repo.ready)
        self.conn.commit.assert_not_called()
        self.assert_closed_transaction()
        self.conn.reset_mock()
        self.conn.__exit__.side_effect = None
        repo._ensure_schema()
        self.assertTrue(repo.ready)
        self.conn.commit.assert_not_called()
        self.assert_closed_transaction()

    def test_air_map_save_closes_without_caching_a_failed_transaction(self):
        repo = AirMapRepository(lambda: self.conn)
        repo.ready = True
        response = MagicMock()
        response.json.return_value = {"current": {"time": datetime(2026, 10, 7).isoformat(), "us_aqi": 75}}
        self.conn.__exit__.side_effect = [None, pyodbc.Error("map commit failed")]
        with patch("air_quality_map.requests.get", return_value=response), \
                self.assertRaisesRegex(pyodbc.Error, "map commit failed"):
            repo.get_samples([(21, 105)])
        self.assertEqual(repo.cache, {})
        self.conn.commit.assert_not_called()
        self.assertEqual(self.conn.close.call_count, 2)  # cache read and attempted save
        self.assertEqual(self.conn.__exit__.call_count, 2)
        self.conn.__exit__.assert_called_with(None, None, None)


if __name__ == "__main__":
    unittest.main()
