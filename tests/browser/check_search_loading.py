"""Function search stays usable while catalogue or report requests are pending."""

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
                pending_catalogue, pending_reports, errors = [], [], []
                context.route("**/api/diadiem", lambda route: pending_catalogue.append(route))
                hold_reports = True

                def reports(route):
                    calls.append(("/api/baocao", route.request.method))
                    if hold_reports:
                        pending_reports.append(route)
                    else:
                        route.fulfill(json=[])

                context.route("**/api/baocao?**", reports)
                page = context.new_page()
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.goto(base, wait_until="domcontentloaded")
                search = page.locator("#locationSearch")
                popup = page.locator("#headerSearchResults")
                select = page.locator("#locationSelect")
                expect(select).to_have_attribute("aria-busy", "true")
                expect(search).to_be_enabled()
                search.fill("bao cao")
                search.press("Enter")
                expect(page.locator("body")).to_have_attribute("data-dashboard-view", "reports")
                expect(page.locator("#mainContent")).to_be_focused()
                pending_catalogue.pop().fulfill(json={"DiaDiem": places, "MacDinh": "hanoi"})
                expect(page.locator("#reportForm")).to_have_attribute("aria-busy", "true")
                expect(select).to_have_attribute("aria-busy", "false")
                expect(select).to_be_disabled()
                expect(search).to_be_enabled()

                # Changing location stays locked until the report request finishes.
                search.fill("ho chi minh")
                option = popup.get_by_role("option").first
                expect(option).to_have_attribute("aria-disabled", "true")
                expect(option).to_contain_text("Chờ xử lý xong")
                search.press("ArrowDown")
                assert search.get_attribute("aria-activedescendant") is None
                search.press("Enter")
                expect(select).to_have_value("hanoi")
                expect(search).to_be_focused()
                option.click(force=True)
                expect(select).to_have_value("hanoi")

                search.fill("a")
                enabled_count = popup.locator('[role="option"][aria-disabled="false"]').count()
                assert enabled_count > 0
                assert popup.locator('[role="option"][aria-disabled="true"]').count() > 0
                for _ in range(enabled_count + 1):
                    search.press("ArrowDown")
                    active = search.get_attribute("aria-activedescendant")
                    expect(page.locator(f"#{active}")).to_have_attribute("aria-disabled", "false")

                search.fill("xu huong")
                search.press("ArrowDown")
                search.press("Enter")
                expect(page.locator("body")).to_have_attribute("data-dashboard-view", "trends")
                search.fill("canh bao")
                search.press("Enter")
                expect(page.locator("#alerts")).to_be_visible()
                page.locator("#notificationClose").click()

                # An open result updates when changing location becomes available.
                search.fill("ho chi minh")
                expect(option).to_have_attribute("aria-disabled", "true")
                page.screenshot(path=str(OUTPUT / f"search-loading-{width}.png"))
                hold_reports = False
                pending_reports.pop().fulfill(json=[])
                expect(page.locator("#reportForm")).to_have_attribute("aria-busy", "false")
                expect(option).to_have_attribute("aria-disabled", "false")
                search.press("ArrowDown")
                expect(search).to_have_attribute("aria-activedescendant", "headerSearchResult-0")
                search.press("Enter")
                expect(select).to_have_value("tphcm")
                expect(page.locator("#mainContent")).to_be_focused()
                expect(page.locator("#reportForm")).to_have_attribute("aria-busy", "false")
                assert not errors, errors
                assert all(method == "GET" for _, method in calls), calls
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                results.append({"width": width, "pending_catalogue_navigation": True,
                                "pending_reports_navigation": True, "places_locked_until_ready": True,
                                "open_result_updates": True, "mixed_results_skip_locked_places": True,
                                "no_page_errors": True})
                context.close()
        finally:
            browser.close()
    report = {"api": "mock", "results": results}
    (OUTPUT / "search-loading-check.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report))


if __name__ == "__main__":
    run()
