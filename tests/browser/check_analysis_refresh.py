"""A new snapshot cannot keep advice from the previous snapshot."""

import json

from playwright.sync_api import expect, sync_playwright

from common import OUTPUT
from offline import mock_dashboard, static_dashboard


def run():
    results = []
    analysis = {"KetQua": "Tốt", "NhanXet": "Nhận xét giả lập cũ", "KhuyenNghi": "Tư vấn giả lập cũ"}
    with static_dashboard() as base, sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge", headless=True)
        try:
            for width in (1280, 390, 320):
                context = browser.new_context(viewport={"width": width, "height": 900})
                calls = mock_dashboard(context)
                page = context.new_page()
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                snapshot = {"DuLieu": {"US_AQI": 45}, "PhanTich": analysis}

                def current(route):
                    calls.append(("/api/capnhat", route.request.method))
                    route.fulfill(json=snapshot)

                page.route("**/api/capnhat?**", current)
                page.goto(base, wait_until="domcontentloaded")
                main = page.locator("#mainContent")
                expect(main).to_have_attribute("aria-busy", "false")
                expect(page.locator("#aqiStatus")).to_have_text("Tốt")
                expect(page.locator("#aiAdvice")).to_have_text(analysis["KhuyenNghi"])

                snapshot = {"DuLieu": {"US_AQI": 120}}
                page.locator("#refreshDashboard").click()
                expect(main).to_have_attribute("aria-busy", "false")
                expect(page.locator("#aqiValue")).to_have_text("120")
                expect(page.locator("#aqiStatus")).to_have_text("Chưa có phân tích")
                expect(page.locator("#aiTitle")).to_have_text("Chưa có tư vấn")
                expect(page.locator("#aiAdvice")).to_be_empty()
                expect(page.locator("#aiBox")).not_to_have_class("ai-placeholder filled")
                expect(page.locator("#aqiCard")).not_to_have_attribute("data-level", "good")

                snapshot = {"DuLieu": {"US_AQI": 45}, "PhanTich": analysis}
                page.locator("#refreshDashboard").click()
                expect(main).to_have_attribute("aria-busy", "false")
                expect(page.locator("#aiAdvice")).to_have_text(analysis["KhuyenNghi"])
                snapshot = {"DuLieu": {}, "PhanTich": analysis}
                page.locator("#refreshDashboard").click()
                expect(main).to_have_attribute("aria-busy", "false")
                expect(page.locator("#aqiValue")).to_have_text("—")
                expect(page.locator("#aqiStatus")).to_have_text("Chưa có dữ liệu")
                expect(page.locator("#aiAdvice")).to_be_empty()
                assert not page.locator("#aqiCard").get_attribute("data-level")
                assert not errors, errors
                assert all(method == "GET" for _, method in calls), calls
                results.append({"width": width, "missing_analysis_clears_advice": True,
                                "missing_aqi_clears_analysis": True, "recovery": True})
                context.close()
        finally:
            browser.close()
    report = {"api": "mock", "results": results}
    (OUTPUT / "analysis-refresh-check.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report))


if __name__ == "__main__":
    run()
