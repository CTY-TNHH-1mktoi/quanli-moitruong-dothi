"""Explicit location metadata cannot mix another place into the dashboard."""

from copy import deepcopy
import json
from urllib.parse import parse_qs, urlparse

from playwright.sync_api import expect, sync_playwright

from common import OUTPUT, ROOT
from offline import mock_dashboard, static_dashboard


def run():
    places = {place["MaDiaDiem"]: place for place in
              json.loads((ROOT / "locations.json").read_text(encoding="utf-8"))}
    good = {"DiaDiem": places["hanoi"], "DuLieu": {"US_AQI": 45, "PM25": 12},
            "ThoiGian": "2026-12-01T09:00:00+07:00"}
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
                snapshot, history, match_request = good, [], False

                def monitoring(route):
                    parsed = urlparse(route.request.url)
                    calls.append((parsed.path, route.request.method))
                    identifier = parse_qs(parsed.query)["location"][0]
                    if parsed.path == "/api/capnhat":
                        data = {**good, "DiaDiem": places[identifier]} if match_request else snapshot
                    else:
                        data = history
                    route.fulfill(json=data)

                page.route("**/api/capnhat?**", monitoring)
                page.route("**/api/dulieu/lichsu?**", monitoring)
                page.goto(base, wait_until="domcontentloaded")
                main = page.locator("#mainContent")
                expect(main).to_have_attribute("aria-busy", "false")
                expect(page.locator("#reportForm")).to_have_attribute("aria-busy", "false")
                original = page.locator("#air").inner_text()
                updated_at = page.locator("#lastUpdate").inner_text()

                for place in (places["tphcm"], None, [], {}, {"MaDiaDiem": True}):
                    snapshot = {**deepcopy(good), "DiaDiem": place,
                                "DuLieu": {"US_AQI": 150}, "ThoiGian": "2026-12-01T10:00:00+07:00"}
                    page.locator("#refreshDashboard").click()
                    expect(main).to_have_attribute("aria-busy", "false")
                    expect(page.locator("#errorBox")).to_be_visible()
                    assert page.locator("#air").inner_text() == original
                    expect(page.locator("#lastUpdate")).to_have_text(updated_at)
                    expect(page.locator("#refreshDashboard")).to_be_enabled()

                snapshot = good
                history = [{"MaDiaDiem": "hanoi", "PM25": 12, "ThoiGian": good["ThoiGian"]},
                           {"MaDiaDiem": "tphcm", "PM25": 250, "ThoiGian": good["ThoiGian"]}]
                page.locator("#refreshDashboard").click()
                expect(main).to_have_attribute("aria-busy", "false")
                expect(page.locator("#statusText")).to_have_text("Chưa tải đủ dữ liệu")
                expect(page.locator("#trendLabel")).to_have_text("Không tải được lịch sử")
                expect(page.locator("#trendValue")).to_have_text("—")
                expect(page.locator("#aqiValue")).to_have_text("45")

                # Changing the picker clears the old snapshot before rejecting the wrong place.
                history = []
                page.locator("#locationSelect").select_option("tphcm")
                expect(main).to_have_attribute("aria-busy", "false")
                expect(page.locator("#errorText")).to_contain_text("không thuộc địa điểm")
                expect(page.locator("#aqiValue")).to_have_text("—")
                expect(page.locator("#lastUpdate")).to_have_text("—")
                match_request = True
                page.locator("#retryBtn").click()
                expect(main).to_have_attribute("aria-busy", "false")
                expect(page.locator("#errorBox")).to_be_hidden()
                expect(page.locator("#aqiValue")).to_have_text("45")
                expect(page.locator("#locationSelect")).to_have_value("tphcm")
                assert not errors, errors
                assert all(method == "GET" for _, method in calls), calls
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                results.append({"width": width, "invalid_locations_rejected": 5,
                                "old_snapshot_preserved": True, "mixed_history_rejected": True,
                                "location_change_clears_snapshot": True, "retry_recovers": True})
                context.close()
        finally:
            browser.close()
    report = {"api": "mock", "results": results}
    (OUTPUT / "dashboard-locations-check.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report))


if __name__ == "__main__":
    run()
