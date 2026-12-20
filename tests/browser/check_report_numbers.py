"""Broken numeric report fields cannot replace the visible or exported snapshot."""

from copy import deepcopy
import csv
import io
import json
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import expect, sync_playwright

from common import OUTPUT, ROOT
from offline import mock_dashboard, static_dashboard
from report_fixture import saved_report


def run():
    place = next(item for item in json.loads((ROOT / "locations.json").read_text(encoding="utf-8"))
                 if item["MaDiaDiem"] == "hanoi")
    invalid = [(["DuLieu", 0, field], value)
               for field in ("PM25", "PM10", "NhietDo", "DoAm", "TiengOn")
               for value in ("0", False, float("inf"))]
    invalid += [(["DuLieu", 0, "PM25"], value) for value in ("", [], {})]
    invalid += [(["ChiSo", 0, field], "0") for field in
                ("TrungBinh", "ThapNhat", "CaoNhat", "GanNhat", "ThayDoi", "TyLeNguongLuuY")]
    invalid += [(["XuHuong", 0, field], "0") for field in ("TrungBinhPM25", "CaoNhatPM25")]
    invalid += [(["TongQuan", "TyLeBanGhiCoCanhBao"], False)]
    invalid += [(["ChiSo", 0, "SoBanGhi"], "35"), (["ChiSo", 0, "VuotNguongLuuY"], True),
                (["XuHuong", 0, "SoBanGhi"], -1), (["XuHuong", 0, "SoBanGhiPM25"], .5),
                (["CanhBaoTheoLoai", 0, "SoCanhBao"], False),
                (["CanhBaoTheoLoai", 0, "SoCanhBaoCao"], "0"), (["Nguon", 0, "SoBanGhi"], None)]
    results = []
    with static_dashboard() as base, sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge", headless=True)
        try:
            for width in (1280, 390, 320):
                context = browser.new_context(viewport={"width": width, "height": 900}, accept_downloads=True)
                calls = mock_dashboard(context)
                page = context.new_page()
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                payload = saved_report(place, 30)

                def reports(route):
                    path = urlparse(route.request.url).path
                    calls.append((path, route.request.method))
                    if path == "/api/baocao" and route.request.method == "GET":
                        data = [{**saved_report(place, identifier), "SoBanGhi": 35, "SoCanhBao": 0}
                                for identifier in (31, 30)]
                    elif path.endswith("/31"):
                        data = saved_report(place, 31)
                    else:
                        data = payload
                    route.fulfill(body=json.dumps(data).replace("Infinity", "1e309"),
                                  content_type="application/json")

                page.route("**/api/baocao?**", reports)
                page.route("**/api/baocao/*", reports)
                page.route("**/api/baocao", reports)
                page.goto(base + "/#reports", wait_until="domcontentloaded")
                history = page.locator("#reportHistory")
                output = page.locator("#reportOutput")
                expect(history).to_have_attribute("aria-busy", "false")
                original = output.inner_text()

                def download_csv():
                    with page.expect_download() as download:
                        page.locator("#reportCsv").click()
                    return download.value.suggested_filename, Path(download.value.path()).read_bytes()

                original_csv = download_csv()
                for path, value in invalid:
                    payload = saved_report(place, 30)
                    payload["CanhBaoTheoLoai"] = [{"LoaiCanhBao": "PM2.5", "SoCanhBao": 1, "SoCanhBaoCao": 0}]
                    target = payload
                    for key in path[:-1]:
                        target = target[key]
                    target[path[-1]] = value
                    history.locator('[data-report-id="30"]').click()
                    expect(history).to_have_attribute("aria-busy", "false")
                    expect(page.locator("#reportErrorText")).to_contain_text("số liệu không đúng định dạng")
                    expect(page.locator("#reportRetry")).to_be_focused()
                    assert output.inner_text() == original, (path, value)
                    expect(page.locator("#reportCreate")).to_be_enabled()
                    expect(page.locator("#reportCsv")).to_be_enabled()
                    expect(page.locator("#locationSelect")).to_be_enabled()
                assert download_csv() == original_csv, "An invalid detail changed the CSV snapshot"

                # The POST response passes through the same validation before replacing exports.
                page.locator("#reportCreate").click()
                expect(history).to_have_attribute("aria-busy", "false")
                expect(page.locator("#reportStatus")).to_contain_text("chưa xác nhận lưu báo cáo mới")
                assert output.inner_text() == original
                assert download_csv() == original_csv

                # Numeric zero, negative values and missing readings stay unaltered.
                payload = saved_report(place, 30)
                payload["DuLieu"][0].update(PM25=0, PM10=None, NhietDo=-3.5, DoAm=100, TiengOn=None)
                payload["ChiSo"][0].update(TrungBinh=0, ThapNhat=0, CaoNhat=0, GanNhat=0, ThayDoi=-2)
                payload["ChiSo"][1].update(TrungBinh=None, ThapNhat=None, CaoNhat=None, GanNhat=None)
                del payload["ChiSo"][1]["ThayDoi"]
                payload["TongQuan"].update(SoCanhBao=2, SoCanhBaoCao=1)
                payload["CanhBaoTheoLoai"] = [
                    {"LoaiCanhBao": None, "SoCanhBao": 1, "SoCanhBaoCao": 1},
                    {"LoaiCanhBao": "PM2.5", "SoCanhBao": 1, "SoCanhBaoCao": 0},
                ]
                payload["CanhBao"] = [
                    {"Manguon": 1, "LoaiCanhBao": None, "MucDo": "Cao", "ThoiGian": None},
                    {"Manguon": 1, "LoaiCanhBao": "PM2.5", "MucDo": None, "ThoiGian": None},
                ]
                history.locator('[data-report-id="30"]').click()
                expect(page.locator("#reportTitle")).to_contain_text("#30")
                expect(page.locator("#reportError")).to_be_hidden()
                expect(page.locator("#reportMetrics tr").nth(1)).to_contain_text("—")
                expect(page.locator("#reportAlertSummary span")).to_have_text([
                    "—: 1 cảnh báo · 1 mức cao", "PM2.5: 1 cảnh báo · 0 mức cao",
                ])
                expect(page.locator("#reportAlerts strong")).to_have_text(["— · Cao", "PM2.5 · —"])
                filename, contents = download_csv()
                assert filename == "bao-cao-hanoi-30.csv"
                row = list(csv.reader(io.StringIO(contents.decode("utf-8-sig"))))[1]
                assert row[10:15] == ["0", "", "-3.5", "100", ""], row
                assert row[15:17] == ["2", "1"], row
                page.screenshot(path=str(OUTPUT / f"report-numbers-{width}.png"))
                assert not errors, errors
                assert all(method == "GET" or path == "/api/baocao" and method == "POST"
                           for path, method in calls), calls
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                results.append({"width": width, "invalid_reports_rejected": len(invalid),
                                "visible_report_and_csv_preserved": True, "mock_save_checked": True,
                                "zero_negative_missing_preserved": True, "recovery": True,
                                "nullable_alert_labels": True,
                                "no_page_errors": True})
                context.close()
        finally:
            browser.close()
    report = {"api": "mock", "results": results}
    (OUTPUT / "report-numbers-check.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report))


if __name__ == "__main__":
    run()
