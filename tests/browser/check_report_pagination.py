"""Report paging keeps keyboard focus, loaded rows and the correct retry offset."""

import json
from urllib.parse import parse_qs, urlparse

from playwright.sync_api import expect, sync_playwright

from common import OUTPUT, ROOT
from offline import mock_dashboard, static_dashboard


def run():
    place = next(item for item in json.loads((ROOT / "locations.json").read_text(encoding="utf-8"))
                 if item["MaDiaDiem"] == "hanoi")
    saved = {
        "MaBaoCao": 31, "DiaDiem": place, "SoNgay": 7,
        "TuNgay": "2026-12-01T09:00:00+07:00", "DenNgay": "2026-12-07T09:00:00+07:00",
        "ThoiGianTao": "2026-12-07T09:00:00+07:00",
        "TongQuan": {"SoBanGhi": 0, "SoCanhBao": 0, "SoCanhBaoCao": 0, "SoNguon": 0,
                     "MucUuTien": "Chưa đủ dữ liệu", "TomTat": "Báo cáo giả lập để kiểm tra phân trang."},
        "ChiSo": [], "QuyHoach": [], "XuLySuCo": [], "CanhBaoTheoLoai": [],
        "CanhBao": [], "GhiChu": [], "Nguon": [], "XuHuong": [], "DuLieu": [],
    }
    results, pending = [], []
    with static_dashboard() as base, sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge", headless=True)
        try:
            for width in (1280, 390, 320):
                context = browser.new_context(viewport={"width": width, "height": 900})
                calls = mock_dashboard(context)
                page = context.new_page()
                errors, offsets = [], []
                mode = "ok"
                identifiers = list(range(31, 10, -1))
                page.on("pageerror", lambda error: errors.append(str(error)))

                def reports(route):
                    parsed = urlparse(route.request.url)
                    calls.append((parsed.path, route.request.method))
                    assert route.request.method == "GET", "This test must not save reports"
                    if parsed.path != "/api/baocao":
                        route.fulfill(json={**saved, "MaBaoCao": int(parsed.path.rsplit("/", 1)[1])})
                        return
                    query = parse_qs(parsed.query)
                    assert query["location"] == ["hanoi"], query
                    offset = int(query["offset"][0])
                    offsets.append(offset)
                    data = [{**saved, "MaBaoCao": identifier, "SoBanGhi": 0, "SoCanhBao": 0}
                            for identifier in identifiers[offset:offset + 10]]
                    if mode == "fail" and offset:
                        route.fulfill(status=503, json={"loi": "Lỗi tải trang giả lập."})
                    elif mode == "hold" and offset:
                        pending.append((route, data))
                    else:
                        route.fulfill(json=data)

                page.route("**/api/baocao?**", reports)
                page.route("**/api/baocao/*", reports)
                page.goto(base + "/#reports", wait_until="domcontentloaded")
                history = page.locator("#reportHistory")
                buttons = history.locator("button")
                more = page.locator("#reportHistoryMore")
                retry = page.locator("#reportRetry")
                status = page.locator("#reportStatus")
                expect(history).to_have_attribute("aria-busy", "false")
                expect(buttons).to_have_count(10)
                assert page.evaluate("document.activeElement === document.body"), "Initial load must not grab focus"

                def next_page():
                    more.focus()
                    more.press("Enter")

                next_page()
                expect(buttons).to_have_count(20)
                expect(history.locator('[data-report-id="21"]')).to_be_focused()
                expect(history.locator('[data-report-id="21"]')).to_be_in_viewport(ratio=1)
                expect(status).to_have_text("Đã tải thêm 10 báo cáo. Đang hiển thị 20 báo cáo đã lưu.")
                next_page()
                expect(buttons).to_have_count(21)
                expect(history.locator('[data-report-id="11"]')).to_be_focused()
                expect(history.locator('[data-report-id="11"]')).to_be_in_viewport(ratio=1)
                expect(more).to_be_hidden()
                expect(status).to_have_text("Đã tải thêm 1 báo cáo. Đang hiển thị 21 báo cáo đã lưu.")

                page.reload(wait_until="domcontentloaded")
                expect(history).to_have_attribute("aria-busy", "false")
                mode = "fail"
                next_page()
                expect(retry).to_be_focused()
                expect(buttons).to_have_count(10)
                expect(status).to_contain_text("Các báo cáo đã tải vẫn được giữ.")
                mode = "ok"
                next_page()
                expect(buttons).to_have_count(20)
                expect(history.locator('[data-report-id="21"]')).to_be_focused()
                mode = "fail"
                next_page()
                expect(retry).to_be_focused()
                retry.press("Enter")
                expect(history.locator('[data-report-id="31"]')).to_be_focused()
                expect(buttons).to_have_count(10)
                expect(status).to_have_text("Đã tải 10 báo cáo đã lưu. Đang hiển thị báo cáo #31.")
                expect(page.locator("#reportError")).to_be_hidden()

                # A response must not take focus back after the user moves elsewhere.
                identifiers = identifiers[:20]
                mode = "hold"
                next_page()
                expect(history).to_have_attribute("aria-busy", "true")
                expect(more).to_be_disabled()
                page.locator("#notificationToggle").focus()
                route, data = pending.pop()
                route.fulfill(json=data)
                expect(buttons).to_have_count(20)
                expect(page.locator("#notificationToggle")).to_be_focused()
                next_page()
                expect(history).to_have_attribute("aria-busy", "true")
                page.locator('[data-section-shortcut][href="#air"]').click()
                route, data = pending.pop()
                route.fulfill(json=data)
                expect(history).to_have_attribute("aria-busy", "false")
                expect(page.locator("#mainContent")).to_be_focused()
                expect(page.locator("#reports")).to_be_hidden()

                # An empty last page leaves focus on the last loaded report.
                mode = "ok"
                page.goto(base + "/#reports", wait_until="domcontentloaded")
                page.reload(wait_until="domcontentloaded")
                expect(history).to_have_attribute("aria-busy", "false")
                next_page()
                expect(buttons).to_have_count(20)
                next_page()
                expect(more).to_be_hidden()
                expect(history.locator('[data-report-id="12"]')).to_be_focused()
                expect(history.locator('[data-report-id="12"]')).to_be_in_viewport(ratio=1)
                expect(status).to_have_text("Đã tải hết 20 báo cáo đã lưu.")
                assert offsets == [0, 10, 20, 0, 10, 10, 20, 0, 10, 20, 0, 10, 20], offsets
                assert len(set(buttons.evaluate_all("items => items.map(item => item.dataset.reportId)"))) == 20
                expect(page.locator("#reportTitle")).to_contain_text("#31")
                expect(page.locator("#locationSelect")).to_have_value("hanoi")
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                page.screenshot(path=str(OUTPUT / f"report-pagination-{width}.png"))
                assert not errors, errors
                assert all(method == "GET" for _, method in calls), calls
                results.append({"width": width, "keyboard_paging": True, "last_page_focus": True,
                                "error_retry_offset": True, "retry_focus": True,
                                "late_response_keeps_focus": True, "no_overflow": True})
                context.close()
        finally:
            for route, _ in pending:
                route.abort()
            browser.close()
    report = {"api": "mock", "results": results}
    (OUTPUT / "report-pagination-check.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report))


if __name__ == "__main__":
    run()
