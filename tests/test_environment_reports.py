from datetime import datetime
import json
import unittest
from unittest.mock import MagicMock, patch

from flask import Flask
import pyodbc

from environment_reports import build_report, create_report_blueprint


class ReportAnalysisTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 10, 7, 12)
        self.rows = [
            {"Manguon": 1, "TenNguon": "Open-Meteo Hà Nội", "ThoiGian": "2026-10-07T09:00:00",
             "PM25": 10, "PM10": 20, "NhietDo": 28, "DoAm": 60, "TiengOn": 80},
            {"Manguon": 2, "TenNguon": "Open-Meteo Hà Nội", "ThoiGian": "2026-10-07T11:00:00",
             "PM25": 50, "PM10": 120, "NhietDo": 36, "DoAm": 90, "TiengOn": 90},
        ]
        self.alerts = [
            {"Macanhbao": 1, "Manguon": 2, "LoaiCanhBao": "PM2.5", "MucDo": "Trung bình",
             "NoiDung": "Bụi cao", "ThoiGian": "2026-10-07T11:00:00"},
            {"Macanhbao": 2, "Manguon": 2, "LoaiCanhBao": "Tiếng ồn", "MucDo": "Cao",
             "NoiDung": "Tiếng ồn tổng hợp cao", "ThoiGian": "2026-10-07T11:00:00"},
        ]

    def test_statistics_and_alert_percentages_use_correct_denominators(self):
        report = build_report(self.rows, self.alerts, 1, self.now)
        pm = report["ChiSo"][0]
        self.assertEqual((pm["TrungBinh"], pm["ThapNhat"], pm["CaoNhat"], pm["ThayDoi"]), (30, 10, 50, 40))
        self.assertEqual(pm["TyLeNguongLuuY"], 50)
        self.assertEqual(report["TongQuan"]["SoCanhBao"], 2)
        self.assertEqual(report["TongQuan"]["SoCanhBaoCao"], 1)
        self.assertEqual(report["TongQuan"]["TyLeBanGhiCoCanhBao"], 50)
        self.assertEqual(len(report["XuHuong"]), 2)
        self.assertTrue(report["QuyHoach"] and report["XuLySuCo"])

    def test_missing_and_nonfinite_values_are_not_zero_or_json_nan(self):
        self.rows[0]["PM25"] = None
        self.rows[1]["PM25"] = float("nan")
        report = build_report(self.rows, [], 7, self.now)
        pm = report["ChiSo"][0]
        self.assertEqual(pm["SoBanGhi"], 0)
        self.assertIsNone(pm["TrungBinh"])
        self.assertIsNone(pm["TyLeNguongLuuY"])
        self.assertIsNone(pm["ThayDoi"])
        json.dumps(report, allow_nan=False)

    def test_noise_is_not_averaged_as_arithmetic_decibels(self):
        noise = build_report(self.rows, [], 7, self.now)["ChiSo"][-1]
        self.assertIsNone(noise["TrungBinh"])
        self.assertIsNone(noise["ThayDoi"])
        self.assertEqual(noise["GanNhat"], 90)
        self.assertEqual(noise["LoaiDuLieu"], "tong_hop_khu_vuc")

    def test_negative_dust_and_out_of_range_humidity_are_missing_in_statistics(self):
        for field, values in (("PM25", (-0.01, -50)), ("PM10", (-0.01, -50)),
                              ("DoAm", (-0.01, 100.01, 999))):
            for value in values:
                with self.subTest(field=field, value=value):
                    rows = [{**self.rows[0], field: value}, dict(self.rows[1])]
                    report = build_report(rows, self.alerts, 1, self.now)
                    metric = next(item for item in report["ChiSo"] if item["Truong"] == field)
                    self.assertEqual((metric["SoBanGhi"], metric["SoThieu"]), (1, 1))
                    self.assertEqual(metric["TrungBinh"], self.rows[1][field])
                    self.assertIsNone(metric["ThayDoi"])
                    self.assertIsNone(report["DuLieu"][0][field])
                    self.assertEqual(rows[0][field], value)
                    self.assertEqual(report["DuLieu"][0]["ThoiGian"], rows[0]["ThoiGian"])
                    self.assertEqual(report["CanhBao"], list(reversed(self.alerts)))
                    if field == "PM25":
                        self.assertEqual(report["XuHuong"][0]["SoBanGhiPM25"], 0)
                        self.assertIsNone(report["XuHuong"][0]["TrungBinhPM25"])
                    json.dumps(report, allow_nan=False)

    def test_zero_humidity_limits_and_negative_temperature_or_noise_are_preserved(self):
        for humidity in (0, 100):
            with self.subTest(humidity=humidity):
                values = {"PM25": 0, "PM10": 0, "DoAm": humidity, "NhietDo": -3.5, "TiengOn": -1}
                report = build_report([{**self.rows[0], **values}], [], 1, self.now)
                for metric in report["ChiSo"]:
                    self.assertEqual(metric["GanNhat"], values[metric["Truong"]])
                    self.assertEqual((metric["SoBanGhi"], metric["SoThieu"]), (1, 0))

    def test_only_invalid_humidity_does_not_produce_humidity_advice(self):
        rows = [{**row, "DoAm": value} for row, value in zip(self.rows, (-1, 101))]
        report = build_report(rows, [], 7, self.now)
        humidity = next(item for item in report["ChiSo"] if item["Truong"] == "DoAm")
        self.assertEqual((humidity["SoBanGhi"], humidity["SoThieu"]), (0, 2))
        self.assertIsNone(humidity["TrungBinh"])
        self.assertIsNone(humidity["TyLeNguongLuuY"])
        self.assertFalse(any("độ ẩm" in item["TieuDe"] for item in report["XuLySuCo"]))

    def test_empty_period_is_not_reported_as_safe(self):
        report = build_report([], self.alerts, 30, self.now)
        self.assertEqual(report["TongQuan"]["MucUuTien"], "Chưa có dữ liệu")
        self.assertIsNone(report["TongQuan"]["TyLeBanGhiCoCanhBao"])
        self.assertEqual(report["CanhBao"], [])
        self.assertIn("Không có bản ghi", report["GhiChu"][0])

    def test_hourly_and_daily_buckets_preserve_missing_dates(self):
        report = build_report(self.rows, [], 7, self.now)
        self.assertEqual(len(report["XuHuong"]), 1)
        self.assertEqual(report["XuHuong"][0]["TrungBinhPM25"], 30)
        self.assertEqual(report["XuHuong"][0]["SoBanGhiPM25"], 2)


class ReportRouteTests(unittest.TestCase):
    def setUp(self):
        self.repository_patch = patch("environment_reports.ReportRepository")
        self.repository = self.repository_patch.start().return_value
        self.addCleanup(self.repository_patch.stop)
        application = Flask(__name__)
        application.register_blueprint(create_report_blueprint(lambda: None, lambda cursor: []))
        self.client = application.test_client()

    def test_invalid_periods_do_not_create_database_reports(self):
        for days in [None, True, "7", 0, 2, 31, []]:
            self.assertEqual(self.client.post("/api/baocao", json={"days": days}).status_code, 400)
        self.repository.create.assert_not_called()

    def test_save_and_reopen_use_the_stored_snapshot(self):
        saved = {"MaBaoCao": 17, "TongQuan": {"SoBanGhi": 42}, "SoNgay": 7}
        self.repository.create.return_value = saved
        self.repository.get.return_value = saved
        created = self.client.post("/api/baocao", json={"days": 7})
        reopened = self.client.get("/api/baocao/17")
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.get_json(), reopened.get_json())
        self.repository.create.assert_called_once_with(7, "hanoi")
        self.repository.get.assert_called_once_with(17, "hanoi")

    def test_selected_place_is_sent_to_every_repository_operation(self):
        self.repository.create.return_value = {"MaBaoCao": 18}
        self.repository.list.return_value = []
        self.repository.get.return_value = None
        self.assertEqual(self.client.post("/api/baocao", json={"days": 7, "location": "tphcm"}).status_code, 201)
        self.assertEqual(self.client.get("/api/baocao?location=tphcm&offset=10").status_code, 200)
        self.assertEqual(self.client.get("/api/baocao/17?location=tphcm").status_code, 404)
        self.repository.create.assert_called_once_with(7, "tphcm")
        self.repository.list.assert_called_once_with(10, 10, "tphcm")
        self.repository.get.assert_called_once_with(17, "tphcm")

    def test_unknown_place_does_not_read_or_save_a_report(self):
        for path in ["/api/baocao?location=unknown", "/api/baocao/17?location=unknown"]:
            self.assertEqual(self.client.get(path).status_code, 400)
        self.assertEqual(self.client.post("/api/baocao", json={"days": 7, "location": "unknown"}).status_code, 400)
        self.repository.create.assert_not_called()
        self.repository.list.assert_not_called()
        self.repository.get.assert_not_called()

    def test_unknown_saved_report_returns_404(self):
        self.repository.get.return_value = None
        self.assertEqual(self.client.get("/api/baocao/9999").status_code, 404)

    def test_report_ids_outside_sql_int_range_do_not_reach_the_database(self):
        self.repository.get.return_value = None
        for report_id in (0, 2147483648, 10 ** 30):
            with self.subTest(report_id=report_id):
                response = self.client.get(f"/api/baocao/{report_id}?location=tphcm")
                self.assertEqual(response.status_code, 404)
                self.assertIn("Không tìm thấy", response.get_json()["loi"])
        self.repository.get.assert_not_called()

    def test_largest_sql_int_report_id_is_still_looked_up(self):
        self.repository.get.return_value = None
        self.assertEqual(self.client.get("/api/baocao/2147483647").status_code, 404)
        self.repository.get.assert_called_once_with(2147483647, "hanoi")

    def test_sql_failure_does_not_claim_a_report_was_saved(self):
        self.repository.create.side_effect = pyodbc.Error("private server details")
        with self.assertLogs(level="ERROR"):
            response = self.client.post("/api/baocao", json={"days": 7})
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("private", response.get_json()["loi"])


class StoredReportTests(unittest.TestCase):
    """Read actual repository code against a mocked stored SQL row."""

    def setUp(self):
        self.conn = MagicMock()
        self.conn.__enter__.return_value = self.conn
        self.cursor = self.conn.cursor.return_value
        self.convert_rows = MagicMock(return_value=[])
        application = Flask(__name__)
        application.register_blueprint(create_report_blueprint(lambda: self.conn, self.convert_rows))
        self.client = application.test_client()
        schema = patch("environment_reports.ReportRepository.ensure_schema")
        schema.start()
        self.addCleanup(schema.stop)

    def test_alerts_with_missing_types_and_times_can_be_saved_and_reopened(self):
        collected = "2026-12-16T09:00:00"
        rows = [{"Manguon": 9, "TenNguon": "Open-Meteo Hà Nội", "ThoiGian": collected}]
        alerts = [
            {"Macanhbao": 4, "Manguon": 9, "LoaiCanhBao": None, "MucDo": "Cao", "ThoiGian": None},
            {"Macanhbao": 3, "Manguon": 9, "LoaiCanhBao": "PM2.5", "MucDo": "Cao", "ThoiGian": collected},
            {"Macanhbao": 2, "Manguon": 9, "LoaiCanhBao": "PM2.5", "MucDo": None, "ThoiGian": None},
            {"Macanhbao": 1, "Manguon": 9, "LoaiCanhBao": None, "MucDo": None, "ThoiGian": None},
        ]
        self.convert_rows.side_effect = [rows, alerts]
        self.cursor.fetchone.return_value = (17,)
        with patch("environment_reports.datetime", wraps=datetime) as clock:
            clock.now.return_value = datetime(2026, 12, 16, 10)
            response = self.client.post("/api/baocao", json={"days": 1})

        self.assertEqual(response.status_code, 201)
        report = response.get_json()
        self.assertEqual(report["CanhBao"], [alerts[1], alerts[0], *alerts[2:]])
        self.assertEqual(report["TongQuan"]["SoCanhBao"], 4)
        self.assertEqual(report["CanhBaoTheoLoai"], [
            {"LoaiCanhBao": "PM2.5", "SoCanhBao": 2, "SoCanhBaoCao": 1, "GanNhat": collected},
            {"LoaiCanhBao": None, "SoCanhBao": 2, "SoCanhBaoCao": 1, "GanNhat": None},
        ])
        self.conn.commit.assert_not_called()
        self.conn.__exit__.assert_called_once_with(None, None, None)
        insert = self.cursor.execute.call_args.args
        self.assertIn("INSERT INTO dbo.BaoCaoMT", insert[0])
        self.cursor.fetchone.return_value = (insert[-2],)
        reopened = self.client.get("/api/baocao/17")
        self.assertEqual(reopened.status_code, 200)
        self.assertEqual(reopened.get_json(), report)

    def test_save_returns_503_when_the_transaction_commit_fails(self):
        self.cursor.fetchone.return_value = (17,)
        self.conn.__exit__.side_effect = pyodbc.Error("report commit failed")
        with self.assertLogs(self.client.application.logger, level="ERROR"):
            response = self.client.post("/api/baocao", json={"days": 1})
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("MaBaoCao", response.get_json())
        self.conn.commit.assert_not_called()
        self.conn.__exit__.assert_called_once_with(None, None, None)
        self.conn.close.assert_called_once_with()

    def test_corrupt_stored_content_returns_503_without_exposing_it(self):
        for content in (None, '{"private":', "null", "[]", "12", "true", '"private"',
                        '{"value": NaN}', '{"value": Infinity}', '{"value": 1e999}'):
            with self.subTest(content=content):
                self.conn.reset_mock()
                self.cursor.fetchone.return_value = (content,)
                with self.assertLogs(level="ERROR"):
                    response = self.client.get("/api/baocao/17")
                self.assertEqual(response.status_code, 503)
                self.assertNotIn("private", response.get_data(as_text=True))
                self.conn.close.assert_called_once_with()

    def test_snapshot_cannot_claim_a_different_or_invalid_location(self):
        for location in (None, [], "private", {}, {"MaDiaDiem": "tphcm"}):
            with self.subTest(location=location):
                self.cursor.fetchone.return_value = (json.dumps({"DiaDiem": location}),)
                with self.assertLogs(level="ERROR"):
                    response = self.client.get("/api/baocao/17")
                self.assertEqual(response.status_code, 503)

    def test_saved_measurements_cannot_belong_to_another_location(self):
        for identifier in ("tphcm", "", None, True, [], {}):
            with self.subTest(identifier=identifier):
                saved = {"DiaDiem": {"MaDiaDiem": "hanoi"}, "DuLieu": [
                    {"Manguon": 1, "MaDiaDiem": "hanoi"},
                    {"Manguon": 2, "MaDiaDiem": identifier, "PM25": 123}]}
                self.cursor.fetchone.return_value = (json.dumps(saved),)
                self.conn.reset_mock()
                with self.assertLogs(level="ERROR"):
                    response = self.client.get("/api/baocao/17")
                self.assertEqual(response.status_code, 503)
                self.assertNotIn("123", response.get_data(as_text=True))
                self.conn.close.assert_called_once_with()
                self.conn.commit.assert_not_called()

    def test_legacy_snapshot_still_checks_any_explicit_measurement_location(self):
        self.cursor.fetchone.return_value = ('{"DuLieu": [{"MaDiaDiem": "tphcm"}]}',)
        with self.assertLogs(level="ERROR"):
            response = self.client.get("/api/baocao/17")
        self.assertEqual(response.status_code, 503)

    def test_malformed_saved_measurement_lists_are_not_returned(self):
        for rows in (None, {}, "private", [None], [[]], ["private"], [12]):
            with self.subTest(rows=rows):
                self.cursor.fetchone.return_value = (json.dumps({"DuLieu": rows}),)
                with self.assertLogs(level="ERROR"):
                    response = self.client.get("/api/baocao/17")
                self.assertEqual(response.status_code, 503)
                self.assertNotIn("private", response.get_data(as_text=True))

    def test_malformed_saved_analysis_sections_are_not_returned(self):
        report = build_report([], [], 7, datetime(2026, 12, 16, 10))
        object_lists = ("ChiSo", "XuHuong", "CanhBaoTheoLoai", "QuyHoach", "XuLySuCo", "Nguon")
        invalid_sections = [(field, value) for field in object_lists for value in ({}, ["private"])]
        invalid_sections += [("TongQuan", None), ("TongQuan", []), ("GhiChu", {}), ("GhiChu", [{}])]
        for field, value in invalid_sections:
            with self.subTest(field=field, value=value):
                saved = {**report, field: value}
                self.cursor.fetchone.return_value = (json.dumps(saved),)
                self.conn.reset_mock()
                with self.assertLogs(level="ERROR"):
                    response = self.client.get("/api/baocao/17")
                self.assertEqual(response.status_code, 503)
                self.assertNotIn("private", response.get_data(as_text=True))
                self.conn.close.assert_called_once_with()
                self.conn.commit.assert_not_called()

    def test_matching_and_legacy_measurements_keep_their_saved_values(self):
        for rows in ([], [{"MaDiaDiem": "tphcm", "PM25": 0,
                           "ThoiGian": "2023-01-02T09:00:00"}],
                     [{"PM25": None, "ThoiGian": "2023-01-02T09:00:00"}]):
            with self.subTest(rows=rows):
                saved = {"DuLieu": rows, "ThoiGianTao": "2023-01-02T10:00:00"}
                self.cursor.fetchone.return_value = (json.dumps(saved),)
                response = self.client.get("/api/baocao/17?location=tphcm")
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.get_json()["DuLieu"], rows)
                self.assertEqual(response.get_json()["ThoiGianTao"], saved["ThoiGianTao"])

    def test_valid_snapshot_preserves_saved_values_and_times(self):
        saved = {"DiaDiem": {"MaDiaDiem": "hanoi", "Ten": "Tên khi lưu"},
                 "ThoiGianTao": "2023-01-02T09:00:00", "ChiSo": [{"GanNhat": None}]}
        self.cursor.fetchone.return_value = (json.dumps(saved),)
        response = self.client.get("/api/baocao/17")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {**saved, "MaBaoCao": 17})

    def test_saved_alerts_must_reference_a_measurement_in_the_report(self):
        for identifier in (3, None, True, False, 1.0, "1", [], {}, 2147483648):
            with self.subTest(identifier=identifier):
                saved = {"DuLieu": [{"Manguon": 1}, {"Manguon": 2}],
                         "CanhBao": [{"Manguon": identifier, "NoiDung": "private alert"}]}
                self.cursor.fetchone.return_value = (json.dumps(saved),)
                self.conn.reset_mock()
                with self.assertLogs(level="ERROR"):
                    response = self.client.get("/api/baocao/17")
                self.assertEqual(response.status_code, 503)
                self.assertNotIn("private", response.get_data(as_text=True))
                self.conn.close.assert_called_once_with()
                self.conn.commit.assert_not_called()

    def test_saved_alerts_require_an_object_list(self):
        for alerts in (None, {}, "private", [None], [[]], ["private"], [12]):
            with self.subTest(alerts=alerts):
                self.cursor.fetchone.return_value = (json.dumps({"CanhBao": alerts}),)
                with self.assertLogs(level="ERROR"):
                    response = self.client.get("/api/baocao/17")
                self.assertEqual(response.status_code, 503)
                self.assertNotIn("private", response.get_data(as_text=True))

    def test_invalid_measurement_ids_do_not_authorize_a_saved_alert(self):
        for identifier in (None, True, 1.0, "1", [], {}, 0, -1, 2147483648):
            with self.subTest(identifier=identifier):
                saved = {"DuLieu": [{"Manguon": identifier}], "CanhBao": [{"Manguon": identifier}]}
                self.cursor.fetchone.return_value = (json.dumps(saved),)
                with self.assertLogs(level="ERROR"):
                    response = self.client.get("/api/baocao/17")
                self.assertEqual(response.status_code, 503)

    def test_matching_and_legacy_alerts_keep_their_values_and_historical_times(self):
        alert = {"Manguon": 2147483647, "MucDo": "Cao", "NoiDung": "Nội dung khi lưu",
                 "ThoiGian": "2023-01-02T09:00:00"}
        cases = [{"DuLieu": [{"Manguon": 2147483647}], "CanhBao": [alert]},
                 {"DuLieu": [], "CanhBao": []}, {"CanhBao": [alert]}]
        for content in cases:
            with self.subTest(content=content):
                saved = {**content, "ThoiGianTao": "2023-01-02T10:00:00"}
                self.cursor.fetchone.return_value = (json.dumps(saved),)
                response = self.client.get("/api/baocao/17")
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.get_json()["CanhBao"], content["CanhBao"])
                self.assertEqual(response.get_json()["ThoiGianTao"], saved["ThoiGianTao"])

    def test_legacy_snapshot_without_location_and_missing_row_still_work(self):
        self.cursor.fetchone.return_value = ('{"SoNgay": 7}',)
        response = self.client.get("/api/baocao/17?location=tphcm")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["DiaDiem"]["MaDiaDiem"], "tphcm")
        self.cursor.fetchone.return_value = None
        self.assertEqual(self.client.get("/api/baocao/17").status_code, 404)


if __name__ == "__main__":
    unittest.main()
