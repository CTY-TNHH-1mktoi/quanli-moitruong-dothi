"""Invalid readings cannot appear as clean air or replace a valid snapshot."""

from copy import deepcopy
import json
import re

from playwright.sync_api import expect, sync_playwright

from common import OUTPUT
from offline import mock_dashboard, static_dashboard


def run():
    results = []
    readings = {"US_AQI": 45, "PM25": 12, "PM10": 24, "NhietDo": 25, "DoAm": 60, "TiengOn": 50}
    good = {"DuLieu": readings, "ThoiGian": "2025-10-02T09:00:00+07:00",
            "PhanTich": {"KetQua": "Tốt", "NhanXet": "Nhận xét giả lập", "KhuyenNghi": "Tư vấn giả lập"}}
    invalid = [(field, value) for field in readings
               for value in (True, "0", "", [], {}, float("inf"), -float("inf"))]
    invalid += [(field, -1) for field in readings if field != "NhietDo"]
    invalid += [("DoAm", 101)]
    with static_dashboard() as base, sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge", headless=True)
        try:
            for width in (1280, 390, 320):
                context = browser.new_context(viewport={"width": width, "height": 900})
                calls = mock_dashboard(context)
                page = context.new_page()
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                snapshot, history = good, []

                def monitoring(route):
                    calls.append((route.request.url, route.request.method))
                    data = snapshot if "/api/capnhat?" in route.request.url else history
                    # Legal JSON can still overflow a JavaScript number during parsing.
                    route.fulfill(body=json.dumps(data).replace("Infinity", "1e309"),
                                  content_type="application/json")

                page.route("**/api/capnhat?**", monitoring)
                page.route("**/api/dulieu/lichsu?**", monitoring)
                page.goto(base, wait_until="domcontentloaded")
                main = page.locator("#mainContent")
                expect(main).to_have_attribute("aria-busy", "false")
                original = page.locator("#air").inner_text()
                updated_at = page.locator("#lastUpdate").inner_text()
                for field, value in invalid:
                    snapshot = deepcopy(good)
                    snapshot["DuLieu"][field] = value
                    snapshot["ThoiGian"] = "2025-10-02T10:00:00+07:00"
                    page.locator("#refreshDashboard").click()
                    expect(main).to_have_attribute("aria-busy", "false")
                    expect(page.locator("#errorText")).to_have_text("Máy chủ trả về dữ liệu không đúng định dạng.")
                    expect(page.locator("#lastUpdate")).to_have_text(updated_at)
                    assert page.locator("#air").inner_text() == original, (field, value)
                    expect(page.locator("#aiAdvice")).to_have_text(good["PhanTich"]["KhuyenNghi"])
                    expect(page.locator("#refreshDashboard")).to_be_enabled()

                # Zero is a reading; temperatures below zero remain valid.
                snapshot = {**good, "DuLieu": {**dict.fromkeys(readings, 0), "NhietDo": -3.5}}
                history = [{"PM25": value, "ThoiGian": good["ThoiGian"]}
                           for value in (False, "", [], {}, -1, "12", None, 0, 12)]
                page.locator("#refreshDashboard").click()
                expect(main).to_have_attribute("aria-busy", "false")
                expect(page.locator("#errorBox")).to_be_hidden()
                expect(page.locator("#aqiValue")).to_have_text("0")
                expect(page.locator('[data-metric="temp"] [data-role="value"]')).to_have_text("-3.5")
                expect(page.locator('[data-metric="humidity"] [data-role="value"]')).to_have_text("0")
                page.locator("#locationSearch").fill("xu huong")
                page.locator("#locationSearch").press("Enter")
                expect(page.locator("#trendCanvas")).to_have_attribute("aria-label", re.compile("gồm 2 bản ghi"))
                expect(page.locator("#chartLabels time")).to_have_count(2)
                expect(page.locator("#trendValue")).to_have_text("12.0")
                page.locator("#backToOverview").click()

                # Missing readings cannot keep old analysis or create a zero history point.
                snapshot = {**good, "DuLieu": dict.fromkeys(readings)}
                history = [{"PM25": value} for value in (False, "", [], {}, -1, "12", None)]
                page.locator("#refreshDashboard").click()
                expect(main).to_have_attribute("aria-busy", "false")
                expect(page.locator("#aqiValue")).to_have_text("—")
                expect(page.locator("#aiAdvice")).to_be_empty()
                expect(page.locator('[data-metric="humidity"] [data-role="badge"]')).to_have_text("Chưa có dữ liệu")
                expect(page.locator("#trendValue")).to_have_text("—")
                expect(page.locator("#trendTime")).to_have_text("Chưa có bản ghi PM2.5.")

                # A malformed first response also leaves no invented reading behind.
                snapshot = {**good, "DuLieu": {**readings, "US_AQI": False}}
                page.reload(wait_until="domcontentloaded")
                expect(main).to_have_attribute("aria-busy", "false")
                expect(page.locator("#errorBox")).to_be_visible()
                expect(page.locator("#aqiValue")).to_have_text("—")
                expect(page.locator("#lastUpdate")).to_have_text("—")
                snapshot = {**good, "DuLieu": {**readings, "DoAm": 100}}
                page.locator("#refreshDashboard").click()
                expect(main).to_have_attribute("aria-busy", "false")
                expect(page.locator("#errorBox")).to_be_hidden()
                expect(page.locator('[data-metric="humidity"] [data-role="value"]')).to_have_text("100")
                page.screenshot(path=str(OUTPUT / f"dashboard-readings-{width}.png"), full_page=True)
                assert not errors, errors
                assert all(method == "GET" for _, method in calls), calls
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                results.append({"width": width, "invalid_snapshots_rejected": len(invalid),
                                "valid_snapshot_preserved": True, "zero_and_negative_temperature": True,
                                "invalid_history_not_zero": True, "missing_readings_clear_advice": True})
                context.close()
        finally:
            browser.close()
    report = {"api": "mock", "results": results}
    (OUTPUT / "dashboard-readings-check.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report))


if __name__ == "__main__":
    run()
