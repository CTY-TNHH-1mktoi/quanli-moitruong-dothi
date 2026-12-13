"""Malformed monitoring responses cannot leave refresh locked or mix snapshots."""

import json
from urllib.parse import urlparse

from playwright.sync_api import expect, sync_playwright

from common import OUTPUT
from offline import mock_dashboard, static_dashboard


def run():
    results = []
    current_path = "/api/capnhat"
    history_path = "/api/dulieu/lichsu"
    alerts_path = "/api/canhbao"
    good = {"DuLieu": {"US_AQI": 45}, "ThoiGian": "2026-12-09T09:00:00+07:00",
            "PhanTich": {"KetQua": "Tốt", "NhanXet": "Nhận xét giả lập", "KhuyenNghi": "Tư vấn giả lập"}}
    with static_dashboard() as base, sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge", headless=True)
        try:
            for width in (1280, 390, 320):
                context = browser.new_context(viewport={"width": width, "height": 900})
                calls = mock_dashboard(context)
                page = context.new_page()
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                responses = {current_path: good, history_path: [], alerts_path: []}

                def monitoring(route):
                    path = urlparse(route.request.url).path
                    calls.append((path, route.request.method))
                    body = responses[path]
                    if body == "bad-json":
                        route.fulfill(content_type="application/json", body="{")
                    elif body == "http-error":
                        route.fulfill(status=503, json={"loi": "Lỗi nguồn giả lập."})
                    else:
                        route.fulfill(content_type="application/json", body=json.dumps(body))

                for path in responses:
                    page.route(f"**{path}?**", monitoring)
                page.goto(base, wait_until="domcontentloaded")
                main = page.locator("#mainContent")
                refresh = page.locator("#refreshDashboard")
                expect(main).to_have_attribute("aria-busy", "false")
                received_at = page.locator("#lastUpdate").inner_text()
                for current, history, alerts in (
                    (None, None, None), ([], {}, {}),
                    ({"DuLieu": []}, [None], [None]),
                    ({**good, "ThoiGian": "2026-12-09T10:00:00+07:00", "CanhBao": [None]}, [], []),
                    ("bad-json", "bad-json", "bad-json"),
                ):
                    responses = {current_path: current, history_path: history, alerts_path: alerts}
                    with page.expect_response("**/api/canhbao?**"):
                        refresh.click()
                    expect(main).to_have_attribute("aria-busy", "false")
                    expect(refresh).to_be_enabled()
                    expect(page.locator("#errorText")).to_have_text("Máy chủ trả về dữ liệu không đúng định dạng.")
                    expect(page.locator("#aqiValue")).to_have_text("45")
                    expect(page.locator("#lastUpdate")).to_have_text(received_at)
                    expect(page.locator("#aiAdvice")).to_have_text(good["PhanTich"]["KhuyenNghi"])
                    if history != []:
                        expect(page.locator("#trendLabel")).to_have_text("Không tải được lịch sử")
                    if alerts != []:
                        expect(page.locator("#warningHistory")).to_have_attribute("data-alert-status", "error")
                        expect(page.locator("#warningHistory")).to_contain_text("không đúng định dạng")

                # Secondary failures must be visible even with valid current readings.
                for history, alerts, failed in (
                    ([None], [], "lịch sử PM2.5"),
                    ([], "bad-json", "lịch sử cảnh báo"),
                    ("http-error", "http-error", "lịch sử PM2.5 và lịch sử cảnh báo"),
                ):
                    responses = {current_path: {"DuLieu": {"US_AQI": 65}}, history_path: history, alerts_path: alerts}
                    refresh.click()
                    expect(main).to_have_attribute("aria-busy", "false")
                    expect(page.locator("#aqiValue")).to_have_text("65")
                    expect(page.locator("#statusText")).to_have_text("Chưa tải đủ dữ liệu")
                    expect(page.locator("#statusPill")).to_have_class("status-pill error")
                    expect(page.locator("#errorBox")).to_be_visible()
                    expect(page.locator("#errorText")).to_have_text(
                        f"Đã tải chỉ số hiện tại, nhưng chưa tải được {failed}. Hãy thử cập nhật lại.")
                    expect(refresh).to_be_enabled()
                responses = {current_path: {"DuLieu": {"US_AQI": 65}}, history_path: [], alerts_path: []}
                page.locator("#retryBtn").click()
                expect(main).to_have_attribute("aria-busy", "false")
                expect(page.locator("#aqiValue")).to_have_text("65")
                expect(page.locator("#errorBox")).to_be_hidden()
                expect(page.locator("#statusText")).to_have_text("Hệ thống hoạt động")
                expect(page.locator("#warningHistory")).to_have_attribute("data-alert-status", "ready")
                assert not errors, errors
                assert all(method == "GET" for _, method in calls), calls
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                results.append({"width": width, "invalid_payloads": 5, "refresh_unlocked": True,
                                "partial_failure_cases": 3, "retry_clears_partial_error": True,
                                "snapshot_preserved": True, "independent_errors": True,
                                "recovery": True, "no_page_errors": True})
                context.close()
        finally:
            browser.close()
    report = {"api": "mock", "results": results}
    (OUTPUT / "dashboard-payloads-check.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report))


if __name__ == "__main__":
    run()
