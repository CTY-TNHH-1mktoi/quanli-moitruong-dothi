"""Check mobile drawer focus, background isolation and desktop resizing offline."""

import json

from playwright.sync_api import expect, sync_playwright

from common import OUTPUT
from offline import mock_dashboard, static_dashboard


def run():
    results = []
    with static_dashboard() as base, sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge", headless=True)
        try:
            for width in (390, 320):
                context = browser.new_context(viewport={"width": width, "height": 900})
                calls = mock_dashboard(context)
                page = context.new_page()
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.goto(base, wait_until="domcontentloaded")
                expect(page.locator("#mainContent")).to_have_attribute("aria-busy", "false")
                page.locator("#locationSelect").select_option("tphcm")
                expect(page.locator("#mainContent")).to_have_attribute("aria-busy", "false")
                sidebar = page.locator("#dashboardSidebar")
                toggle = page.locator("#sidebarToggle")
                close = page.locator("#sidebarClose")
                last = sidebar.locator("[data-section-link]").last
                toggle.click()
                expect(sidebar).to_have_attribute("role", "dialog")
                expect(sidebar).to_have_attribute("aria-modal", "true")
                expect(close).to_be_focused()
                for selector in (".dashboard-header", "#mainContent", "#chatLauncher", "footer", ".skip-link"):
                    assert page.locator(selector).evaluate("element => element.inert"), selector
                close.press("Shift+Tab")
                expect(last).to_be_focused()
                last.press("Tab")
                expect(close).to_be_focused()
                # Focus cannot move behind the drawer, even through script.
                page.locator("#locationSearch").evaluate("element => element.focus()")
                expect(close).to_be_focused()
                page.screenshot(path=str(OUTPUT / f"sidebar-{width}.png"))
                close.press("Escape")
                expect(toggle).to_be_focused()
                expect(sidebar).to_have_attribute("aria-hidden", "true")
                assert page.locator("#mainContent").evaluate("element => !element.inert")

                toggle.click()
                last.click()
                expect(page.locator("body")).to_have_attribute("data-dashboard-view", "reports")
                expect(page.locator("#mainContent")).to_be_focused()
                expect(page.locator("#locationSelect")).to_have_value("tphcm")
                expect(sidebar).to_have_attribute("aria-hidden", "true")

                # Browser history must dismiss the modal before focusing its destination.
                toggle.click()
                page.go_back()
                expect(page.locator("body")).to_have_attribute("data-dashboard-view", "overview")
                expect(sidebar).to_have_attribute("aria-hidden", "true")
                expect(page.locator("#mainContent")).to_be_focused()
                assert page.locator("#mainContent").evaluate("element => !element.inert")
                toggle.click()
                page.go_forward()
                expect(page.locator("body")).to_have_attribute("data-dashboard-view", "reports")
                expect(sidebar).to_have_attribute("aria-hidden", "true")
                expect(page.locator("#mainContent")).to_be_focused()
                toggle.click()
                page.evaluate("location.hash = '#trends'")
                expect(page.locator("body")).to_have_attribute("data-dashboard-view", "trends")
                expect(sidebar).to_have_attribute("aria-hidden", "true")
                expect(page.locator("#mainContent")).to_be_focused()
                expect(page.locator("#locationSelect")).to_have_value("tphcm")

                # Repeated history notifications must not take an input's focus.
                page.locator("#locationSearch").focus()
                page.evaluate("dispatchEvent(new HashChangeEvent('hashchange'))")
                expect(page.locator("#locationSearch")).to_be_focused()

                toggle.click()
                # A tap on the uncovered backdrop closes and returns focus.
                page.locator("#sidebarBackdrop").click(position={"x": width - 10, "y": 100})
                expect(toggle).to_be_focused()
                toggle.click()
                close.click()
                expect(toggle).to_be_focused()

                toggle.click()
                page.set_viewport_size({"width": 1280, "height": 900})
                expect(toggle).to_be_focused()
                assert page.locator("#mainContent").evaluate("element => !element.inert")
                toggle.click()
                expect(sidebar).not_to_have_attribute("aria-modal", "true")
                assert page.locator(".dashboard-header").evaluate("element => !element.inert")
                page.locator("#locationSearch").focus()
                expect(page.locator("#locationSearch")).to_be_focused()
                # A desktop drawer also returns focus if resizing hides its focused link.
                last.focus()
                page.set_viewport_size({"width": width, "height": 900})
                expect(toggle).to_be_focused()
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                assert not errors, errors
                assert all(method == "GET" for _, method in calls), calls
                results.append({"width": width, "focus_loop": True, "background_inert": True,
                                "close_methods": 3, "navigation_focus": True, "resize_focus": True,
                                "history_closes_drawer": True, "hash_closes_drawer": True,
                                "location_preserved": True, "no_page_errors": True})
                context.close()
        finally:
            browser.close()
    report = {"api": "mock", "results": results}
    (OUTPUT / "sidebar-check.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    run()
