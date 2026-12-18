"""Malformed report responses preserve the visible report, exports and paging."""

from copy import deepcopy
import json
from urllib.parse import parse_qs, urlparse

from playwright.sync_api import expect, sync_playwright

from common import OUTPUT, ROOT
from offline import mock_dashboard, static_dashboard
from report_fixture import saved_report


def run():
    place = next(item for item in json.loads((ROOT / "locations.json").read_text(encoding="utf-8"))
                 if item["MaDiaDiem"] == "hanoi")
    good = saved_report(place, 30)
    malformed = [None, [], {"SoNgay": 7}, {**good, "TongQuan": None}, {**good, "ChiSo": None},
                 {**good, "ChiSo": [None]}, {**good, "Nguon": [None]}, {**good, "DuLieu": [False]},
                 {**good, "GhiChu": {}}, {**good, "GhiChu": [None]}, {**good, "SoNgay": 2},
                 {**good, "TongQuan": {**good["TongQuan"], "SoBanGhi": "35"}}]
    results = []
    with static_dashboard() as base, sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge", headless=True)
        try:
            for width in (1280, 390, 320):
                context = browser.new_context(viewport={"width": width, "height": 900}, accept_downloads=True)
                calls = mock_dashboard(context)
                page = context.new_page()
                errors, offsets = [], []
                mode, payload = "ok", good
                page.on("pageerror", lambda error: errors.append(str(error)))

                def reports(route):
                    parsed = urlparse(route.request.url)
                    calls.append((parsed.path, route.request.method))
                    assert route.request.method == "GET", "This check must not save reports"
                    if parsed.path == "/api/baocao":
                        offset = int(parse_qs(parsed.query)["offset"][0])
                        offsets.append(offset)
                        data = [{**saved_report(place, identifier), "SoBanGhi": 35, "SoCanhBao": 0}
                                for identifier in range(31 - offset, max(11, 21 - offset), -1)]
                        if mode == "history-invalid":
                            route.fulfill(json=[*data, None])
                        elif mode == "history-object":
                            route.fulfill(json={"loi": "Sai cấu trúc giả lập"})
                        else:
                            route.fulfill(json=data)
                    elif mode == "invalid-json":
                        route.fulfill(content_type="application/json", body="not-json-private-marker")
                    elif mode == "detail-invalid":
                        route.fulfill(body=json.dumps(payload), content_type="application/json")
                    else:
                        route.fulfill(json=saved_report(place, int(parsed.path.rsplit("/", 1)[1])))

                page.route("**/api/baocao?**", reports)
                page.route("**/api/baocao/*", reports)
                page.goto(base + "/#reports", wait_until="domcontentloaded")
                history = page.locator("#reportHistory")
                output = page.locator("#reportOutput")
                retry = page.locator("#reportRetry")
                status = page.locator("#reportStatus")
                expect(history).to_have_attribute("aria-busy", "false")
                original = output.inner_text()

                def assert_preserved():
                    expect(history).to_have_attribute("aria-busy", "false")
                    expect(page.locator("#reportCreate")).to_be_enabled()
                    expect(page.locator("#reportCsv")).to_be_enabled()
                    expect(page.locator("#locationSelect")).to_be_enabled()
                    assert output.inner_text() == original, "Malformed response changed the visible report"
                    assert not errors, errors

                mode = "detail-invalid"
                payload = saved_report(place, 29)
                history.locator('[data-report-id="30"]').click()
                expect(page.locator("#reportErrorText")).to_contain_text("không khớp với báo cáo đã chọn")
                expect(retry).to_be_focused()
                expect(page.locator("#reportStatus")).to_contain_text("Đang hiển thị báo cáo #31.")
                assert_preserved()
                for payload in malformed:
                    history.locator('[data-report-id="30"]').click()
                    expect(page.locator("#reportErrorText")).to_contain_text("Báo cáo thiếu nội dung")
                    expect(retry).to_be_focused()
                    expect(page.locator("#reportStatus")).to_contain_text("Đang hiển thị báo cáo #31.")
                    assert_preserved()
                payload = deepcopy(good)
                payload["DiaDiem"]["MaDiaDiem"] = "tphcm"
                history.locator('[data-report-id="30"]').click()
                expect(page.locator("#reportErrorText")).to_contain_text("không thuộc địa điểm")
                assert_preserved()
                mode = "invalid-json"
                history.locator('[data-report-id="30"]').click()
                expect(page.locator("#reportErrorText")).to_have_text(
                    "Máy chủ trả về báo cáo không đúng định dạng. Hãy tải lại lịch sử.")
                assert "private-marker" not in page.locator("#reportErrorText").inner_text()
                assert_preserved()
                with page.expect_download() as download:
                    page.locator("#reportCsv").click()
                assert download.value.suggested_filename == "bao-cao-hanoi-31.csv"

                previous_history = history.inner_text()
                for mode in ("history-invalid", "history-object"):
                    retry.click()
                    expect(page.locator("#reportErrorText")).to_contain_text("Danh sách báo cáo không đúng định dạng")
                    expect(status).to_have_text("Chưa tải được lịch sử báo cáo.")
                    assert history.inner_text() == previous_history
                    assert_preserved()
                mode = "history-invalid"
                page.locator("#reportHistoryMore").click()
                expect(history.locator("button")).to_have_count(10)
                expect(page.locator("#reportErrorText")).to_contain_text("Danh sách báo cáo không đúng định dạng")
                mode = "ok"
                page.locator("#reportHistoryMore").click()
                expect(history.locator("button")).to_have_count(20)
                assert offsets[-2:] == [10, 10], offsets
                history.locator('[data-report-id="30"]').click()
                expect(page.locator("#reportTitle")).to_contain_text("#30")
                expect(page.locator("#reportError")).to_be_hidden()

                # An invalid first report also releases controls and leaves output hidden.
                mode = "detail-invalid"
                for payload, message in (({"SoNgay": 7}, "Báo cáo thiếu nội dung"),
                                         (saved_report(place, 30), "không khớp với báo cáo đã chọn")):
                    page.reload(wait_until="domcontentloaded")
                    expect(history).to_have_attribute("aria-busy", "false")
                    expect(page.locator("#reportErrorText")).to_contain_text(message)
                    expect(status).to_have_text(
                        "Đã tải lịch sử báo cáo. Chưa mở được báo cáo #31. Hãy chọn một bản khác trong danh sách."
                    )
                    expect(history.locator("button")).to_have_count(10)
                    expect(output).to_be_hidden()
                    expect(page.locator("#reportCsv")).to_be_disabled()
                    expect(page.locator("#reportPrint")).to_be_disabled()
                    expect(page.locator("#reportCreate")).to_be_enabled()
                mode = "ok"
                history.locator('[data-report-id="30"]').click()
                expect(output).to_be_visible()
                expect(page.locator("#reportTitle")).to_contain_text("#30")
                assert not errors, errors
                assert all(method == "GET" for _, method in calls), calls
                results.append({"width": width, "malformed_details": len(malformed),
                                "visible_report_export_preserved": True, "history_offset_preserved": True,
                                "wrong_place_rejected": True, "invalid_json_message": True,
                                "wrong_report_id_rejected": True, "initial_id_checked": True,
                                "initial_failure_recovery": True, "no_page_errors": True})
                context.close()
        finally:
            browser.close()
    report = {"api": "mock", "results": results}
    (OUTPUT / "report-payloads-check.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report))


if __name__ == "__main__":
    run()
