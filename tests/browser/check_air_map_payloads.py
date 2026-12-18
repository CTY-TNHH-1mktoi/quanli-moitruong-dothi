"""Reject broken AQI grids without replacing the last usable map layer."""

from copy import deepcopy
import json

from playwright.sync_api import expect, sync_playwright

from common import FIXTURES, OUTPUT
from offline import mock_dashboard, static_dashboard


def profile(page):
    return page.locator(".air-quality-canvas").evaluate("""canvas => {
      const bytes = canvas.getContext('2d').getImageData(0, 0, canvas.width, canvas.height).data;
      let painted = 0, checksum = 0;
      for (let i = 0; i < bytes.length; i += 4) {
        if (bytes[i + 3]) painted++;
        checksum += bytes[i] + bytes[i + 1] * 3 + bytes[i + 2] * 7 + bytes[i + 3];
      }
      return {painted, checksum};
    }""")


def run():
    good = json.loads((FIXTURES / "aqi-hanoi.json").read_text(encoding="utf-8"))
    invalid = []
    for field, values in {
        "BuocLuoiDo": (0, -1, "0.4", None, float("inf")),
        "SoDiem": (-1, True, "140", 139),
        "ViDo": ([], [20], [21, 20], [20, 20], [None, 21], [True, 21], [91, 92]),
        "KinhDo": ([], [105], [106, 105], [105, 105], ["105", 106], [181, 182]),
        "AQI": (None, [], [[0]], [None]),
        "Nguon": (None, "", {}), "DoPhanGiaiMoHinhKm": (0, "45", False),
        "CanhBao": ([], {}),
    }.items():
        for value in values:
            payload = deepcopy(good)
            payload[field] = value
            invalid.append(payload)
    for value in (-1, True, "0", float("inf")):
        payload = deepcopy(good)
        payload["AQI"][0][0] = value
        invalid.append(payload)
    invalid += [None, [], {}, {**good, "ViDo": [value + .1 * index for index, value in enumerate(good["ViDo"])]}]
    results = []
    with static_dashboard() as base, sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge", headless=True)
        try:
            for width in (1280, 390, 320):
                context = browser.new_context(viewport={"width": width, "height": 900})
                calls = mock_dashboard(context)
                page = context.new_page()
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                payload = invalid[0]
                raw_body = None

                def air_grid(route):
                    calls.append(("/api/bando/khongkhi", route.request.method))
                    route.fulfill(body=raw_body if raw_body is not None else json.dumps(payload).replace("Infinity", "1e309"),
                                  content_type="application/json")

                page.route("**/api/bando/khongkhi?**", air_grid)
                page.goto(base + "#environmentMap", wait_until="domcontentloaded")
                status = page.locator("#mapAirStatus")
                retry = page.locator("#mapAirRetry")
                expect(retry).to_be_visible()
                expect(status).to_contain_text("không đúng định dạng")
                expect(status).not_to_contain_text("đã tải trước đó")
                assert profile(page)["painted"] == 0
                payload = good
                retry.click()
                expect(status).to_contain_text("Nguồn lúc")
                expect(retry).to_be_hidden()
                original = profile(page)
                assert original["painted"] > 1000, original
                for index, payload in enumerate(invalid):
                    with page.expect_response("**/api/bando/khongkhi?**") as response:
                        page.locator('[data-section-shortcut][href="#environmentMap"]').click()
                    assert response.value.text() == json.dumps(payload).replace("Infinity", "1e309"), index
                    expect(retry).to_be_visible()
                    expect(status).to_contain_text("không đúng định dạng")
                    expect(status).to_contain_text("đã tải trước đó")
                    assert profile(page) == original
                    assert not errors, errors

                raw_body = "{broken-json"
                with page.expect_response("**/api/bando/khongkhi?**") as response:
                    retry.click()
                assert response.value.text() == raw_body
                expect(status).to_contain_text("không đúng định dạng")
                expect(retry).to_be_visible()
                assert profile(page) == original
                raw_body = None
                payload = {**good, "DiaDiem": {**good["DiaDiem"], "MaDiaDiem": "tphcm"}}
                with page.expect_response("**/api/bando/khongkhi?**") as response:
                    retry.click()
                assert response.value.json()["DiaDiem"]["MaDiaDiem"] == "tphcm"
                expect(status).to_contain_text("không đúng địa điểm")
                assert profile(page) == original

                # Missing cells remain transparent, while a real zero remains a reading.
                payload = deepcopy(good)
                payload["AQI"] = [[None if column < 7 else 0 for column in range(len(good["KinhDo"]))]
                                  for _ in good["ViDo"]]
                payload["SoDiem"] = sum(value is not None for row in payload["AQI"] for value in row)
                payload["CanhBao"] = "Dữ liệu thiếu giả lập."
                payload["ThoiGianNguonDau"] = None
                payload["ThoiGianNguonCuoi"] = "not-a-date"
                retry.click()
                expect(status).to_contain_text("Dữ liệu thiếu giả lập")
                expect(status).to_contain_text("chưa rõ thời gian")
                assert "Invalid Date" not in status.inner_text()
                partial = profile(page)
                assert 0 < partial["painted"] < original["painted"], (partial, original)
                # An impossible date must not be normalized into a different source day.
                for stamp in ("2026-02-29T00:00:00Z", "2026-12-06T24:00:00Z"):
                    payload["ThoiGianNguonDau"] = payload["ThoiGianNguonCuoi"] = stamp
                    retry.click()
                    expect(status).to_contain_text("Nguồn lúc chưa rõ thời gian")
                    assert profile(page) == partial
                page.screenshot(path=str(OUTPUT / f"air-map-payloads-{width}.png"), full_page=True)

                payload = {**good, "ViDo": [], "KinhDo": [], "AQI": [], "SoDiem": 0}
                retry.click()
                expect(status).to_contain_text("Chưa có dữ liệu AQI phủ vùng đang xem")
                expect(retry).to_be_hidden()
                assert profile(page)["painted"] == 0
                payload = invalid[0]
                page.locator('[data-section-shortcut][href="#environmentMap"]').click()
                expect(retry).to_be_visible()
                expect(status).to_contain_text("không đúng định dạng")
                expect(status).not_to_contain_text("đã tải trước đó")
                assert profile(page)["painted"] == 0
                payload = good
                retry.click()
                expect(status).to_contain_text("Nguồn lúc")
                expect(retry).to_be_hidden()
                assert profile(page) == original

                # An open estimate must follow accepted grid data at the same point.
                payload = {**good, "AQI": [[0 for _ in row] for row in good["AQI"]],
                           "CanhBao": "Dữ liệu thiếu giả lập."}
                page.locator('[data-section-shortcut][href="#environmentMap"]').click()
                expect(status).to_contain_text("Dữ liệu thiếu giả lập")
                map_region = page.locator("#locationMap")
                box = map_region.bounding_box()
                assert box is not None
                map_region.click(position={"x": box["width"] / 2, "y": box["height"] / 2 + 50})
                popup = map_region.locator(".leaflet-popup-content")
                expect(popup).to_contain_text("US AQI ước tính: 0")
                payload = invalid[0]
                retry.click()
                expect(status).to_contain_text("không đúng định dạng")
                expect(popup).to_contain_text("US AQI ước tính: 0")
                stamp = "2026-12-06T10:05:00"
                payload = {**good, "AQI": [[81 for _ in row] for row in good["AQI"]],
                           "ThoiGianNguonDau": stamp, "ThoiGianNguonCuoi": stamp,
                           "CanhBao": "Dữ liệu cập nhật giả lập."}
                retry.click()
                expect(status).to_contain_text("Dữ liệu cập nhật giả lập")
                expect(popup).to_contain_text("US AQI ước tính: 81")
                expect(popup).to_contain_text("10:05")
                payload = {**good, "ViDo": [], "KinhDo": [], "AQI": [], "SoDiem": 0}
                retry.click()
                expect(status).to_contain_text("Chưa có dữ liệu AQI phủ vùng đang xem")
                expect(popup).to_contain_text("Chưa có dữ liệu AQI tại đây")
                assert not errors, errors
                assert all(method == "GET" for _, method in calls), calls
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                results.append({"width": width, "invalid_grids": len(invalid),
                                "previous_layer_preserved": True, "retry_recovers": True,
                                "broken_json_and_wrong_place": True, "null_cells_and_zero": True, "empty_coverage": True,
                                "open_popup_matches_grid": True,
                                "no_page_errors": True})
                context.close()
        finally:
            browser.close()
    report = {"api": "mock", "results": results}
    (OUTPUT / "air-map-payloads-check.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report))


if __name__ == "__main__":
    run()
