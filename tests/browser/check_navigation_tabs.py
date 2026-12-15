"""Modified navigation clicks keep native tabs while plain clicks change views."""

import json

from playwright.sync_api import expect, sync_playwright

from common import OUTPUT
from offline import mock_dashboard_server


def run():
    results = []
    with mock_dashboard_server() as (base, calls), sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge", headless=True)
        try:
            for width in (1280, 390, 320):
                context = browser.new_context(viewport={"width": width, "height": 900})
                context.route("https://**/*", lambda route: route.abort())
                errors = []
                context.on("page", lambda page: page.on("pageerror", lambda error: errors.append(str(error))))
                page = context.new_page()
                page.goto(base, wait_until="domcontentloaded")
                expect(page.locator("#reportForm")).to_have_attribute("aria-busy", "false")
                page.locator("#locationSelect").select_option("tphcm")
                expect(page.locator("#reportForm")).to_have_attribute("aria-busy", "false")
                expect(page.locator("#mainContent")).to_have_attribute("aria-busy", "false")

                def new_tab(link, view):
                    previous_url = page.url
                    previous_view = page.locator("body").get_attribute("data-dashboard-view")
                    with context.expect_page(timeout=5000) as opened:
                        link.click(modifiers=["Control"])
                    child = opened.value
                    child.wait_for_load_state("domcontentloaded")
                    expect(child.locator("body")).to_have_attribute("data-dashboard-view", view)
                    expect(child.locator("#locationSelect")).to_have_value("tphcm")
                    assert page.url == previous_url
                    expect(page.locator("body")).to_have_attribute("data-dashboard-view", previous_view)
                    child.close()

                shortcut = page.locator('[data-section-shortcut][href="#reports"]')
                new_tab(shortcut, "reports")
                page.locator("#sidebarToggle").click()
                sidebar = page.locator("#dashboardSidebar")
                section = sidebar.locator('[data-section-link][href="#trends"]')
                new_tab(section, "trends")
                new_tab(sidebar.locator(".sidebar-brand"), "overview")
                page.locator("#sidebarClose").click()
                shortcut.click()
                expect(page.locator("body")).to_have_attribute("data-dashboard-view", "reports")
                expect(page.locator("#mainContent")).to_be_focused()
                new_tab(page.locator("#backToOverview"), "overview")

                # Meta, Shift and Alt must also reach the browser without cancellation.
                cancelled = page.locator("#backToOverview").evaluate("""link => {
                    const results = {};
                    for (const key of ['metaKey', 'shiftKey', 'altKey']) {
                        const event = new MouseEvent('click', {bubbles: true, cancelable: true, [key]: true});
                        // Prevent the synthetic event's native action after observing app handlers.
                        document.addEventListener('click', e => {
                            results[key] = e.defaultPrevented;
                            e.preventDefault();
                        }, {once: true});
                        link.dispatchEvent(event);
                    }
                    return results;
                }""")
                assert not any(cancelled.values()), cancelled
                page.locator("#backToOverview").click()
                expect(page.locator("body")).to_have_attribute("data-dashboard-view", "overview")
                expect(page.locator("#mainContent")).to_be_focused()
                assert not errors, errors
                assert all(method == "GET" for _, method in calls), calls
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                results.append({"width": width, "native_ctrl_click_tabs": 4,
                                "other_modifiers_not_cancelled": True, "plain_click_focus": True,
                                "selected_location_preserved": True, "no_page_errors": True})
                context.close()
        finally:
            browser.close()
    report = {"api": "mock", "results": results}
    (OUTPUT / "navigation-tabs-check.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report))


if __name__ == "__main__":
    run()
