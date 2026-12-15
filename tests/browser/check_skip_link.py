"""Skipping the header preserves the active view and browser history."""

import json

from playwright.sync_api import expect, sync_playwright

from common import OUTPUT
from offline import mock_dashboard, static_dashboard


def run():
    results = []
    with static_dashboard() as base, sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge", headless=True)
        try:
            for width in (1280, 390, 320):
                context = browser.new_context(viewport={"width": width, "height": 900})
                calls = mock_dashboard(context)
                page = context.new_page()
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.goto(base, wait_until="domcontentloaded")
                main = page.locator("#mainContent")
                expect(main).to_have_attribute("aria-busy", "false")
                expect(page.locator("#reportForm")).to_have_attribute("aria-busy", "false")
                page.locator("#locationSelect").select_option("tphcm")
                expect(page.locator("#reportForm")).to_have_attribute("aria-busy", "false")
                page.locator('[data-section-shortcut][href="#reports"]').click()
                before_url = page.url
                before_history = page.evaluate("history.length")

                # Tab reaches the first link from the start of the document.
                page.reload(wait_until="domcontentloaded")
                page.keyboard.press("Tab")
                skip = page.get_by_role("link", name="Đến nội dung chính", exact=True)
                expect(skip).to_be_focused()
                skip.press("Enter")
                expect(main).to_be_focused()
                assert page.url == before_url, "Skip link replaced the view hash"
                assert page.evaluate("history.length") == before_history
                expect(page.locator("body")).to_have_attribute("data-dashboard-view", "reports")
                expect(page.locator("#locationSelect")).to_have_value("tphcm")

                page.reload(wait_until="domcontentloaded")
                expect(page.locator("body")).to_have_attribute("data-dashboard-view", "reports")
                page.go_back()
                expect(page.locator("body")).to_have_attribute("data-dashboard-view", "overview")
                page.go_forward()
                expect(page.locator("body")).to_have_attribute("data-dashboard-view", "reports")
                assert not errors, errors
                assert all(method == "GET" for _, method in calls), calls
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                results.append({"width": width, "keyboard_skip_focus": True,
                                "view_url_preserved": True, "no_extra_history": True,
                                "reload_back_forward": True, "location_preserved": True})
                context.close()
        finally:
            browser.close()
    report = {"api": "mock", "results": results}
    (OUTPUT / "skip-link-check.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report))


if __name__ == "__main__":
    run()
