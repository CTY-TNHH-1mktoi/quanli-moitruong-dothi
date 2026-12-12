"""Report dates stay in Vietnam time even when the browser is elsewhere."""

from copy import deepcopy
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
from threading import Thread
from urllib.parse import urlparse

from playwright.sync_api import expect, sync_playwright

from common import OUTPUT, ROOT


class StaticHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def run():
    places = json.loads((ROOT / "locations.json").read_text(encoding="utf-8"))
    place = next(item for item in places if item["MaDiaDiem"] == "hanoi")
    report = {
        "MaBaoCao": 1, "DiaDiem": place, "SoNgay": 7,
        "TuNgay": "2026-12-05T17:00:00Z", "DenNgay": "2026-12-06T09:30:00",
        "ThoiGianTao": "2026-12-06T02:30:00Z",
        "TongQuan": {"SoBanGhi": 1, "SoCanhBao": 0, "SoCanhBaoCao": 0, "SoNguon": 1,
                     "MucUuTien": "Theo dõi", "TomTat": "Một bản ghi kiểm thử.",
                     "TyLeBanGhiCoCanhBao": 0, "ThoiGianDau": "2026-12-06T02:00:00Z",
                     "ThoiGianCuoi": "2026-12-06T02:00:00Z"},
        "ChiSo": [], "QuyHoach": [], "XuLySuCo": [], "CanhBaoTheoLoai": [],
        "CanhBao": [], "GhiChu": [], "Nguon": [],
        "XuHuong": [{"ThoiGian": "2026-12-06", "SoBanGhiPM25": 1,
                     "SoBanGhi": 1, "TrungBinhPM25": 20, "CaoNhatPM25": 20}],
        "DuLieu": [{"Manguon": 1, "TenNguon": "Nguồn kiểm thử", "ThoiGian": "2026-12-06T02:00:00Z",
                    "PM25": 20, "PM10": 30, "NhietDo": -3, "DoAm": 60, "TiengOn": None}],
    }
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(StaticHandler, directory=str(ROOT / "static")))
    Thread(target=server.serve_forever, daemon=True).start()
    results = []
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel="msedge", headless=True)
            try:
                for zone in ("UTC", "America/Los_Angeles", "Asia/Ho_Chi_Minh"):
                    context = browser.new_context(timezone_id=zone, accept_downloads=True)
                    saved = deepcopy(report)
                    errors = []
                    def mock(route):
                        path = urlparse(route.request.url).path
                        assert route.request.method == "GET", "This check must not write reports"
                        if path == "/api/diadiem":
                            data = {"DiaDiem": places, "MacDinh": "hanoi"}
                        elif path == "/api/capnhat":
                            data = {"DiaDiem": place, "DuLieu": {"US_AQI": 45}}
                        elif path == "/api/chat/status":
                            data = {"state": "cold"}
                        elif path == "/api/bando/khongkhi":
                            data = json.loads((ROOT / "tests/fixtures/aqi-hanoi.json").read_text(encoding="utf-8"))
                        elif path == "/api/baocao":
                            data = [{**saved, "SoBanGhi": 1, "SoCanhBao": 0}]
                        elif path == "/api/baocao/1":
                            data = saved
                        else:
                            data = []
                        route.fulfill(json=data)
                    context.route("**/api/**", mock)
                    context.route("https://**/*", lambda route: route.abort())
                    page = context.new_page()
                    page.on("pageerror", lambda error: errors.append(str(error)))
                    page.goto(f"http://127.0.0.1:{server.server_port}/#reports", wait_until="domcontentloaded")
                    expect(page.locator("#reportMeta")).to_have_text(re.compile(
                        r"^00:00.*06/12/2026.*09:30.*06/12/2026.*Tạo lúc 09:30.*06/12/2026$"))
                    expect(page.locator("#reportHistory")).to_contain_text("09:30")
                    expect(page.locator("#reportTrend tr td").first).to_have_text("6/12/2026")
                    with page.expect_download() as download:
                        page.locator("#reportCsv").click()
                    csv = Path(download.value.path()).read_text(encoding="utf-8-sig")
                    assert "2026-12-06T02:00:00Z" in csv, "Export must preserve the source timestamp"
                    invalid = ("not-a-date", "2026-02-29T09:30:00", "2026-12-06T24:00:00Z",
                               "12/06/2026", 1760000000000, True)
                    for stamp in invalid:
                        saved["ThoiGianTao"] = stamp
                        saved["XuHuong"][0]["ThoiGian"] = "2026-02-30"
                        page.reload(wait_until="domcontentloaded")
                        expect(page.locator("#reportMeta")).to_contain_text("Tạo lúc —")
                        expect(page.locator("#reportTrend tr td").first).to_have_text("—")
                    assert not errors, errors
                    results.append({"timezone": zone, "dates": True, "source_csv_unchanged": True,
                                    "invalid_date_placeholder": True, "invalid_dates": len(invalid)})
                    context.close()
            finally:
                browser.close()
    finally:
        server.shutdown()
        server.server_close()
    (OUTPUT / "report-times-check.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(json.dumps(results))


if __name__ == "__main__":
    run()
