"""Dashboard timestamps use Vietnam time and never invent a missing date."""

import json
import re

from playwright.sync_api import expect, sync_playwright

from common import OUTPUT
from offline import mock_dashboard, static_dashboard


def run():
    results = []
    cases = (
        ("2025-10-01T17:30:00Z", "00:30, 02/10/2025", "02/10 00:30"),
        ("2025-10-02T00:30:00+07:00", "00:30, 02/10/2025", "02/10 00:30"),
        ("2025-10-01T09:30:00-08:00", "00:30, 02/10/2025", "02/10 00:30"),
        ("2025-10-02T00:30:00", "00:30, 02/10/2025", "02/10 00:30"),
        ("2025-10-02 00:30:00", "00:30, 02/10/2025", "02/10 00:30"),
        (None, "—", "—"), ("", "—", "—"), (False, "—", "—"),
        (0, "—", "—"), ([], "—", "—"), ("not-a-date", "—", "—"),
        ("2026-02-29T00:30:00+07:00", "—", "—"),
        ("2025-02-30T00:30:00Z", "—", "—"),
        ("2025-04-31T00:30:00", "—", "—"),
        ("2025-10-02T24:00:00Z", "—", "—"),
        ("2025-10-02T00:30:00+24:00", "—", "—"),
    )
    with static_dashboard() as base, sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge", headless=True)
        try:
            for zone, width in (("UTC", 1280), ("America/Los_Angeles", 390),
                                ("Asia/Ho_Chi_Minh", 320)):
                context = browser.new_context(timezone_id=zone, viewport={"width": width, "height": 900})
                calls = mock_dashboard(context)
                page = context.new_page()
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                stamp = cases[0][0]

                def monitoring(route):
                    calls.append((route.request.url, route.request.method))
                    if "/api/capnhat?" in route.request.url:
                        data = {"DuLieu": {"US_AQI": 45, "TiengOn_ChiTiet": {"DoGanNhat": stamp}},
                                "ThoiGian": stamp}
                    elif "/api/canhbao?" in route.request.url:
                        data = [{"LoaiCanhBao": "PM2.5", "NoiDung": "Cảnh báo giả lập",
                                 "MucDo": "Cao", "ThoiGian": stamp}]
                    else:
                        data = [{"PM25": 12, "ThoiGian": stamp}]
                    route.fulfill(json=data)

                for path in ("capnhat", "dulieu/lichsu", "canhbao"):
                    page.route(f"**/api/{path}?**", monitoring)
                page.goto(base, wait_until="domcontentloaded")
                for index, (stamp, full, short) in enumerate(cases):
                    if index:
                        page.locator("#refreshDashboard").click()
                    expect(page.locator("#mainContent")).to_have_attribute("aria-busy", "false")
                    expect(page.locator("#lastUpdate")).to_have_text(full)
                    expect(page.locator("#warningHistory time")).to_have_text(short)
                    if full != "—":
                        expect(page.locator("#noiseSourceNote")).to_contain_text(full)
                    page.locator("#locationSearch").fill("xu huong")
                    page.locator("#locationSearch").press("Enter")
                    expect(page.locator("body")).to_have_attribute("data-dashboard-view", "trends")
                    labels = page.locator("#chartLabels")
                    if full == "—":
                        expect(page.locator("#trendTime")).to_have_text("Bản ghi gần nhất chưa có thời gian hợp lệ.")
                        expect(labels).to_have_text("—")
                        expect(labels.locator("time")).to_have_count(0)
                    else:
                        expect(page.locator("#trendTime")).to_have_text(f"Bản ghi gần nhất: {full}")
                        expect(labels.locator("time")).to_have_attribute("datetime", stamp)
                        expect(labels.locator("time")).to_have_attribute("title", full)
                        expect(labels.locator("time span")).to_have_text("00:30")
                        expect(labels.locator("time small")).to_have_text("02/10")
                    expect(page.locator("#trendCanvas")).to_have_attribute(
                        "aria-label", re.compile(re.escape(page.locator("#trendTime").inner_text())))
                    page.locator("#backToOverview").click()
                assert not errors, errors
                assert all(method == "GET" for _, method in calls), calls
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                results.append({"timezone": zone, "width": width, "cases": len(cases),
                                "vietnam_times": True, "missing_dates_not_invented": True})
                context.close()
        finally:
            browser.close()
    report = {"api": "mock", "results": results}
    (OUTPUT / "dashboard-times-check.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report))


if __name__ == "__main__":
    run()
