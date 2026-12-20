"""Keyboard users can scroll alert history and retry failed requests."""

import json
from urllib.parse import parse_qs, urlparse

from playwright.sync_api import expect, sync_playwright

from common import OUTPUT
from offline import mock_dashboard, static_dashboard


def run():
    results = []
    alerts = [{"LoaiCanhBao": "PM2.5", "MucDo": "Cao", "ThoiGian": "2026-12-01T09:00:00+07:00",
               "NoiDung": f"Cảnh báo giả lập {index + 1}. " + "Nội dung kiểm tra cuộn bằng bàn phím. " * 5}
              for index in range(8)]
    with static_dashboard() as base, sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge", headless=True)
        try:
            for width in (1280, 390, 320):
                context = browser.new_context(viewport={"width": width, "height": 480}, reduced_motion="reduce")
                calls = mock_dashboard(context)
                errors, delayed_alerts = [], []
                alert_mode = "ready"
                page = context.new_page()
                page.on("pageerror", lambda error: errors.append(str(error)))

                def history(route):
                    identifier = parse_qs(urlparse(route.request.url).query)["location"][0]
                    calls.append(("/api/canhbao", route.request.method))
                    if identifier != "hanoi":
                        route.fulfill(json=[])
                    elif alert_mode == "error":
                        route.fulfill(status=503, json={"loi": "Lịch sử tạm thời không khả dụng."})
                    elif alert_mode == "delay":
                        delayed_alerts.append(route)
                    else:
                        route.fulfill(json=alerts)

                page.route("**/api/canhbao?**", history)
                page.goto(base, wait_until="domcontentloaded")
                expect(page.locator("#mainContent")).to_have_attribute("aria-busy", "false")
                bell = page.locator("#notificationToggle")
                region = page.get_by_role("region", name="Nội dung lịch sử cảnh báo")
                bell.focus()
                bell.press("ArrowDown")
                expect(region).to_be_visible()
                expect(region).to_be_focused()
                expect(bell).to_have_attribute("aria-expanded", "true")
                assert region.evaluate("element => element.scrollHeight > element.clientHeight")
                assert region.evaluate("element => getComputedStyle(element).outlineStyle") == "solid"
                scroll_y = page.evaluate("scrollY")
                region.press("End")
                page.wait_for_function("document.querySelector('#warningHistory').scrollTop > 0")
                assert page.evaluate("scrollY") == scroll_y
                region.press("Home")
                page.wait_for_function("document.querySelector('#warningHistory').scrollTop === 0")
                page.evaluate("loadAll()")
                expect(region).to_be_focused()
                expect(region).to_have_attribute("aria-busy", "false")
                region.press("Escape")
                expect(page.locator("#alerts")).to_be_hidden()
                expect(bell).to_be_focused()
                expect(bell).to_have_attribute("aria-expanded", "false")
                bell.press("Enter")
                bell.press("Tab")
                expect(page.locator("#notificationClose")).to_be_focused()
                page.keyboard.press("Tab")
                expect(region).to_be_focused()
                page.keyboard.press("Tab")
                expect(page.locator("#alerts")).to_be_hidden()

                alert_mode = "error"
                page.locator("#refreshDashboard").click()
                bell.focus()
                bell.press("ArrowDown")
                expect(region).to_have_attribute("data-alert-status", "error")
                retry = region.get_by_role("button", name="Thử lại tải lịch sử cảnh báo")
                region.press("Tab")
                expect(retry).to_be_focused()
                expect(page.locator("#notificationCount")).to_be_hidden()
                before = len(calls)
                retry.press("Enter")
                expect(region).to_be_focused()
                expect(retry).to_be_visible()
                assert calls[before:] == [("/api/canhbao", "GET")], calls[before:]

                # Recover only alert history and reconcile the dashboard's error state.
                alert_mode = "ready"
                region.press("Tab")
                before = len(calls)
                retry.press("Enter")
                expect(region).to_have_attribute("data-alert-status", "ready")
                expect(region).to_be_focused()
                expect(region).to_have_attribute("aria-busy", "false")
                expect(page.locator("#notificationCount")).to_have_text("8")
                expect(page.locator("#errorBox")).to_be_hidden()
                expect(page.locator("#statusText")).to_have_text("Hệ thống hoạt động")
                assert calls[before:] == [("/api/canhbao", "GET")], calls[before:]

                # Changing locations cancels the retry and clears the old location's badge.
                region.press("Escape")
                alert_mode = "error"
                page.locator("#refreshDashboard").click()
                bell.press("ArrowDown")
                expect(region).to_have_attribute("data-alert-status", "error")
                region.press("Tab")
                alert_mode = "delay"
                with page.expect_request("**/api/canhbao?**") as requested:
                    retry.press("Enter")
                assert parse_qs(urlparse(requested.value.url).query)["location"] == ["hanoi"]
                expect(region).to_have_attribute("aria-busy", "true")
                expect(region).to_be_focused()
                expect(region).to_contain_text("Đang tải lịch sử cảnh báo")
                with page.expect_event("requestfailed", predicate=lambda request: request.url == requested.value.url):
                    page.locator("#locationSelect").select_option("tphcm")
                expect(page.locator("#mainContent")).to_have_attribute("aria-busy", "false")
                bell.press("ArrowDown")
                expect(region).to_contain_text("Chưa có cảnh báo đã lưu")
                expect(page.locator("#notificationCount")).to_be_hidden()
                for route in delayed_alerts:
                    route.abort()
                assert not errors, errors
                assert all(method == "GET" for _, method in calls), calls
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                results.append({"width": width, "height": 480, "arrow_opens_region": True,
                                "home_end_scroll": True, "page_scroll_preserved": True,
                                "refresh_preserves_focus": True, "escape_returns_to_bell": True,
                                "tab_exit_closes": True, "alert_only_retry": True,
                                "location_change_cancels_retry": True, "no_page_errors": True})
                context.close()
        finally:
            browser.close()
    report = {"api": "mock", "results": results}
    (OUTPUT / "alert-keyboard-check.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report))


if __name__ == "__main__":
    run()
