"""Named report regions expose horizontal and vertical scrolling to the keyboard."""

import json
from urllib.parse import urlparse

from playwright.sync_api import expect, sync_playwright

from common import OUTPUT, ROOT
from offline import mock_dashboard, static_dashboard
from report_fixture import saved_report


def run():
    place = next(item for item in json.loads((ROOT / "locations.json").read_text(encoding="utf-8"))
                 if item["MaDiaDiem"] == "hanoi")
    results = []
    with static_dashboard() as base, sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge", headless=True)
        try:
            for width in (1280, 390, 320):
                context = browser.new_context(viewport={"width": width, "height": 900}, reduced_motion="reduce")
                calls = mock_dashboard(context)
                errors = []
                page = context.new_page()
                page.on("pageerror", lambda error: errors.append(str(error)))

                def reports(route):
                    path = urlparse(route.request.url).path
                    calls.append((path, route.request.method))
                    report = saved_report(place)
                    route.fulfill(json=[{**report, "SoBanGhi": 35, "SoCanhBao": 0}]
                                  if path == "/api/baocao" else report)

                page.route("**/api/baocao?**", reports)
                page.route("**/api/baocao/*", reports)
                page.goto(base + "/#reports", wait_until="domcontentloaded")
                expect(page.locator("#reportForm")).to_have_attribute("aria-busy", "false")
                metrics = page.get_by_role("region", name="Thống kê các chỉ số", exact=True)
                trend = page.get_by_role("region", name="Diễn biến PM2.5 trong kỳ", exact=True)
                page.locator("#reportPrint").focus()
                page.keyboard.press("Tab")
                expect(metrics).to_be_focused()
                assert metrics.evaluate("element => getComputedStyle(element).outlineStyle") == "solid"
                horizontal = metrics.evaluate("element => element.scrollWidth > element.clientWidth")
                if width < 500:
                    assert horizontal, "Mobile fixture must overflow the metrics region"
                if horizontal:
                    scroll_y = page.evaluate("scrollY")
                    metrics.press("ArrowRight")
                    page.wait_for_function("document.querySelector('[aria-labelledby=reportMetricsTitle]').scrollLeft > 0")
                    assert page.evaluate("scrollY") == scroll_y
                    metrics.press("ArrowLeft")
                    page.wait_for_function("document.querySelector('[aria-labelledby=reportMetricsTitle]').scrollLeft === 0")
                page.keyboard.press("Tab")
                expect(trend).to_be_focused()
                assert trend.evaluate("element => element.scrollHeight > element.clientHeight")
                scroll_y = page.evaluate("scrollY")
                trend.press("PageDown")
                page.wait_for_function("document.querySelector('.report-trend-wrap').scrollTop > 0")
                assert page.evaluate("scrollY") == scroll_y
                trend.press("End")
                page.wait_for_function("""() => {
                    const element = document.querySelector('.report-trend-wrap');
                    return Math.abs(element.scrollHeight - element.clientHeight - element.scrollTop) < 2;
                }""")
                trend.press("Home")
                page.wait_for_function("document.querySelector('.report-trend-wrap').scrollTop === 0")
                page.keyboard.press("Tab")
                expect(page.locator('#reportHistory [data-report-id="31"]')).to_be_focused()
                page.keyboard.press("Shift+Tab")
                expect(trend).to_be_focused()
                assert not errors, errors
                assert all(method == "GET" for _, method in calls), calls
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                page.screenshot(path=str(OUTPUT / f"report-tables-{width}.png"))
                results.append({"width": width, "named_regions": 2, "tab_order": True,
                                "horizontal_keyboard_scroll": horizontal, "vertical_keyboard_scroll": True,
                                "page_scroll_preserved": True, "no_page_errors": True})
                context.close()
        finally:
            browser.close()
    report = {"api": "mock", "results": results}
    (OUTPUT / "report-tables-check.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report))


if __name__ == "__main__":
    run()
