"""A stalled catalogue releases bootstrap and can be retried without a reload."""

import json

from playwright.sync_api import expect, sync_playwright

from common import OUTPUT, ROOT
from offline import mock_dashboard, static_dashboard


def run():
    places = json.loads((ROOT / "locations.json").read_text(encoding="utf-8"))
    results = []
    with static_dashboard() as base, sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge", headless=True)
        try:
            for width in (1280, 390, 320):
                context = browser.new_context(viewport={"width": width, "height": 900})
                calls = mock_dashboard(context)
                page = context.new_page()
                errors, pending = [], []
                mode = "hold"
                page.on("pageerror", lambda error: errors.append(str(error)))

                def catalogue(route):
                    calls.append(("/api/diadiem", route.request.method))
                    if mode == "hold":
                        pending.append(route)
                    elif mode == "fail":
                        route.fulfill(status=503, json={"loi": "Lỗi danh mục giả lập"})
                    else:
                        route.fulfill(json={"DiaDiem": places, "MacDinh": "tphcm"})

                page.route("**/api/diadiem", catalogue)
                page.clock.install()
                page.goto(base, wait_until="domcontentloaded")
                select = page.locator("#locationSelect")
                retry = page.locator("#locationRetry")
                search = page.locator("#locationSearch")
                expect(select).to_have_attribute("aria-busy", "true")
                expect(search).to_be_disabled()
                page.clock.fast_forward(15001)
                expect(page.locator("#locationErrorText")).to_have_text(
                    "Tải danh sách địa điểm quá lâu. Hãy thử lại.")
                expect(retry).to_be_enabled()
                expect(select).to_be_disabled()
                expect(select).to_have_attribute("aria-busy", "false")
                expect(search).to_be_enabled()
                expect(page.locator("#mainContent")).to_have_attribute("aria-busy", "false")
                expect(page.locator("#reportForm")).to_have_attribute("aria-busy", "false")

                mode = "fail"
                retry.focus()
                retry.press("Enter")
                expect(page.locator("#locationErrorText")).to_contain_text("Chưa tải được")
                expect(retry).to_be_focused()
                mode = "ok"
                retry.press("Enter")
                expect(page.locator("#locationError")).to_be_hidden()
                expect(select).to_have_value("tphcm")
                expect(page.locator("#mainContent")).to_be_focused()
                expect(page.locator("#locationTitle")).to_contain_text("Hồ Chí Minh")
                expect(page.locator("#mainContent")).to_have_attribute("aria-busy", "false")
                # The aborted initial request cannot replace the successful retry.
                for route in pending:
                    route.fulfill(json={"DiaDiem": places, "MacDinh": "hanoi"})
                pending.clear()
                page.clock.fast_forward(15001)
                expect(select).to_have_value("tphcm")
                expect(page.locator("#locationError")).to_be_hidden()

                # A user who moved away while retrying keeps their focus.
                select.select_option("tphcm")
                mode = "hold"
                page.reload(wait_until="domcontentloaded")
                page.clock.fast_forward(15001)
                retry.focus()
                retry.press("Enter")
                expect(select).to_have_attribute("aria-busy", "true")
                bell = page.locator("#notificationToggle")
                bell.focus()
                pending.pop().fulfill(json={"DiaDiem": places, "MacDinh": "hanoi"})
                expect(select).to_have_attribute("aria-busy", "false")
                expect(bell).to_be_focused()
                expect(select).to_have_value("tphcm")
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                assert not errors, errors
                assert all(method == "GET" for _, method in calls), calls
                results.append({"width": width, "timeout_unblocks_bootstrap": True,
                                "retry_keyboard": True, "late_response_ignored": True,
                                "focus_preserved": True, "no_page_errors": True})
                for route in pending:
                    route.abort()
                context.close()
        finally:
            browser.close()
    report = {"api": "mock", "clock": "virtual", "results": results}
    (OUTPUT / "catalogue-timeout-check.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report))


if __name__ == "__main__":
    run()
