"""Serve only static files on a free port and replace all dashboard API calls."""

from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from threading import Thread
from urllib.parse import parse_qs, urlparse

from common import ROOT


class StaticHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@contextmanager
def static_dashboard(handler=StaticHandler):
    server = ThreadingHTTPServer(
        ("127.0.0.1", 0), partial(handler, directory=str(ROOT / "static"))
    )
    worker = Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        server.server_close()
        worker.join(timeout=2)


def _mock_payload(url, places, by_id, history=None):
    parsed = urlparse(url)
    identifier = parse_qs(parsed.query).get("location", ["hanoi"])[0]
    if parsed.path == "/api/diadiem":
        return {"DiaDiem": places, "MacDinh": "hanoi"}
    if parsed.path == "/api/capnhat":
        return {"DiaDiem": by_id[identifier], "DuLieu": {"US_AQI": 45}}
    if parsed.path == "/api/dulieu/lichsu":
        return history if history is not None else []
    if parsed.path == "/api/bando/khongkhi":
        return json.loads((ROOT / f"tests/fixtures/aqi-{identifier}.json").read_text(encoding="utf-8"))
    if parsed.path == "/api/chat/status":
        return {"state": "cold"}
    return []


@contextmanager
def mock_dashboard_server():
    """Serve mock GETs from the start of native popup navigation as well."""
    places = json.loads((ROOT / "locations.json").read_text(encoding="utf-8"))
    by_id = {place["MaDiaDiem"]: place for place in places}
    calls = []

    class DashboardHandler(StaticHandler):
        def do_GET(self):
            path = urlparse(self.path).path
            if not path.startswith("/api/"):
                return super().do_GET()
            calls.append((path, "GET"))
            body = json.dumps(_mock_payload(self.path, places, by_id)).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            calls.append((urlparse(self.path).path, "POST"))
            self.send_error(405, "This fixture must not save data")

    with static_dashboard(DashboardHandler) as base:
        yield base, calls


def mock_dashboard(context, history=None):
    places = json.loads((ROOT / "locations.json").read_text(encoding="utf-8"))
    by_id = {place["MaDiaDiem"]: place for place in places}
    calls = []

    def mock(route):
        parsed = urlparse(route.request.url)
        calls.append((parsed.path, route.request.method))
        route.fulfill(json=_mock_payload(route.request.url, places, by_id, history))

    context.route("**/api/**", mock)
    context.route("https://**/*", lambda route: route.abort())
    return calls
