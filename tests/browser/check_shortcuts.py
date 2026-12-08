"""Check dashboard navigation on a static server with mocked API responses."""

import json
from contextlib import contextmanager, ExitStack
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from urllib.parse import parse_qs, urlparse

from playwright.sync_api import expect, sync_playwright

from common import OUTPUT, ROOT


class StaticHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@contextmanager
def dashboard_refresh(page, identifier):
    """Wait for this location's responses before checking the rendered state."""
    with ExitStack() as stack:
        responses = []
        for path in ("/api/capnhat", "/api/dulieu/lichsu", "/api/canhbao"):
            def matches(response, path=path):
                parsed = urlparse(response.url)
                return (parsed.path == path
                        and parse_qs(parsed.query).get("location") == [identifier])

            responses.append(stack.enter_context(page.expect_response(matches)))
        yield
    for response in responses:
        assert response.value.ok, response.value.url
        assert response.value.body(), response.value.url
    expect(page.locator("#mainContent")).to_have_attribute("aria-busy", "false")
    expect(page.locator("#errorBox")).to_be_hidden()
    expect(page.locator("#locationSelect")).to_have_value(identifier)


def run():
    places = json.loads((ROOT / "locations.json").read_text(encoding="utf-8"))
    by_id = {place["MaDiaDiem"]: place for place in places}
    server = ThreadingHTTPServer(
        ("127.0.0.1", 0), partial(StaticHandler, directory=str(ROOT / "static"))
    )
    worker = Thread(target=server.serve_forever, daemon=True)
    worker.start()
    base = f"http://127.0.0.1:{server.server_port}"
    results = []
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel="msedge", headless=True)
            try:
                for width in (1280, 390, 320):
                    context = browser.new_context(viewport={"width": width, "height": 900})
                    calls, errors = [], []

                    def mock(route):
                        parsed = urlparse(route.request.url)
                        calls.append((parsed.path, route.request.method))
                        identifier = parse_qs(parsed.query).get("location", ["hanoi"])[0]
                        if parsed.path == "/api/diadiem":
                            data = {"DiaDiem": places, "MacDinh": "hanoi"}
                        elif parsed.path == "/api/capnhat":
                            data = {"DiaDiem": by_id[identifier], "DuLieu": {"US_AQI": 45}}
                        elif parsed.path == "/api/bando/khongkhi":
                            data = json.loads((ROOT / f"tests/fixtures/aqi-{identifier}.json").read_text(encoding="utf-8"))
                        elif parsed.path == "/api/chat/status":
                            data = {"state": "cold"}
                        else:
                            data = []
                        route.fulfill(json=data)

                    context.route("**/api/**", mock)
                    context.route("https://**/*", lambda route: route.abort())
                    page = context.new_page()
                    page.on("pageerror", lambda error: errors.append(str(error)))
                    pending = []

                    def hold_history(route):
                        calls.append((urlparse(route.request.url).path, route.request.method))
                        pending.append(route)

                    page.route("**/api/dulieu/lichsu?**", hold_history)
                    with dashboard_refresh(page, "hanoi"):
                        with page.expect_request("**/api/dulieu/lichsu?**"):
                            page.goto(base, wait_until="domcontentloaded")
                        # Receiving current readings does not finish a pending refresh.
                        expect(page.locator("#aqiValue")).to_have_text("45")
                        expect(page.locator("#mainContent")).to_have_attribute("aria-busy", "true")
                        expect(page.locator("#refreshDashboard")).to_be_disabled()
                        assert len(pending) == 1
                        pending.pop().fulfill(json=[])
                    page.unroute("**/api/dulieu/lichsu?**", hold_history)
                    with dashboard_refresh(page, "tphcm"):
                        page.locator("#locationSelect").select_option("tphcm")
                    nav = page.get_by_role("navigation", name="Điều hướng nhanh", exact=True)
                    for name, view in (("Không khí", "air"), ("Bản đồ", "environmentMap"), ("Báo cáo", "reports")):
                        nav.get_by_role("link", name=name, exact=True).click()
                        expect(page.locator("body")).to_have_attribute("data-dashboard-view", view)
                        expect(page.locator(f"#{view}")).to_be_visible()
                        expect(page.locator(f'.sidebar-link[href="#{view}"]')).to_have_attribute("aria-current", "page")
                        expect(nav.locator(f'[href="#{view}"]')).to_have_attribute("aria-current", "page")
                        expect(page.locator("#mainContent")).to_be_focused()
                        expect(page.locator("#locationSelect")).to_have_value("tphcm")
                    chat_button = nav.get_by_role("button", name="Xanh Non", exact=True)
                    chat_button.click()
                    expect(page.locator("#chat")).to_be_visible()
                    expect(page.locator("#chatInput")).to_be_focused()
                    expect(chat_button).to_have_attribute("aria-expanded", "true")
                    page.locator("#chatInput").press("Escape")
                    expect(page.locator("#chat")).to_be_hidden()
                    expect(chat_button).to_be_focused()
                    expect(chat_button).to_have_attribute("aria-expanded", "false")
                    expect(page.locator("body")).to_have_attribute("data-dashboard-view", "reports")
                    page.go_back()
                    expect(page.locator("body")).to_have_attribute("data-dashboard-view", "environmentMap")
                    page.go_forward()
                    expect(page.locator("body")).to_have_attribute("data-dashboard-view", "reports")
                    air_link = nav.get_by_role("link", name="Không khí", exact=True)
                    air_link.focus()
                    air_link.press("Enter")
                    expect(page.locator("body")).to_have_attribute("data-dashboard-view", "air")
                    expect(page.locator("#mainContent")).to_be_focused()
                    with dashboard_refresh(page, "tphcm"):
                        page.reload(wait_until="domcontentloaded")
                    expect(page.locator("body")).to_have_attribute("data-dashboard-view", "air")
                    expect(page.locator("#locationSelect")).to_have_value("tphcm")
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                    for control in nav.locator("a, button").all():
                        box = control.bounding_box()
                        assert box and box["height"] >= 44, box
                        assert box["x"] >= 0 and box["x"] + box["width"] <= width + 1, box
                    page.emulate_media(media="print")
                    expect(nav).to_be_hidden()
                    page.emulate_media(media="screen")
                    expect(nav).to_be_visible()
                    assert not errors, errors
                    assert all(method == "GET" for _, method in calls), calls
                    results.append({"width": width, "routes": 3, "chat": True,
                                    "pending_refresh": True,
                                    "location_preserved": True, "keyboard": True,
                                    "history_reload": True, "print": True, "no_overflow": True})
                    context.close()
            finally:
                browser.close()
    finally:
        server.shutdown()
        server.server_close()
        worker.join(timeout=2)
    report = {"api": "mock", "results": results}
    (OUTPUT / "shortcuts-check.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    run()
