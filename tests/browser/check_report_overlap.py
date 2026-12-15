"""Offset paging skips existing reports when new reports move later pages."""

import json
from urllib.parse import parse_qs, urlparse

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
                context = browser.new_context(viewport={"width": width, "height": 900})
                calls = mock_dashboard(context)
                errors, offsets = [], []
                identifiers = list(range(31, 10, -1))
                invalid = False
                page = context.new_page()
                page.on("pageerror", lambda error: errors.append(str(error)))

                def reports(route):
                    parsed = urlparse(route.request.url)
                    calls.append((parsed.path, route.request.method))
                    if parsed.path != "/api/baocao":
                        route.fulfill(json=saved_report(place, int(parsed.path.rsplit("/", 1)[1])))
                        return
                    query = parse_qs(parsed.query)
                    assert query["location"] == ["hanoi"], query
                    offset = int(query["offset"][0])
                    offsets.append(offset)
                    ids = identifiers[offset:offset + 10]
                    if invalid:
                        ids = [ids[0], ids[0]]
                    route.fulfill(json=[{**saved_report(place, identifier), "SoBanGhi": 35, "SoCanhBao": 0}
                                        for identifier in ids])

                page.route("**/api/baocao?**", reports)
                page.route("**/api/baocao/*", reports)
                page.goto(base + "/#reports", wait_until="domcontentloaded")
                history = page.locator("#reportHistory")
                buttons = history.locator("[data-report-id]")
                more = page.locator("#reportHistoryMore")
                status = page.locator("#reportStatus")

                def ready():
                    expect(history).to_have_attribute("aria-busy", "false")

                def next_page():
                    more.focus()
                    more.press("Enter")
                    ready()

                def ids_equal(expected):
                    assert buttons.evaluate_all("items => items.map(item => Number(item.dataset.reportId))") == expected

                ready()
                identifiers.insert(0, 32)
                next_page()
                expect(buttons).to_have_count(19)
                ids_equal(list(range(31, 12, -1)))
                expect(history.locator('[data-report-id="21"]')).to_be_focused()
                expect(status).to_have_text("Đã tải thêm 9 báo cáo. Đang hiển thị 19 báo cáo đã lưu.")
                next_page()
                expect(more).to_be_hidden()
                ids_equal(list(range(31, 10, -1)))
                assert offsets == [0, 10, 20], offsets
                expect(page.locator("#reportTitle")).to_contain_text("#31")

                # Ten insertions can make a whole page overlap. Raw offset still advances.
                identifiers = list(range(31, 10, -1))
                offsets.clear()
                page.reload(wait_until="domcontentloaded")
                ready()
                identifiers = list(range(41, 10, -1))
                next_page()
                expect(buttons).to_have_count(10)
                expect(more).to_be_visible()
                expect(more).to_be_enabled()
                expect(history.locator('[data-report-id="22"]')).to_be_focused()
                expect(status).to_have_text("Trang này không có báo cáo mới. Đang hiển thị 10 báo cáo đã lưu.")

                # Duplicate IDs within one response are malformed; retry keeps its offset.
                invalid = True
                next_page()
                expect(page.locator("#reportError")).to_be_visible()
                expect(page.locator("#reportRetry")).to_be_focused()
                expect(buttons).to_have_count(10)
                invalid = False
                next_page()
                expect(buttons).to_have_count(20)
                expect(history.locator('[data-report-id="21"]')).to_be_focused()
                next_page()
                ids_equal(list(range(31, 10, -1)))
                expect(more).to_be_hidden()
                expect(history.locator('[data-report-id="11"]')).to_be_focused()
                assert offsets == [0, 10, 20, 20, 30], offsets
                page.reload(wait_until="domcontentloaded")
                ready()
                expect(history.locator('[data-report-id="41"]')).to_be_visible()
                expect(page.locator("#reportTitle")).to_contain_text("#41")
                assert not errors, errors
                assert all(method == "GET" for _, method in calls), calls
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                results.append({"width": width, "overlap_skipped": True, "fully_overlapping_page": True,
                                "duplicate_payload_rejected": True, "raw_offset_and_retry": True,
                                "new_report_focus": True, "reload_gets_latest": True, "no_page_errors": True})
                context.close()
        finally:
            browser.close()
    report = {"api": "mock", "results": results}
    (OUTPUT / "report-overlap-check.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report))


if __name__ == "__main__":
    run()
