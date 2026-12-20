"""Keep the visible map bounds through dashboard history navigation."""

from urllib.parse import parse_qs, urlparse

from playwright.sync_api import expect, sync_playwright

from offline import mock_dashboard, static_dashboard


def bounds_after(page, action, place="hanoi"):
    with page.expect_response(
        lambda response: "/api/bando/khongkhi?" in response.url
        and parse_qs(urlparse(response.url).query)["location"] == [place]
    ) as loaded:
        action()
    response = loaded.value
    assert response.ok, response.status
    query = parse_qs(urlparse(response.url).query)
    return {key: float(query[key][0]) for key in ("south", "west", "north", "east")}


def longitude(bounds):
    return (bounds["west"] + bounds["east"]) / 2


def run():
    with static_dashboard() as base, sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge", headless=True)
        try:
            for width in (1280, 390, 320):
                context = browser.new_context(viewport={"width": width, "height": 900})
                calls = mock_dashboard(context)
                page = context.new_page()
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                map_link = page.locator('[data-section-shortcut][href="#environmentMap"]')
                reports_link = page.locator('[data-section-shortcut][href="#reports"]')

                page.goto(base + "#reports", wait_until="domcontentloaded")
                expect(page.locator("#reportForm")).to_have_attribute("aria-busy", "false")
                initial = bounds_after(page, map_link.click)
                assert abs(longitude(initial) - 105.8542) < .01, initial
                zoomed = bounds_after(page, page.locator(".leaflet-control-zoom-in").click)
                assert zoomed["east"] - zoomed["west"] < .6 * (initial["east"] - initial["west"])
                explored = bounds_after(page, lambda: page.locator("#locationMap").press("ArrowRight"))
                assert longitude(explored) > longitude(zoomed) + .1, (zoomed, explored)

                reports_link.click()
                expect(page.locator("#environmentMap")).to_be_hidden()
                returned = bounds_after(page, page.go_back)
                assert all(abs(returned[key] - explored[key]) < .01 for key in explored), (explored, returned)

                recentered = bounds_after(page, page.locator("#mapRecenter").click)
                assert all(abs(recentered[key] - initial[key]) < .01 for key in initial), (initial, recentered)

                page.go_forward()
                expect(page.locator("#environmentMap")).to_be_hidden()
                search = page.locator("#locationSearch")
                search.fill("ho chi minh")
                search.press("Enter")
                expect(page.locator("#locationSelect")).to_have_value("tphcm")
                changed = bounds_after(page, map_link.click, "tphcm")
                assert abs(longitude(changed) - 106.62965) < .01, changed
                assert changed["south"] < 10.82302 < changed["north"], changed
                assert not errors, errors
                assert all(method == "GET" for _, method in calls), calls
                context.close()
                print(f"{width}px: lần mở đầu, quay lại vùng đã xem, về địa điểm và đổi nơi khi ẩn đều qua.")
        finally:
            browser.close()


if __name__ == "__main__":
    run()
