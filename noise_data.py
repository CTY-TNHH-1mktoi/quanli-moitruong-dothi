"""Share one cached country dump, then calculate noise for each reference place."""
import json
from datetime import timezone
from fractions import Fraction
import logging
import lzma
import math
from pathlib import Path
from stat import S_ISREG
from threading import Lock
import time
import zipfile
import zlib

import requests

from source_time import parse_source_time


URL = "https://data.noise-planet.org/dump/Vietnam.zip"


def noise_moment(value):
    """NoiseCapture clocks need an explicit offset; do not guess a timezone."""
    moment = parse_source_time(value)
    if moment is None or moment.tzinfo is None:
        return None
    try:
        return moment.astimezone(timezone.utc)
    except (ValueError, OverflowError):
        return None


def haversine_km(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(min(h, 1)))


def geometry_center(geometry):
    kind = geometry.get("type")
    if kind not in ("Point", "Polygon", "MultiPolygon"):
        raise ValueError("Kiểu hình học NoiseCapture không được hỗ trợ.")
    coordinates = geometry.get("coordinates") or []
    if kind == "Point":
        ring = [coordinates]
    elif kind == "MultiPolygon":
        ring = coordinates[0][0]
    else:
        ring = coordinates[0]
    if not isinstance(ring, list) or not ring:
        raise ValueError("NoiseCapture thiếu tọa độ.")
    for point in ring:
        if (not isinstance(point, list) or len(point) < 2
                or not all(isinstance(value, (int, float)) and not isinstance(value, bool)
                           and math.isfinite(value) for value in point[:2])
                or not (-180 <= point[0] <= 180 and -90 <= point[1] <= 90)):
            raise ValueError("Tọa độ NoiseCapture không hợp lệ.")
    if len(ring) > 1 and ring[0] == ring[-1]:
        ring = ring[:-1]
    return sum(point[1] for point in ring) / len(ring), sum(point[0] for point in ring) / len(ring)


def read_cells(archive):
    cells = []
    names = [name for name in archive.namelist() if name.lower().endswith(".areas.geojson")]
    if not names:
        raise ValueError("NoiseCapture thiếu tệp .areas.geojson.")
    for name in names:
        try:
            document = json.loads(archive.read(name))
        except (EOFError, RuntimeError, lzma.LZMAError, zlib.error) as exc:
            # ZIP read failures and excessive JSON nesting invalidate the archive.
            raise ValueError("Không đọc được nội dung GeoJSON của NoiseCapture.") from exc
        if not isinstance(document, dict) or not isinstance(document.get("features"), list):
            raise ValueError("NoiseCapture thiếu danh sách features hợp lệ.")
        for feature in document["features"]:
            if not isinstance(feature, dict):
                continue
            properties = feature.get("properties")
            geometry = feature.get("geometry")
            if not isinstance(properties, dict) or not isinstance(geometry, dict):
                continue
            value = properties.get("laeq", properties.get("LAeq"))
            weight = properties.get("measure_count", 1)
            if value is None or isinstance(value, bool) or isinstance(weight, bool):
                continue
            try:
                lat, lon = geometry_center(geometry)
                value = float(value)
                weight = float(weight)
                if not all(math.isfinite(item) for item in (lat, lon, value, weight)) or weight <= 0 or abs(value) > 200:
                    continue
            except (ValueError, TypeError, KeyError, IndexError, ZeroDivisionError, OverflowError):
                continue
            times = {key: value if noise_moment(value) is not None else None for key, value in
                     (("first", properties.get("first_measure_ISO_8601")),
                      ("last", properties.get("last_measure_ISO_8601")))}
            cells.append({"lat": lat, "lon": lon, "value": value, "weight": weight, "file": name,
                          **times})
    return cells


def aggregate_noise(cells, location, radius):
    lat = location.get("ViDoTiengOn", location["ViDo"])
    lon = location.get("KinhDoTiengOn", location["KinhDo"])
    selected = [cell for cell in cells
                if (not location.get("TepTiengOn") or cell["file"] == location["TepTiengOn"])
                and haversine_km(lat, lon, cell["lat"], cell["lon"]) <= radius]
    if not selected:
        return None
    # Normalize before multiplying energy; even finite counts can overflow a sum.
    weights = [Fraction(cell["weight"]) for cell in selected]
    weight = sum(weights)
    energy = math.fsum(float(count / weight) * 10 ** (cell["value"] / 10)
                       for cell, count in zip(selected, weights))
    first = [cell["first"] for cell in selected if noise_moment(cell["first"]) is not None]
    last = [cell["last"] for cell in selected if noise_moment(cell["last"]) is not None]
    return {"TiengOn": round(10 * math.log10(energy), 2),
            "SoO": len(selected), "SoLanDo": int(weight), "BanKinhKm": radius,
            "DoDauTien": min(first, key=noise_moment) if first else None,
            "DoGanNhat": max(last, key=noise_moment) if last else None,
            "KhuVuc": location["TenKhuVucTiengOn"],
            "Nguon": f"NoiseCapture tổng hợp quanh {location['TenKhuVucTiengOn']}; không phải đo trực tiếp theo thời gian thực"}


class NoiseData:
    def __init__(self):
        self.path = Path(__file__).resolve().parent / ".runtime" / "noise-vietnam.zip"
        self.lock = Lock()
        self.cells = None
        self.loaded_mtime = None
        self.last_attempt = None

    def _cache_mtime(self):
        try:
            metadata = self.path.stat()
        except (FileNotFoundError, NotADirectoryError):
            return None
        return metadata.st_mtime if S_ISREG(metadata.st_mode) else None

    def get(self, location, radius):
        with self.lock:
            try:
                mtime = self._cache_mtime()
                fresh = mtime is not None and 0 <= time.time() - mtime < 86400
                attempt_time = time.monotonic()
                can_retry = self.last_attempt is None or attempt_time - self.last_attempt >= 600
                if not fresh and can_retry:
                    self.last_attempt = attempt_time
                    try:
                        response = requests.get(URL, timeout=120)
                        response.raise_for_status()
                        import io
                        with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
                            read_cells(archive)  # Validate before replacing the last usable file.
                        self.path.parent.mkdir(parents=True, exist_ok=True)
                        temp = self.path.with_suffix(".tmp")
                        temp.write_bytes(response.content)
                        temp.replace(self.path)
                        mtime = self._cache_mtime()
                    except (requests.RequestException, zipfile.BadZipFile, ValueError, OSError):
                        logging.getLogger(__name__).exception("Không cập nhật được NoiseCapture; giữ dữ liệu hiện có")
                if mtime is not None and (self.cells is None or mtime != self.loaded_mtime):
                    with zipfile.ZipFile(self.path) as archive:
                        self.cells = read_cells(archive)
                    self.loaded_mtime = mtime
            except (zipfile.BadZipFile, ValueError, OSError):
                logging.getLogger(__name__).exception("Không đọc được NoiseCapture")
            cells = self.cells
        return aggregate_noise(cells, location, radius) if cells is not None else None
