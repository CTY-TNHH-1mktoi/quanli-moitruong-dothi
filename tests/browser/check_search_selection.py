"""Async catalogue/report updates keep the keyboard's chosen search result."""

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

                def hold(route, pending):
                    calls.append((route.request.url, route.request.method))
                    pending.append(route)

                context.route("**/api/diadiem", lambda route: hold(route, pending_catalogue))
                context.route("**/api/baocao?**", lambda route: hold(route, pending_reports))
                page = context.new_page()
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.goto(base, wait_until="domcontentloaded")
                search = page.locator("#locationSearch")
                popup = page.locator("#headerSearchResults")
                search.fill("a")
                for _ in range(3):
                    search.press("ArrowDown")
                active = search.get_attribute("aria-activedescendant")
                choice = page.locator(f"#{active}")
                expect(choice).to_have_text("Phân tích & tư vấn")

                pending_catalogue.pop().fulfill(json={"DiaDiem": places, "MacDinh": "hanoi"})
                expect(page.locator("#reportForm")).to_have_attribute("aria-busy", "true")
                expect(search).to_have_attribute("aria-activedescendant", active)
                expect(choice).to_have_attribute("aria-selected", "true")
                pending_reports.pop().fulfill(json=[])
                expect(page.locator("#reportForm")).to_have_attribute("aria-busy", "false")
                expect(search).to_have_attribute("aria-activedescendant", active)
                expect(choice).to_have_attribute("aria-selected", "true")
                search.press("Enter")
                expect(page.locator("body")).to_have_attribute("data-dashboard-view", "insights")
                expect(page.locator("#mainContent")).to_be_focused()

                # Editing the query still clears a previous keyboard choice.
                search.fill("a")
                search.press("ArrowDown")
                search.fill("bao cao")
                assert search.get_attribute("aria-activedescendant") is None
                search.press("Enter")
                expect(page.locator("body")).to_have_attribute("data-dashboard-view", "reports")

                # A location that becomes unavailable must lose its selection.
                search.fill("ho chi minh")
                search.press("ArrowDown")
                expect(popup.get_by_role("option").first).to_have_attribute("aria-selected", "true")
                page.evaluate("window.EnvironmentLocation.setBusy('selection-test', true)")
                expect(popup.get_by_role("option").first).to_have_attribute("aria-disabled", "true")
                assert search.get_attribute("aria-activedescendant") is None
                search.press("Enter")
                expect(page.locator("#locationSelect")).to_have_value("hanoi")
                page.evaluate("window.EnvironmentLocation.setBusy('selection-test', false)")
                expect(popup.get_by_role("option").first).to_have_attribute("aria-disabled", "false")
                assert search.get_attribute("aria-activedescendant") is None
                assert not errors, errors
                assert all(method == "GET" for _, method in calls), calls
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                results.append({"width": width, "catalogue_selection_preserved": True,
                                "reports_selection_preserved": True, "enter_uses_chosen_result": True,
                                "query_edit_resets_selection": True, "disabled_choice_cleared": True})
                context.close()
        finally:
            browser.close()
    report = {"api": "mock", "results": results}
    (OUTPUT / "search-selection-check.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report))


if __name__ == "__main__":
    run()
