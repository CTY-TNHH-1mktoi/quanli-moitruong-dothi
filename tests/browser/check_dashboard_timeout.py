"""Stalled monitoring APIs release refresh controls and preserve received data."""

import json
from urllib.parse import parse_qs, urlparse

from playwright.sync_api import expect, sync_playwright

from common import OUTPUT
from offline import mock_dashboard, static_dashboard


def run():
    results = []
    with static_dashboard() as base, sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge", headless=True)
        pending = []
        try:
            for width in (1280, 390, 320):
                context = browser.new_context(viewport={"width": width, "height": 900})
                calls = mock_dashboard(context)
                page = context.new_page()
                errors, held, aborted = [], [], []
                mode = "current-timeout"
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.on("requestfailed", lambda request: aborted.append(request.url))

                def monitoring(route):
                    parsed = urlparse(route.request.url)
                    calls.append((parsed.path, route.request.method))
                    if (mode == "current-timeout" and parsed.path == "/api/capnhat"
                            or mode == "history-timeout" and parsed.path in ("/api/dulieu/lichsu", "/api/canhbao")):
                        held.append(route.request.url)
                        pending.append(route)
                        return
                    if parsed.path == "/api/capnhat":
                        identifier = parse_qs(parsed.query)["location"][0]
                        route.fulfill(json={"DuLieu": {"US_AQI": 45 if identifier == "hanoi" else 65},
                                            "ThoiGian": "2026-12-07T09:00:00+07:00"})
                    else:
                        route.fulfill(json=[])

                page.route("**/api/capnhat?**", monitoring)
                page.route("**/api/dulieu/lichsu?**", monitoring)
                page.route("**/api/canhbao?**", monitoring)
                page.clock.install()
                page.goto(base, wait_until="domcontentloaded")
                expect(page.locator("#mainContent")).to_have_attribute("aria-busy", "true")
                expect(page.locator("#reportForm")).to_have_attribute("aria-busy", "false")
                expect(page.locator("#refreshDashboard")).to_be_disabled()
                assert len(held) == 1, held
                page.clock.fast_forward(30001)
                expect(page.locator("#mainContent")).to_have_attribute("aria-busy", "false")
                expect(page.locator("#errorText")).to_have_text("Máy chủ phản hồi quá lâu. Hãy thử cập nhật lại.")
                expect(page.locator("#refreshDashboard")).to_be_enabled()
                expect(page.locator("#lastUpdate")).to_have_text("—")

                # A real click retries once and clears the timeout error.
                mode = "ok"
                page.locator("#refreshDashboard").click()
                expect(page.locator("#mainContent")).to_have_attribute("aria-busy", "false")
                expect(page.locator("#errorBox")).to_be_hidden()
                expect(page.locator("#aqiValue")).to_have_text("45")
                received_at = page.locator("#lastUpdate").inner_text()

                # Both secondary requests can stall independently of current readings.
                mode = "history-timeout"
                refresh = page.locator("#refreshDashboard")
                refresh.focus()
                with page.expect_request("**/api/canhbao?**"):
                    page.keyboard.press("Enter")
                expect(page.locator("#mainContent")).to_have_attribute("aria-busy", "true")
                expect(refresh).to_be_disabled()
                expect(refresh).to_be_focused()
                assert len(held) == 3, held
                before = len(calls)
                page.keyboard.press("Space")
                assert calls[before:] == [], calls[before:]
                page.clock.fast_forward(30001)
                expect(page.locator("#mainContent")).to_have_attribute("aria-busy", "false")
                expect(refresh).to_be_enabled()
                expect(refresh).to_be_focused()
                expect(page.locator("#trendLabel")).to_have_text("Không tải được lịch sử")
                expect(page.locator("#warningHistory")).to_have_attribute("data-alert-status", "error")
                expect(page.locator("#statusText")).to_have_text("Chưa tải đủ dữ liệu")
                expect(page.locator("#errorText")).to_contain_text("lịch sử PM2.5 và lịch sử cảnh báo")
                expect(page.locator("#notificationToggle")).to_be_enabled()
                page.locator("#notificationToggle").click()
                expect(page.locator("#warningHistory")).to_contain_text("Máy chủ phản hồi quá lâu")
                page.locator("#notificationClose").click()
                expect(page.locator("#aqiValue")).to_have_text("45")
                expect(page.locator("#lastUpdate")).to_have_text(received_at)

                # A failed refresh retains the last received reading and its timestamp.
                mode = "current-timeout"
                page.locator("#refreshDashboard").click()
                expect(page.locator("#mainContent")).to_have_attribute("aria-busy", "true")
                page.clock.fast_forward(30001)
                expect(page.locator("#mainContent")).to_have_attribute("aria-busy", "false")
                expect(page.locator("#aqiValue")).to_have_text("45")
                expect(page.locator("#lastUpdate")).to_have_text(received_at)
                expect(page.locator("#statusText")).to_have_text("Chưa lấy được dữ liệu mới")

                # Changing location cancels the old request before its timeout.
                page.locator("#refreshDashboard").click()
                expect(page.locator("#mainContent")).to_have_attribute("aria-busy", "true")
                mode = "ok"
                page.locator("#locationSelect").select_option("tphcm")
                expect(page.locator("#mainContent")).to_have_attribute("aria-busy", "false")
                expect(page.locator("#aqiValue")).to_have_text("65")
                page.clock.fast_forward(30001)
                expect(page.locator("#errorBox")).to_be_hidden()
                expect(page.locator("#aqiValue")).to_have_text("65")
                expect(page.locator("#refreshDashboard")).to_be_enabled()
                assert len(aborted) >= 5, aborted
                assert not errors, errors
                assert all(method == "GET" for _, method in calls), calls
                results.append({"width": width, "current_timeout_retry": True,
                                "history_alert_timeouts": True, "received_data_preserved": True,
                                "refresh_keeps_keyboard_focus": True, "repeat_refresh_ignored": True,
                                "partial_failure_status": True,
                                "location_cancellation": True, "no_page_errors": True})
                for route in pending:
                    route.abort()
                pending.clear()
                context.close()
        finally:
            for route in pending:
                route.abort()
            browser.close()
    report = {"api": "mock", "clock": "virtual", "results": results}
    (OUTPUT / "dashboard-timeout-check.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report))


if __name__ == "__main__":
    run()
