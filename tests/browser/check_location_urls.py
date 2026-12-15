"""Shareable location URLs keep native tabs independent of shared storage."""

import json
from urllib.parse import parse_qs, urlparse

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
                # A link's place takes precedence over a different choice in another tab.
                context.add_init_script("try { localStorage.setItem('environment.location.v1', 'hanoi'); } catch (error) {}")
                page.goto(base + "/?keep=1&location=tphcm#reports", wait_until="domcontentloaded")
                expect(page.locator("#locationSelect")).to_have_value("tphcm")
                expect(page.locator("#reportForm")).to_have_attribute("aria-busy", "false")
                expect(page.locator("body")).to_have_attribute("data-dashboard-view", "reports")
                assert parse_qs(urlparse(page.url).query) == {"keep": ["1"], "location": ["tphcm"]}
                shortcut = page.locator('[data-section-shortcut][href="#air"]')
                with context.expect_page() as opened:
                    shortcut.click(modifiers=["Control"])
                child = opened.value
                expect(child.locator("#locationSelect")).to_have_value("tphcm")
                expect(child.locator("body")).to_have_attribute("data-dashboard-view", "air")
                child.close()
                page.reload(wait_until="domcontentloaded")
                expect(page.locator("#locationSelect")).to_have_value("tphcm")

                # Manual selection updates the URL without adding a navigation entry.
                page.locator('[data-section-shortcut][href="#air"]').click()
                page.locator("#backToOverview").click()
                expect(page.locator("#reportForm")).to_have_attribute("aria-busy", "false")
                length = page.evaluate("history.length")
                page.locator("#locationSelect").select_option("hanoi")
                expect(page.locator("#reportForm")).to_have_attribute("aria-busy", "false")
                assert page.evaluate("history.length") == length
                assert parse_qs(urlparse(page.url).query)["location"] == ["hanoi"]
                page.go_back()
                expect(page.locator("body")).to_have_attribute("data-dashboard-view", "air")
                expect(page.locator("#locationSelect")).to_have_value("hanoi")
                assert parse_qs(urlparse(page.url).query)["location"] == ["hanoi"]
                page.go_forward()
                expect(page.locator("body")).to_have_attribute("data-dashboard-view", "overview")

                page.goto(base + "/?location=unknown#air", wait_until="domcontentloaded")
                expect(page.locator("#locationSelect")).to_have_value("hanoi")
                assert parse_qs(urlparse(page.url).query)["location"] == ["hanoi"]
                assert all(method == "GET" for _, method in calls), calls
                context.close()

                # Storage denial still permits direct links, reload and native new tabs.
                context = browser.new_context(viewport={"width": width, "height": 900})
                context.route("https://**/*", lambda route: route.abort())
                context.add_init_script("""Object.defineProperty(window, 'localStorage', {
                    get() { throw new DOMException('Test storage denial', 'SecurityError'); }
                });""")
                context.on("page", lambda page: page.on("pageerror", lambda error: errors.append(str(error))))
                page = context.new_page()
                page.goto(base + "/?location=tphcm#air", wait_until="domcontentloaded")
                expect(page.locator("#locationSelect")).to_have_value("tphcm")
                with context.expect_page() as opened:
                    page.locator('[data-section-shortcut][href="#reports"]').click(modifiers=["Control"])
                child = opened.value
                expect(child.locator("#locationSelect")).to_have_value("tphcm")
                child.close()
                page.reload(wait_until="domcontentloaded")
                expect(page.locator("#locationSelect")).to_have_value("tphcm")
                assert not errors, errors
                assert all(method == "GET" for _, method in calls), calls
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                results.append({"width": width, "url_precedes_storage": True, "native_tabs": 2,
                                "reload_without_storage": True, "history_keeps_current_place": True,
                                "unknown_place_fallback": True, "no_page_errors": True})
                context.close()
        finally:
            browser.close()
    report = {"api": "mock", "results": results}
    (OUTPUT / "location-urls-check.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report))


if __name__ == "__main__":
    run()
