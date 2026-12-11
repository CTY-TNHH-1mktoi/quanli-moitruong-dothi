"""Malformed catalogues cannot poison location bootstrap or navigation."""

from copy import deepcopy
import json

from playwright.sync_api import expect, sync_playwright

from common import OUTPUT, ROOT
from offline import mock_dashboard, static_dashboard


def run():
    places = json.loads((ROOT / "locations.json").read_text(encoding="utf-8"))[:2]
    good = {"DiaDiem": places, "MacDinh": "tphcm"}
    invalid = [{"DiaDiem": [None]}, None, [], {}, {"DiaDiem": []},
               {"DiaDiem": {}}, {"DiaDiem": [places[0], places[0]]}]
    for field, values in {
        "MaDiaDiem": (None, "", " ", 1), "Ten": (None, "", []),
        "Nhom": (None, " ", {}), "TenKhuVucTiengOn": (None, "", False),
        "ViDo": (None, "21", True, 91, -91, float("inf")),
        "KinhDo": (None, "105", False, 181, -181, -float("inf")),
    }.items():
        for value in values:
            payload = deepcopy(good)
            payload["DiaDiem"][1][field] = value
            invalid.append(payload)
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
                payload = invalid[0]

                def catalogue(route):
                    calls.append(("/api/diadiem", route.request.method))
                    body = json.dumps(payload).replace("-Infinity", "-1e309").replace("Infinity", "1e309")
                    route.fulfill(body=body, content_type="application/json")

                page.route("**/api/diadiem", catalogue)
                page.goto(base, wait_until="domcontentloaded")
                main = page.locator("#mainContent")
                retry = page.locator("#locationRetry")
                select = page.locator("#locationSelect")
                search = page.locator("#locationSearch")
                for index, payload in enumerate(invalid):
                    if index:
                        retry.focus()
                        retry.press("Enter")
                        expect(retry).to_be_focused()
                    expect(page.locator("#locationError")).to_be_visible()
                    expect(select).to_have_attribute("aria-busy", "false")
                    expect(select).to_be_disabled()
                    expect(search).to_be_enabled()
                    expect(page.locator("#locateMe")).to_be_disabled()
                    expect(main).to_have_attribute("aria-busy", "false")
                    expect(page.locator("#reportForm")).to_have_attribute("aria-busy", "false")
                    expect(page.locator("#locationTitle")).to_have_text("Hà Nội")
                    assert page.evaluate("EnvironmentLocation.current.MaDiaDiem") == "hanoi"
                    assert page.evaluate("EnvironmentLocation.places.length") == 0
                    assert not errors, errors

                # Function search still works while the catalogue is unavailable.
                search.fill("bao cao")
                search.press("Enter")
                expect(page.locator("body")).to_have_attribute("data-dashboard-view", "reports")
                expect(main).to_be_focused()
                page.locator("#backToOverview").click()
                payload = good
                retry.focus()
                retry.press("Enter")
                expect(page.locator("#locationError")).to_be_hidden()
                expect(select).to_have_value("tphcm")
                expect(select).to_be_enabled()
                expect(main).to_have_attribute("aria-busy", "false")
                expect(page.locator("#reportForm")).to_have_attribute("aria-busy", "false")
                expect(main).to_be_focused()
                search.fill("ha noi")
                search.press("Enter")
                expect(select).to_have_value("hanoi")
                expect(main).to_have_attribute("aria-busy", "false")
                expect(page.locator("#reportForm")).to_have_attribute("aria-busy", "false")
                select.select_option("tphcm")
                expect(main).to_have_attribute("aria-busy", "false")
                expect(page.locator("#reportForm")).to_have_attribute("aria-busy", "false")
                page.reload(wait_until="domcontentloaded")
                expect(select).to_have_value("tphcm")
                expect(select).to_be_enabled()
                expect(page.locator("#locationError")).to_be_hidden()
                assert not errors, errors
                assert all(method == "GET" for _, method in calls), calls
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                results.append({"width": width, "invalid_catalogues": len(invalid),
                                "bootstrap_and_function_search": True, "retry_and_place_search": True,
                                "selection_persisted": True, "no_page_errors": True})
                context.close()
        finally:
            browser.close()
    report = {"api": "mock", "results": results}
    (OUTPUT / "catalogue-payloads-check.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report))


if __name__ == "__main__":
    run()
