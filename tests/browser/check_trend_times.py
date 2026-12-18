"""Historical chart labels use saved timestamps, including missing-time states."""

from datetime import datetime, timedelta
import json
import re

from playwright.sync_api import expect, sync_playwright

from common import OUTPUT
from offline import mock_dashboard, static_dashboard


def run():
    start = datetime.fromisoformat("2025-10-01T08:00:00+07:00")
    history = [{"ThoiGian": (start + timedelta(days=i)).isoformat(), "PM25": i * 2}
               for i in range(12)]
    cases = [
        ("historical", history, "Bản ghi gần nhất: 08:00, 12/10/2025", "22.0"),
        ("zero", [{"ThoiGian": start.isoformat(), "PM25": 0}],
         "Bản ghi gần nhất: 08:00, 01/10/2025", "0.0"),
        ("empty", [], "Chưa có bản ghi PM2.5.", "—"),
        ("missing", [{"ThoiGian": None, "PM25": 12}],
         "Bản ghi gần nhất chưa có thời gian hợp lệ.", "12.0"),
        ("invalid", [{"ThoiGian": "khong-phai-ngay", "PM25": 12}],
         "Bản ghi gần nhất chưa có thời gian hợp lệ.", "12.0"),
        ("unavailable", [], "Chưa tải được lịch sử PM2.5.", "—"),
    ]
    results = []
    with static_dashboard() as base, sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge", headless=True)
        try:
            for width in (1280, 390, 320):
                for name, rows, timestamp, value in cases:
                    context = browser.new_context(viewport={"width": width, "height": 900},
                                                  timezone_id="Asia/Ho_Chi_Minh")
                    calls = mock_dashboard(context, history=rows)
                    if name == "unavailable":
                        def fail_history(route):
                            calls.append(("/api/dulieu/lichsu", route.request.method))
                            route.fulfill(status=503, json={"loi": "Lịch sử tạm thời không khả dụng."})
                        context.route("**/api/dulieu/lichsu?**", fail_history)
                    page = context.new_page()
                    errors = []
                    page.on("pageerror", lambda error: errors.append(str(error)))
                    page.add_init_script("""(() => {
                        const {arc, clearRect} = CanvasRenderingContext2D.prototype;
                        CanvasRenderingContext2D.prototype.clearRect = function (...args) {
                            if (this.canvas.id === 'trendCanvas') window.trendDotPositions = [];
                            return clearRect.call(this, ...args);
                        };
                        CanvasRenderingContext2D.prototype.arc = function (x, ...args) {
                            if (this.canvas.id === 'trendCanvas') window.trendDotPositions.push(x);
                            return arc.call(this, x, ...args);
                        };
                    })();""")
                    page.goto(base + "/#trends", wait_until="domcontentloaded")
                    expect(page.locator("#mainContent")).to_have_attribute("aria-busy", "false")
                    expect(page.locator("#trendTime")).to_have_text(timestamp)
                    expect(page.locator("#trendValue")).to_have_text(value)
                    labels = page.locator("#chartLabels")
                    expect(labels).not_to_contain_text("Hiện tại")
                    if name == "historical":
                        expect(labels.locator("time")).to_have_count(5)
                        expect(labels.locator("time").first).to_contain_text("01/10")
                        expect(labels.locator("time").last).to_contain_text("12/10")
                        expect(labels.locator("time").last).to_have_attribute("datetime", history[-1]["ThoiGian"])
                        expect(page.locator("#trendCanvas")).to_have_attribute("aria-label", re.compile(re.escape(timestamp)))
                        boxes = [label.bounding_box() for label in labels.locator("time").all()]
                        assert all(a["x"] + a["width"] <= b["x"] + 1 for a, b in zip(boxes, boxes[1:])), boxes
                        page.screenshot(path=str(OUTPUT / f"trend-times-{width}.png"))
                    elif name in ("missing", "invalid"):
                        expect(labels).to_have_text("—")
                        expect(labels).not_to_contain_text("1970")
                    elif name in ("empty", "unavailable"):
                        expect(labels.locator("time")).to_have_count(0)
                    if rows:
                        positions = page.evaluate("""() => {
                            const left = document.querySelector('#trendCanvas').getBoundingClientRect().left;
                            return Array.from(document.querySelector('#chartLabels').children, (label) => {
                                const {x, width} = label.getBoundingClientRect();
                                return x + width / 2 - left;
                            });
                        }""")
                        dots = page.evaluate("window.trendDotPositions")
                        indexes = (0, 3, 6, 8, 11) if name == "historical" else (0,)
                        assert len(positions) == len(indexes), positions
                        assert all(abs(x - dots[i]) <= 1 for x, i in zip(positions, indexes)), (positions, dots)
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                    assert not errors, errors
                    assert all(method == "GET" for _, method in calls), calls
                    results.append({"width": width, "case": name, "passed": True})
                    context.close()
        finally:
            browser.close()
    report = {"api": "mock", "results": results}
    (OUTPUT / "trend-times-check.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    run()
