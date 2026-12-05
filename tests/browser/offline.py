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
def static_dashboard():
    server = ThreadingHTTPServer(
        ("127.0.0.1", 0), partial(StaticHandler, directory=str(ROOT / "static"))
    )
    worker = Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        server.server_close()
        worker.join(timeout=2)


def mock_dashboard(context, history=None):
    places = json.loads((ROOT / "locations.json").read_text(encoding="utf-8"))
    by_id = {place["MaDiaDiem"]: place for place in places}
    calls = []

    def mock(route):
        parsed = urlparse(route.request.url)
        calls.append((parsed.path, route.request.method))
        identifier = parse_qs(parsed.query).get("location", ["hanoi"])[0]
        if parsed.path == "/api/diadiem":
            data = {"DiaDiem": places, "MacDinh": "hanoi"}
        elif parsed.path == "/api/capnhat":
            data = {"DiaDiem": by_id[identifier], "DuLieu": {"US_AQI": 45}}
        elif parsed.path == "/api/dulieu/lichsu":
            data = history if history is not None else []
        elif parsed.path == "/api/bando/khongkhi":
            data = json.loads((ROOT / f"tests/fixtures/aqi-{identifier}.json").read_text(encoding="utf-8"))
        elif parsed.path == "/api/chat/status":
            data = {"state": "cold"}
        else:
            data = []
        route.fulfill(json=data)

    context.route("**/api/**", mock)
    context.route("https://**/*", lambda route: route.abort())
    return calls
