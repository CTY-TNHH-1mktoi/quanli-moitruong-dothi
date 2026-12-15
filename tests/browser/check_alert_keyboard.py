"""Keyboard users can read overflowing alert history without scrolling the page."""

import json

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
                errors = []
                page = context.new_page()
                page.on("pageerror", lambda error: errors.append(str(error)))

                def history(route):
                    calls.append(("/api/canhbao", route.request.method))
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
                assert not errors, errors
                assert all(method == "GET" for _, method in calls), calls
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                results.append({"width": width, "height": 480, "arrow_opens_region": True,
                                "home_end_scroll": True, "page_scroll_preserved": True,
                                "refresh_preserves_focus": True, "escape_returns_to_bell": True,
                                "tab_exit_closes": True, "no_page_errors": True})
                context.close()
        finally:
            browser.close()
    report = {"api": "mock", "results": results}
    (OUTPUT / "alert-keyboard-check.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report))


if __name__ == "__main__":
    run()
