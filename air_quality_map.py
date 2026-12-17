"""Regional model samples for a georeferenced AQI overlay, cached in SQL."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import json
import math
import logging
from pathlib import Path
from contextlib import closing
from threading import Lock

import requests
from flask import Blueprint, jsonify, request, current_app
import pyodbc

from location_catalog import get_location
from source_time import parse_source_time

AIR_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
VN_TIME = timezone(timedelta(hours=7))
MAX_POINTS = 196
# Vietnam and nearby model cells, including the northern land border and coast.
COVERAGE = (6.0, 99.2, 25.6, 114.4)  # south, west, north, east


class AirMapUnavailable(Exception):
    pass


def finite_value(value):
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return None
    try:
        value = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return value if math.isfinite(value) and value >= 0 else None


def make_grid(bounds):
    if len(bounds) != 4 or not all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in bounds):
        raise ValueError("Phạm vi bản đồ không hợp lệ.")
    south, west, north, east = bounds
    if not (-90 <= south < north <= 90 and -180 <= west < east <= 180):
        raise ValueError("Phạm vi bản đồ không hợp lệ.")
    south, west = max(south, COVERAGE[0]), max(west, COVERAGE[1])
    north, east = min(north, COVERAGE[2]), min(east, COVERAGE[3])
    if south >= north or west >= east:
        return [], [], .4
    # Preserve decimal grid lines and bounds when choosing the enclosing indices.
    south, west, north, east = (Decimal(str(bound)) for bound in (south, west, north, east))
    step = Decimal("0.4")
    while True:
        first_lat, last_lat = math.floor(south / step), math.ceil(north / step)
        first_lon, last_lon = math.floor(west / step), math.ceil(east / step)
        if (last_lat - first_lat + 1) * (last_lon - first_lon + 1) <= MAX_POINTS:
            break
        step *= 2
    return ([float(i * step) for i in range(first_lat, last_lat + 1)],
            [float(i * step) for i in range(first_lon, last_lon + 1)], float(step))


def point_key(lat, lon):
    return f"{lat:.6f}:{lon:.6f}"


def normalize_samples(points, payload, captured):
    items = payload if isinstance(payload, list) else [payload]
    if len(items) != len(points):
        raise AirMapUnavailable("Nguồn bản đồ trả thiếu điểm dữ liệu.")
    samples = []
    for index, ((lat, lon), item) in enumerate(zip(points, items)):
        if not isinstance(item, dict):
            raise AirMapUnavailable("Nguồn bản đồ trả vị trí dữ liệu không hợp lệ.")
        location_id = item.get("location_id", index)
        if type(location_id) is not int or location_id != index:
            raise AirMapUnavailable("Nguồn bản đồ trả vị trí dữ liệu không hợp lệ.")
        readings = item.get("current")
        if readings is None:
            readings = {}
        if not isinstance(readings, dict):
            raise AirMapUnavailable("Nguồn bản đồ trả chỉ số không hợp lệ.")
        timestamp = parse_source_time(readings.get("time"))
        source_time = timestamp.isoformat() if timestamp is not None else None
        samples.append({"MaViTri": point_key(lat, lon), "ViDo": lat, "KinhDo": lon,
                        "ThoiGianLay": captured.isoformat(), "ThoiGianNguon": source_time,
                        "US_AQI": finite_value(readings.get("us_aqi")),
                        "PM25": finite_value(readings.get("pm2_5")),
                        "Nguon": "Open-Meteo / CAMS Global", "ChiTietNguon": item})
    return samples


def valid_cached_sample(key, sample, hour, now):
    """Only reuse intact AQI samples for the requested cell and capture hour."""
    try:
        if not isinstance(sample, dict) or sample["MaViTri"] != key:
            return False
        if point_key(sample["ViDo"], sample["KinhDo"]) != key:
            return False
        captured = parse_source_time(sample["ThoiGianLay"])
        if captured is None:
            return False
        if captured.tzinfo is not None:
            captured = captured.astimezone(VN_TIME).replace(tzinfo=None)
        if not hour <= captured <= now:
            return False
        for field in ("US_AQI", "PM25"):
            value = sample[field]
            if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float))
                                      or not math.isfinite(value) or value < 0):
                return False
        # A cell without AQI must be retried, rather than blanked for the hour.
        if sample["US_AQI"] is None:
            return False
        if sample["ThoiGianNguon"] is not None and parse_source_time(sample["ThoiGianNguon"]) is None:
            return False
        json.dumps(sample, allow_nan=False)
    except (KeyError, TypeError, ValueError, OverflowError, RecursionError):
        return False
    return True


class AirMapRepository:
    def __init__(self, connection_factory):
        self.connection_factory = connection_factory
        self.ready = False
        self.lock = Lock()
        self.cache = {}

    def _ensure_schema(self):
        if self.ready:
            return
        with closing(self.connection_factory()) as conn, conn:
            conn.cursor().execute(Path(__file__).with_name("air_map_schema.sql").read_text(encoding="utf-8"))
            conn.commit()
        self.ready = True

    def get_samples(self, points):
        if not points:
            return {}, None
        keys = [point_key(*point) for point in points]
        with self.lock:
            now = datetime.now(VN_TIME).replace(tzinfo=None)
            hour = now.replace(minute=0, second=0, microsecond=0)
            self._ensure_schema()
            # Reuse this hour's samples across places, pans and server restarts.
            self.cache = {key: value for key, value in self.cache.items()
                          if valid_cached_sample(key, value, hour, now)}
            unknown = set(keys).difference(self.cache)
            if unknown:
                with closing(self.connection_factory()) as conn, conn:
                    cur = conn.cursor()
                    placeholders = ",".join("?" for _ in unknown)
                    cur.execute(f"""SELECT MaViTri, ChiTiet
                        FROM dbo.MauBanDoKhongKhi WHERE ThoiGianLay >= ? AND ThoiGianLay <= ?
                            AND US_AQI IS NOT NULL AND MaViTri IN ({placeholders})
                        ORDER BY MaViTri, ThoiGianLay DESC, MaMau DESC""", hour, now, *unknown)
                    # A corrupt newer row can hide a usable sample from the same hour.
                    for key, content in cur.fetchall():
                        if key not in unknown:
                            continue
                        try:
                            sample = json.loads(content)
                        except (ValueError, TypeError, RecursionError):
                            continue
                        if valid_cached_sample(key, sample, hour, now):
                            self.cache[key] = sample
                            unknown.remove(key)
            missing = [point for point in points if point_key(*point) not in self.cache]
            warning = None
            if missing:
                try:
                    response = requests.get(AIR_URL, params={
                        "latitude": ",".join(str(point[0]) for point in missing),
                        "longitude": ",".join(str(point[1]) for point in missing),
                        "current": "us_aqi,pm2_5", "timezone": "Asia/Ho_Chi_Minh",
                        "domains": "cams_global", "cell_selection": "nearest",
                    }, timeout=(5, 25))
                    response.raise_for_status()
                    samples = normalize_samples(missing, response.json(), now)
                    # Validate the whole batch, including source metadata, before opening a write transaction.
                    contents = [json.dumps(sample, ensure_ascii=False, allow_nan=False) for sample in samples]
                    if (not any(sample["US_AQI"] is not None for sample in samples)
                            and not any(self.cache.get(key, {}).get("US_AQI") is not None for key in keys)):
                        raise AirMapUnavailable("Nguồn bản đồ chưa có AQI hợp lệ.")
                except (requests.RequestException, ValueError, TypeError, OverflowError, RecursionError, AirMapUnavailable):
                    logging.getLogger(__name__).exception("Không tải đủ dữ liệu màu AQI")
                    samples = []
                    warning = "Chưa tải đủ dữ liệu chất lượng không khí; các vùng thiếu được để trống."
                    if not any(self.cache.get(key, {}).get("US_AQI") is not None for key in keys):
                        raise AirMapUnavailable("Chưa kết nối được nguồn dữ liệu chất lượng không khí. Hãy thử lại.")
                if samples:
                    with closing(self.connection_factory()) as conn, conn:
                        cur = conn.cursor()
                        for sample, content in zip(samples, contents):
                            cur.execute("""INSERT INTO dbo.MauBanDoKhongKhi
                                (MaViTri, ViDo, KinhDo, ThoiGianLay, ThoiGianNguon, US_AQI, PM25, ChiTiet)
                                VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                                sample["MaViTri"], sample["ViDo"], sample["KinhDo"], now,
                                sample["ThoiGianNguon"], sample["US_AQI"], sample["PM25"],
                                content)
                        conn.commit()
                    self.cache.update({sample["MaViTri"]: sample for sample in samples})
            if any(self.cache.get(key, {}).get("US_AQI") is None for key in keys):
                warning = "Chưa tải đủ dữ liệu chất lượng không khí; các vùng thiếu được để trống."
            return {key: self.cache.get(key) for key in keys}, warning

    def grid(self, bounds, location):
        lats, lons, step = make_grid(bounds)
        samples, warning = self.get_samples([(lat, lon) for lat in lats for lon in lons])
        matrix = lambda field: [[(samples.get(point_key(lat, lon)) or {}).get(field) for lon in lons] for lat in lats]
        values = [sample for sample in samples.values() if sample and sample["US_AQI"] is not None]
        times = [sample["ThoiGianNguon"] for sample in values if sample["ThoiGianNguon"]]

        def time_key(timestamp):
            parsed = datetime.fromisoformat(timestamp)
            # Open-Meteo times without an offset use the requested Vietnam zone.
            return parsed.replace(tzinfo=VN_TIME) if parsed.tzinfo is None else parsed

        return {"DiaDiem": location, "ViDo": lats, "KinhDo": lons, "AQI": matrix("US_AQI"),
                "PM25": matrix("PM25"), "BuocLuoiDo": step, "SoDiem": len(values),
                "ThoiGianNguonDau": min(times, key=time_key) if times else None,
                "ThoiGianNguonCuoi": max(times, key=time_key) if times else None,
                "Nguon": "Open-Meteo / CAMS Global", "DoPhanGiaiMoHinhKm": 45,
                "CanhBao": warning,
                "PhamVi": [lats[0], lons[0], lats[-1], lons[-1]] if lats and lons else None}


def create_air_map_blueprint(connection_factory):
    blueprint = Blueprint("air_map", __name__)
    repository = AirMapRepository(connection_factory)

    @blueprint.route("/api/bando/khongkhi")
    def air_grid():
        location = get_location(request.args.get("location"))
        names = ("south", "west", "north", "east")
        if any(name in request.args for name in names):
            try:
                bounds = tuple(float(request.args[name]) for name in names)
            except (KeyError, TypeError, ValueError):
                raise ValueError("Phạm vi bản đồ không hợp lệ.")
        else:
            bounds = (location["ViDo"] - 1.6, location["KinhDo"] - 2.4,
                      location["ViDo"] + 1.6, location["KinhDo"] + 2.4)
        return jsonify(repository.grid(bounds, location))

    @blueprint.errorhandler(AirMapUnavailable)
    def source_error(exc):
        return jsonify({"loi": str(exc)}), 502

    @blueprint.errorhandler(ValueError)
    def invalid_request(exc):
        return jsonify({"loi": str(exc)}), 400

    @blueprint.errorhandler(pyodbc.Error)
    def storage_error(exc):
        current_app.logger.exception("Không đọc/lưu được dữ liệu bản đồ")
        return jsonify({"loi": "Chưa đọc hoặc lưu được dữ liệu bản đồ trong SQL Server."}), 503

    return blueprint
