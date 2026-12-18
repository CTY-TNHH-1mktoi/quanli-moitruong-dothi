"""Search navigation puts keyboard focus at the selected destination."""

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
                search = page.locator("#locationSearch")
                popup = page.locator("#headerSearchResults")
                expect(main).to_have_attribute("aria-busy", "false")

                search.evaluate("""input => {
                    document.addEventListener('keydown', event => {
                        input.dataset.arrowPrevented = String(event.defaultPrevented);
                    }, {once: true});
                }""")
                search.press("ArrowDown")
                expect(search).to_have_attribute("data-arrow-prevented", "false")
                expect(popup).to_be_hidden()

                search.fill("bao cao")
                search.press("ArrowDown")
                expect(search).to_have_attribute("aria-activedescendant", "headerSearchResult-0")
                expect(popup.get_by_role("option").first).to_have_attribute("aria-selected", "true")
                search.press("Enter")
                expect(page.locator("body")).to_have_attribute("data-dashboard-view", "reports")
                expect(main).to_be_focused()
                expect(search).to_have_value("")
                expect(search).to_have_attribute("aria-expanded", "false")
                expect(popup).to_be_hidden()
                page.go_back()
                expect(page.locator("body")).to_have_attribute("data-dashboard-view", "overview")
                expect(main).to_be_focused()

                # Pointer and keyboard choices use the same destination focus.
                search.fill("ban do")
                popup.get_by_role("option").click()
                expect(page.locator("body")).to_have_attribute("data-dashboard-view", "environmentMap")
                expect(main).to_be_focused()
                search.fill("ho chi minh")
                search.press("Enter")
                expect(page.locator("#locationSelect")).to_have_value("tphcm")
                expect(main).to_be_focused()
                expect(main).to_have_attribute("aria-busy", "false")
                expect(page.locator("#reportForm")).to_have_attribute("aria-busy", "false")

                search.fill("canh bao")
                search.press("Enter")
                expect(page.locator("#alerts")).to_be_visible()
                expect(page.locator("#notificationToggle")).to_be_focused()
                page.locator("#notificationClose").click()
                sidebar_toggle = page.locator("#sidebarToggle")
                if width == 1280:
                    sidebar_toggle.click()
                    expect(sidebar_toggle).to_have_attribute("aria-expanded", "true")
                search.fill("bao cao")
                search.press("ArrowUp")
                search.press("Escape")
                expect(search).to_be_focused()
                expect(search).to_have_value("bao cao")
                expect(popup).to_be_hidden()
                assert search.get_attribute("aria-activedescendant") is None
                expect(page.locator("body")).to_have_attribute("data-dashboard-view", "environmentMap")
                search.click()
                expect(search).to_be_focused()
                expect(search).to_have_attribute("aria-expanded", "true")
                expect(popup.get_by_role("option", name="Báo cáo môi trường")).to_be_visible()
                if width == 1280:
                    expect(sidebar_toggle).to_have_attribute("aria-expanded", "true")
                    page.locator("#sidebarClose").click()
                search.fill("khong-co-ket-qua-123")
                search.press("Enter")
                expect(search).to_be_focused()
                expect(popup.get_by_role("option")).to_have_attribute("aria-disabled", "true")

                page.reload(wait_until="domcontentloaded")
                expect(page.locator("#locationSelect")).to_have_value("tphcm")
                expect(page.locator("body")).to_have_attribute("data-dashboard-view", "environmentMap")
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                assert not errors, errors
                assert all(method == "GET" for _, method in calls), calls
                results.append({"width": width, "keyboard_destination_focus": True,
                                "pointer_destination_focus": True, "place_focus": True,
                                "notifications_focus": True, "escape_no_results": True,
                                "pointer_reopens_dismissed_results": True, "native_empty_arrow": True,
                                "history_location_preserved": True})
                context.close()
        finally:
            browser.close()
    report = {"api": "mock", "results": results}
    (OUTPUT / "header-search-check.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report))


if __name__ == "__main__":
    run()
