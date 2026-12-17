"""Opening/saving a report moves focus only while the user is still waiting."""

import json
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from playwright.sync_api import expect, sync_playwright

from common import OUTPUT, ROOT
from offline import mock_dashboard, static_dashboard
from report_fixture import saved_report


def run():
    place = next(item for item in json.loads((ROOT / "locations.json").read_text(encoding="utf-8"))
                 if item["MaDiaDiem"] == "hanoi")
    results = []
    with static_dashboard() as base, sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge", headless=True)
        try:
            for width in (1280, 390, 320):
                context = browser.new_context(viewport={"width": width, "height": 900}, accept_downloads=True)
                calls = mock_dashboard(context)
                page = context.new_page()
                errors, pending, posts = [], [], []
                mode = "ok"
                identifiers = [31, 30]
                page.on("pageerror", lambda error: errors.append(str(error)))

                def reports(route):
                    parsed = urlparse(route.request.url)
                    calls.append((parsed.path, route.request.method))
                    if route.request.method == "POST":
                        posts.append(route.request.post_data_json)
                        if mode == "save-fail":
                            route.fulfill(status=503, json={"loi": "Lỗi lưu giả lập."})
                        else:
                            identifiers.insert(0, identifiers[0] + 1)
                            route.fulfill(json=saved_report(place, identifiers[0]))
                    elif parsed.path == "/api/baocao":
                        if mode == "history-fail":
                            route.fulfill(status=503, json={"loi": "Lỗi lịch sử giả lập."})
                        elif parse_qs(parsed.query)["location"] == ["tphcm"]:
                            route.fulfill(json=[])
                        else:
                            route.fulfill(json=[{**saved_report(place, identifier), "SoBanGhi": 35, "SoCanhBao": 0}
                                                for identifier in identifiers])
                    elif mode == "open-fail":
                        route.fulfill(status=404, json={"loi": "Không tìm thấy báo cáo giả lập."})
                    else:
                        report = saved_report(place, int(parsed.path.rsplit("/", 1)[1]))
                        if mode == "hold":
                            pending.append((route, report))
                        else:
                            route.fulfill(json=report)

                page.route("**/api/baocao?**", reports)
                page.route("**/api/baocao/*", reports)
                page.route("**/api/baocao", reports)
                page.goto(base + "/#reports", wait_until="domcontentloaded")
                history = page.locator("#reportHistory")
                title = page.locator("#reportTitle")
                retry = page.locator("#reportRetry")
                status = page.locator("#reportStatus")
                export_context = page.locator("#reportExportContext")
                csv = page.locator("#reportCsv")
                current_buttons = history.locator('[aria-current="true"]')
                current_markers = history.locator(".report-history-current:visible")
                expect(history).to_have_attribute("aria-busy", "false")
                assert page.evaluate("document.activeElement === document.body"), "Initial load grabbed focus"

                def expect_selected(identifier, listed=True):
                    expect(export_context).to_have_text(f"Xuất báo cáo #{identifier} · 7 ngày")
                    if listed:
                        expect(current_buttons).to_have_attribute("data-report-id", str(identifier))
                        expect(current_markers).to_have_text("Đang xem")
                    else:
                        expect(current_buttons).to_have_count(0)
                        expect(current_markers).to_have_count(0)

                def open_report(identifier):
                    button = history.locator(f'[data-report-id="{identifier}"]')
                    button.focus()
                    button.press("Enter")

                def expect_title_visible():
                    expect(title).to_be_focused()
                    # A brief intersection can precede the last native focus scroll.
                    page.wait_for_function("""state => {
                        state.stable = state.y === scrollY ? state.stable + 1 : 0;
                        state.y = scrollY;
                        return state.stable >= 4;
                    }""", arg={"y": None, "stable": 0}, timeout=5000)
                    expect(title).to_be_focused()
                    expect(title).to_be_in_viewport(ratio=1)

                expect_selected(31)
                page.locator("#reportPeriod").select_option("30")
                expect_selected(31)
                open_report(30)
                expect(title).to_contain_text("#30")
                expect_title_visible()
                expect_selected(30)
                mode = "open-fail"
                open_report(31)
                expect(retry).to_be_focused()
                expect(status).to_have_text("Chưa mở được báo cáo #31. Đang hiển thị báo cáo #30.")
                expect(title).to_contain_text("#30")
                expect_selected(30)
                with page.expect_download() as download:
                    csv.click()
                assert download.value.suggested_filename == "bao-cao-hanoi-30.csv"
                assert '"30","hanoi"' in Path(download.value.path()).read_text(encoding="utf-8-sig")
                mode = "ok"
                retry.click()
                expect(history.locator('[data-report-id="31"]')).to_be_focused()
                expect_selected(30)

                mode = "hold"
                open_report(31)
                expect(history).to_have_attribute("aria-busy", "true")
                expect_selected(30)
                expect(csv).to_be_disabled()
                bell = page.locator("#notificationToggle")
                bell.focus()
                route, data = pending.pop()
                route.fulfill(json=data)
                expect(history).to_have_attribute("aria-busy", "false")
                expect(bell).to_be_focused()
                expect_selected(31)
                open_report(30)
                expect(history).to_have_attribute("aria-busy", "true")
                page.locator('[data-section-shortcut][href="#air"]').click()
                route, data = pending.pop()
                route.fulfill(json=data)
                expect(history).to_have_attribute("aria-busy", "false")
                expect(page.locator("#mainContent")).to_be_focused()
                expect(page.locator("#reports")).to_be_hidden()
                page.locator('[data-section-shortcut][href="#reports"]').click()

                mode = "ok"
                create = page.locator("#reportCreate")
                create.focus()
                create.press("Enter")
                expect(title).to_contain_text("#32")
                expect_title_visible()
                expect(history.locator("button")).to_have_count(3)
                expect_selected(32)
                mode = "save-fail"
                create.focus()
                create.press("Enter")
                expect(retry).to_be_focused()
                expect(status).to_contain_text("Đang hiển thị báo cáo #32; chưa xác nhận lưu báo cáo mới.")
                expect(title).to_contain_text("#32")
                expect_selected(32)
                mode = "history-fail"
                create.focus()
                create.press("Enter")
                expect(title).to_contain_text("#33")
                expect_title_visible()
                expect(page.locator("#reportErrorText")).to_contain_text("Báo cáo đã lưu, nhưng chưa tải lại được lịch sử")
                expect_selected(33, listed=False)
                mode = "ok"
                retry.click()
                expect_selected(33)
                page.screenshot(path=str(OUTPUT / f"report-focus-{width}.png"))

                page.locator("#backToOverview").click()
                page.locator("#locationSelect").select_option("tphcm")
                page.locator('[data-section-shortcut][href="#reports"]').click()
                expect(history).to_have_attribute("aria-busy", "false")
                expect(history).to_contain_text("Chưa có báo cáo đã lưu cho Thành phố Hồ Chí Minh.")
                expect(page.locator("#reportOutput")).to_be_hidden()
                expect(export_context).to_have_text("Mở hoặc tạo báo cáo để xuất.")
                expect(current_buttons).to_have_count(0)
                expect(current_markers).to_have_count(0)
                expect(csv).to_be_disabled()
                expect(page.locator("#reportPrint")).to_be_disabled()
                assert posts == [{"days": 7, "location": "hanoi"}] * 3, posts
                assert all(method == "GET" or path == "/api/baocao" and method == "POST"
                           for path, method in calls), calls
                assert not errors, errors
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                results.append({"width": width, "open_save_focus": True, "failure_keeps_report": True,
                                "csv_keeps_report_id": True, "late_response_keeps_focus": True,
                                "saved_before_history_error": True, "mock_posts": len(posts),
                                "export_context_and_history_marker": True, "location_clears_selection": True})
                context.close()
        finally:
            browser.close()
    report = {"api": "mock", "results": results}
    (OUTPUT / "report-focus-check.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report))


if __name__ == "__main__":
    run()
