"""
app.py - Backend giám sát môi trường theo địa điểm tại Việt Nam

Nhiệm vụ:
1. Nhận yêu cầu từ HTML/JS
2. Gọi API môi trường (Open-Meteo)
3. Làm việc với SQL Server (database GiamsatMT)
4. Trả dữ liệu JSON về cho HTML/JS

Cài thư viện:
    pip install -r requirements.txt

Chạy:
    python app.py   ->  mở http://localhost:5000
"""
import io
import json
import math
import os
import sqlite3
import time
import zipfile
from contextlib import closing
from datetime import datetime
from decimal import Decimal
from threading import Lock

import pyodbc
import requests
from flask import Flask, Response, jsonify, request
from flask_cors import CORS

from environment_predictor import predict_environment
from environment_reports import create_report_blueprint
from air_quality_map import create_air_map_blueprint
from location_catalog import DEFAULT_LOCATION, LOCATIONS, LocationStore, get_location
from noise_data import NoiseData, aggregate_noise, read_cells
from source_time import parse_source_time
from chatbot import ChatbotBusy, generate_reply, runtime_status, stream_reply, validate_chat, warm_up_chatbot
from chatbot import needs_environment_data, needs_air_data, requested_air_fields, ACTIVE_RELEASE
from chat_air_data import (AirDataUnavailable, VN_TIME, current_air, get_air_data,
                           is_current_source_time, number as air_number, source_moment)
from chat_feedback import (FeedbackStore, create_feedback_blueprint, is_helpful_message,
                           record_helpful_message, feedback_events)
from chat_learning import ConversationLearner

# ---------------------------------------------------------------------------
# CẤU HÌNH (có thể đặt bằng biến môi trường, không cần sửa code)
# ---------------------------------------------------------------------------
# SQL Server chạy trên chính laptop. Xem tên server trong SSMS khi đăng nhập:
#   "localhost"  hoặc  ".\SQLEXPRESS"  hoặc  "TENMAY\SQLEXPRESS"
DB_SERVER = os.getenv("DB_SERVER", r"LAPTOP-2HSL339M")
DB_NAME = os.getenv("DB_NAME", "GiamsatMT")
DB_USER = os.getenv("DB_USER", "")          # để trống = dùng Windows Authentication
DB_PASSWORD = os.getenv("DB_PASSWORD", "")
DB_DRIVER = os.getenv("DB_DRIVER", "ODBC Driver 17 for SQL Server")
DB_CONNECT_TIMEOUT = max(1, int(os.getenv("DB_CONNECT_TIMEOUT", "5")))

WEATHER_URL = "https://api.open-meteo.com/v1/forecast"
AIR_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
API_REFRESH_SECONDS = 600
# NguonDL uses DECIMAL(6,2) for dust and DECIMAL(5,2) for temperature.
# At these magnitudes, rounding to two places overflows the SQL column.
SOURCE_DECIMAL_OVERFLOW = {
    "pm2_5": Decimal("9999.995"),
    "pm10": Decimal("9999.995"),
    "temperature_2m": Decimal("999.995"),
}

last_api_time = 0
last_result = None
environment_cache = {}
environment_locks = {}
cache_lock = Lock()
noise_data = NoiseData()

# Tiếng ồn: chỉ tổng hợp ô NoiseCapture gần địa điểm đang chọn.
NOISE_RADIUS_KM = float(os.getenv("NOISE_RADIUS_KM", "2"))  # bán kính lấy dữ liệu quanh tâm

# Phục vụ index.html / script.js / style.css trong thư mục static/
# (không để static_folder="." vì sẽ lộ cả app.py ra trình duyệt)
app = Flask(__name__, static_folder="static", static_url_path="")
CORS(app)


# ---------------------------------------------------------------------------
# SQL SERVER
# ---------------------------------------------------------------------------
def get_conn():
    parts = [
        f"DRIVER={{{DB_DRIVER}}}",
        f"SERVER={DB_SERVER}",
        f"DATABASE={DB_NAME}",
        "TrustServerCertificate=yes",
    ]
    if DB_USER:
        parts += [f"UID={DB_USER}", f"PWD={DB_PASSWORD}"]
    else:
        parts.append("Trusted_Connection=yes")
    return pyodbc.connect(";".join(parts), timeout=DB_CONNECT_TIMEOUT)


def rows_to_dicts(cursor):
    cols = [c[0] for c in cursor.description]
    out = []
    for row in cursor.fetchall():
        item = {}
        for col, val in zip(cols, row):
            if isinstance(val, Decimal):
                val = float(val)
            elif isinstance(val, datetime):
                val = val.isoformat()
            item[col] = val
        out.append(item)
    return out


def query(sql, params=()):
    with closing(get_conn()) as conn, conn:
        cur = conn.cursor()
        cur.execute(sql, params)
        return rows_to_dicts(cur)


location_store = LocationStore(lambda: get_conn())
app.register_blueprint(create_report_blueprint(lambda: get_conn(), rows_to_dicts, location_store.ensure_schema))
app.register_blueprint(create_air_map_blueprint(lambda: get_conn()))
feedback_store = FeedbackStore()
conversation_learner = ConversationLearner()
app.register_blueprint(create_feedback_blueprint(
    feedback_store, lambda: ACTIVE_RELEASE.get("name", "XanhNon-base")))


@app.errorhandler(ValueError)
def invalid_request(exc):
    return jsonify({"loi": str(exc)}), 400


@app.errorhandler(pyodbc.Error)
def database_error(exc):
    app.logger.exception("Không đọc hoặc lưu được dữ liệu địa điểm")
    return jsonify({"loi": "Không đọc hoặc lưu được dữ liệu trong SQL Server. Hãy thử lại."}), 503


@app.route("/api/diadiem")
def locations():
    location_store.ensure_schema()
    return jsonify({"MacDinh": DEFAULT_LOCATION, "DiaDiem": LOCATIONS})


@app.get("/api/health")
def health():
    """Check Flask and SQL without collecting or writing monitoring data."""
    try:
        with closing(get_conn()) as conn:
            conn.timeout = DB_CONNECT_TIMEOUT
            row = conn.cursor().execute("SELECT 1").fetchone()
            if not row or row[0] != 1:
                return jsonify({"Flask": "ok", "Database": "unavailable"}), 503
    except pyodbc.Error:
        return jsonify({"Flask": "ok", "Database": "unavailable"}), 503
    return jsonify({"Flask": "ok", "Database": "ok"})


# ---------------------------------------------------------------------------
# TIẾNG ỒN (Noise-Planet / NoiseCapture)
# ---------------------------------------------------------------------------
def compute_noise(zip_bytes, location=None):
    """Tổng hợp LAeq theo năng lượng, chỉ dùng ô thuộc địa điểm được chọn."""
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as archive:
        return aggregate_noise(read_cells(archive), location or get_location(), NOISE_RADIUS_KM)


def get_noise(location=None):
    """Dùng chung bộ dữ liệu đã tải, lọc riêng cho từng địa điểm."""
    return noise_data.get(location or get_location(), NOISE_RADIUS_KM)


# ---------------------------------------------------------------------------
# GỌI API MÔI TRƯỜNG
# ---------------------------------------------------------------------------
class EnvironmentSourceError(Exception):
    """The upstream response cannot be used as monitoring data."""


def environment_current(response, fields):
    try:
        payload = response.json()
    except (ValueError, RecursionError) as exc:
        raise EnvironmentSourceError("Nguồn môi trường không trả JSON hợp lệ.") from exc
    if not isinstance(payload, dict) or not isinstance(payload.get("current"), dict):
        raise EnvironmentSourceError("Nguồn môi trường thiếu đối tượng current.")
    current = payload["current"]
    for field in fields:
        value = current.get(field)
        if value is None:
            continue
        try:
            valid = not isinstance(value, bool) and isinstance(value, (int, float)) and math.isfinite(value)
        except OverflowError:
            valid = False
        if not valid or (field != "temperature_2m" and value < 0):
            raise EnvironmentSourceError("Nguồn môi trường trả chỉ số không hợp lệ.")
        if field == "relative_humidity_2m" and value > 100:
            raise EnvironmentSourceError("Nguồn môi trường trả độ ẩm ngoài phạm vi 0–100%.")
        limit = SOURCE_DECIMAL_OVERFLOW.get(field)
        if limit is not None and Decimal(str(value)).copy_abs() >= limit:
            raise EnvironmentSourceError("Nguồn môi trường trả chỉ số vượt phạm vi lưu trữ.")
    timestamp = current.get("time")
    if parse_source_time(timestamp) is None:
        timestamp = None
    # Keep valid offsets verbatim; a missing source time is never the refresh time.
    return {**current, "time": timestamp}


def fetch_environment(location=None):
    location = location or get_location()
    weather = requests.get(
        WEATHER_URL,
        params={
            "latitude": location["ViDo"],
            "longitude": location["KinhDo"],
            "timezone": "Asia/Ho_Chi_Minh",
            "current": "temperature_2m,relative_humidity_2m",
        },
        timeout=15,
    )
    weather.raise_for_status()
    w = environment_current(weather, ("temperature_2m", "relative_humidity_2m"))
    air = requests.get(
        AIR_URL,
        params={
            "latitude": location["ViDo"],
            "longitude": location["KinhDo"],
            "timezone": "Asia/Ho_Chi_Minh",
            "current": "pm2_5,pm10,carbon_monoxide,nitrogen_dioxide,"
                       "sulphur_dioxide,ozone,us_aqi",
        },
        timeout=15,
    )
    air.raise_for_status()
    a = environment_current(air, ("pm2_5", "pm10", "carbon_monoxide", "nitrogen_dioxide",
                                  "sulphur_dioxide", "ozone", "us_aqi"))
    noise = get_noise(location)
    return {
        "NhietDo": w.get("temperature_2m"),
        "DoAm": w.get("relative_humidity_2m"),
        "PM25": a.get("pm2_5"),
        "PM10": a.get("pm10"),
        "CO": a.get("carbon_monoxide"),
        "NO2": a.get("nitrogen_dioxide"),
        "SO2": a.get("sulphur_dioxide"),
        "O3": a.get("ozone"),
        "US_AQI": a.get("us_aqi"),
        "TiengOn": noise["TiengOn"] if noise else None,  # Open-Meteo không có tiếng ồn -> lấy từ Noise-Planet
        "TiengOn_ChiTiet": noise,  # metadata được lưu trong NguonDL.ChiTiet
        "ThoiGianNguonThoiTiet": w.get("time"),
        "ThoiGianNguonKhongKhi": a.get("time"),
    }


# ---------------------------------------------------------------------------
# LOGIC CẢNH BÁO & PHÂN TÍCH (theo ngưỡng)
# ---------------------------------------------------------------------------
def build_alerts(d):
    """Trả về danh sách (LoaiCanhBao, MucDo, NoiDung)."""
    alerts = []

    def check(value, name, unit, mid, high):
        if value is None:
            return
        if value >= high:
            alerts.append((name, "Cao", f"{name} = {value} {unit}, vượt ngưỡng nguy hiểm ({high})"))
        elif value >= mid:
            alerts.append((name, "Trung bình", f"{name} = {value} {unit}, vượt ngưỡng lưu ý ({mid})"))

    check(d["PM25"], "PM2.5", "µg/m³", 35.5, 55.5)
    check(d["PM10"], "PM10", "µg/m³", 100, 154)
    check(d["NhietDo"], "Nhiệt độ", "°C", 35, 38)
    check(d["DoAm"], "Độ ẩm", "%", 85, 95)
    if d["TiengOn"] is not None:
        check(d["TiengOn"], "Tiếng ồn", "dB", 70, 85)
    return alerts


def build_analysis(d):
    """Trả về (KetQua, NhanXet, KhuyenNghi) dựa trên US AQI của nguồn."""
    aqi = d.get("US_AQI")
    if aqi is None:
        return ("Chưa có dữ liệu", "Nguồn chưa có US AQI để phân loại chất lượng không khí.",
                "Kiểm tra lại dữ liệu US AQI từ nguồn trước khi đánh giá.")

    if aqi <= 50:
        return ("Tốt", f"Chất lượng không khí tốt (AQI {aqi}).",
                "Có thể hoạt động ngoài trời bình thường.")
    if aqi <= 100:
        return ("Trung bình", f"Chất lượng không khí ở mức chấp nhận được (AQI {aqi}).",
                "Người nhạy cảm nên hạn chế ở ngoài trời quá lâu.")
    if aqi <= 150:
        return ("Kém", f"Không khí kém, ảnh hưởng nhóm nhạy cảm (AQI {aqi}).",
                "Người già, trẻ em, người bệnh hô hấp nên hạn chế ra ngoài và đeo khẩu trang.")
    if aqi <= 200:
        return ("Xấu", f"Không khí xấu, có hại cho sức khỏe (AQI {aqi}).",
                "Đeo khẩu trang lọc bụi mịn, hạn chế hoạt động ngoài trời, đóng cửa sổ.")
    if aqi <= 300:
        return ("Rất xấu", f"Không khí rất xấu (AQI {aqi}).",
                "Hạn chế tối đa ra ngoài, dùng máy lọc không khí trong nhà.")
    return ("Nguy hại", f"Không khí ở mức nguy hại (AQI {aqi}).",
            "Ở trong nhà, tránh mọi hoạt động ngoài trời.")


# ---------------------------------------------------------------------------
# ENDPOINTS
# ---------------------------------------------------------------------------
@app.route("/")
def index():
    return app.send_static_file("index.html")


@app.route("/api/capnhat", methods=["GET", "POST"])
def capnhat():
    """Gọi API môi trường -> lưu DB -> trả kết quả."""
    location = get_location(request.args.get("location"))
    location_store.ensure_schema()
    identifier = location["MaDiaDiem"]
    with cache_lock:
        lock = environment_locks.setdefault(identifier, Lock())
    with lock:
        cached = environment_cache.get(identifier)
        try:
            timestamp = cached["time"]
            if (isinstance(timestamp, (int, float)) and not isinstance(timestamp, bool)
                    and math.isfinite(timestamp)
                    and 0 <= time.time() - timestamp < API_REFRESH_SECONDS
                    and valid_monitoring_snapshot(cached["result"], identifier)):
                return jsonify(cached["result"])
        except (KeyError, TypeError, OverflowError):
            pass
        # Reuse a complete saved snapshot after a restart, only for this place.
        rows = query("""SELECT TOP 1 Manguon, ChiTiet, ThoiGian FROM NguonDL
                        WHERE MaDiaDiem = ? AND ChiTiet IS NOT NULL
                        ORDER BY ThoiGian DESC, Manguon DESC""", (identifier,))
        if rows:
            try:
                timestamp = datetime.fromisoformat(rows[0].get("ThoiGian")).timestamp()
                saved = json.loads(rows[0].get("ChiTiet"))
            except (ValueError, TypeError, OverflowError, OSError, RecursionError):
                saved = None
            if (valid_monitoring_snapshot(saved, identifier)
                    and saved["Manguon"] == rows[0].get("Manguon")
                    and 0 <= time.time() - timestamp < API_REFRESH_SECONDS):
                environment_cache[identifier] = {"time": timestamp, "result": saved}
                return jsonify(saved)
        return update_environment(location)


def valid_monitoring_snapshot(snapshot, identifier):
    """A cached response must belong to this place and be fresh itself."""
    if (not isinstance(snapshot, dict) or not isinstance(snapshot.get("DiaDiem"), dict)
            or snapshot["DiaDiem"].get("MaDiaDiem") != identifier
            or not isinstance(snapshot.get("DuLieu"), dict)
            or type(snapshot.get("Manguon")) is not int
            or not 1 <= snapshot["Manguon"] <= 2_147_483_647):
        return False
    alerts = snapshot.get("CanhBao")
    if alerts is not None and (not isinstance(alerts, list)
                               or any(not isinstance(alert, dict) for alert in alerts)):
        return False
    analysis = snapshot.get("PhanTich")
    if analysis is not None and not isinstance(analysis, dict):
        return False
    try:
        moment = parse_source_time(snapshot.get("ThoiGian"))
        # A recent SQL row/cache entry cannot renew an old copied payload.
        if moment is None or not 0 <= time.time() - moment.timestamp() < API_REFRESH_SECONDS:
            return False
    except (ValueError, TypeError, OverflowError, OSError):
        return False
    for field in ("PM25", "PM10", "CO", "NO2", "SO2", "O3", "US_AQI", "NhietDo", "DoAm", "TiengOn"):
        value = snapshot["DuLieu"].get(field)
        if value is None:
            continue
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return False
        try:
            if not math.isfinite(value):
                return False
        except OverflowError:
            return False
        if field not in {"NhietDo", "TiengOn"} and value < 0:
            return False
        if field == "DoAm" and value > 100:
            return False
    try:
        # The decoder accepts NaN/Infinity and overflowed JSON numbers.
        json.dumps(snapshot, allow_nan=False)
    except (ValueError, TypeError, OverflowError, RecursionError):
        return False
    return True


def update_environment(location):
    global last_api_time, last_result

    # Đủ 10 phút -> mới gọi API
    try:
        d = fetch_environment(location)
    except (requests.RequestException, EnvironmentSourceError):
        return jsonify({"loi": "Không đọc được dữ liệu hợp lệ từ API môi trường. Hãy thử lại."}), 502

    # Model labels are based on demo thresholds, separate from the US AQI analysis.
    # A missing/noisy model must not prevent the live readings from being saved.
    try:
        prediction = predict_environment(d)
    except Exception:
        app.logger.exception("Không chạy được mô hình Random Forest")
        prediction = {"TrangThai": "loi_mo_hinh"}

    now = datetime.now()
    try:
        with closing(get_conn()) as conn, conn:
            cur = conn.cursor()
            cur.execute(
                """INSERT INTO NguonDL (TenNguon, ThoiGian, PM25, PM10, NhietDo, DoAm, TiengOn, MaDiaDiem)
                   OUTPUT INSERTED.Manguon
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                f"Open-Meteo {location['Ten']}"[:100], now, d["PM25"], d["PM10"], d["NhietDo"], d["DoAm"], d["TiengOn"], location["MaDiaDiem"],
            )
            manguon = cur.fetchone()[0]

            alerts = build_alerts(d)
            for loai, mucdo, noidung in alerts:
                cur.execute(
                    """INSERT INTO CanhBao (Manguon, LoaiCanhBao, MucDo, NoiDung, ThoiGian)
                       VALUES (?, ?, ?, ?, ?)""",
                    manguon, loai, mucdo, noidung, now,
                )

            ketqua, nhanxet, khuyennghi = build_analysis(d)
            cur.execute(
                """INSERT INTO PhanTichAI (Manguon, KetQua, NhanXet, KhuyenNghi, ThoiGian)
                   VALUES (?, ?, ?, ?, ?)""",
                manguon, ketqua, nhanxet, khuyennghi, now,
            )
            result = {
                "Manguon": manguon, "ThoiGian": now.isoformat(), "DiaDiem": location,
                "DuLieu": d, "DuDoanRF": prediction,
                "CanhBao": [{"LoaiCanhBao": a, "MucDo": b, "NoiDung": c} for a, b, c in alerts],
                "PhanTich": {"KetQua": ketqua, "NhanXet": nhanxet, "KhuyenNghi": khuyennghi},
            }
            cur.execute("UPDATE NguonDL SET ChiTiet = ? WHERE Manguon = ?",
                        json.dumps(result, ensure_ascii=False, allow_nan=False), manguon)
    except pyodbc.Error as exc:
        return database_error(exc)

    timestamp = now.timestamp()
    environment_cache[location["MaDiaDiem"]] = {"time": timestamp, "result": result}
    if location["MaDiaDiem"] == DEFAULT_LOCATION:
        last_api_time, last_result = timestamp, result

    return jsonify(result)


@app.route("/api/dulieu/moinhat")
def dulieu_moinhat():
    location = get_location(request.args.get("location"))
    location_store.ensure_schema()
    rows = query("SELECT TOP 1 * FROM NguonDL WHERE MaDiaDiem = ? ORDER BY ThoiGian DESC, Manguon DESC", (location["MaDiaDiem"],))
    return jsonify(rows[0] if rows else {})


@app.route("/api/dulieu/lichsu")
def dulieu_lichsu():
    """Dữ liệu cho biểu đồ, thứ tự cũ -> mới. Ví dụ: /api/dulieu/lichsu?limit=12"""
    limit = min(max(request.args.get("limit", 12, type=int), 1), 500)
    location = get_location(request.args.get("location"))
    location_store.ensure_schema()
    rows = query("SELECT TOP (?) * FROM NguonDL WHERE MaDiaDiem = ? ORDER BY ThoiGian DESC, Manguon DESC", (limit, location["MaDiaDiem"]))
    return jsonify(list(reversed(rows)))


@app.route("/api/canhbao")
def canhbao():
    limit = min(max(request.args.get("limit", 20, type=int), 1), 200)
    location = get_location(request.args.get("location"))
    location_store.ensure_schema()
    return jsonify(query("""SELECT TOP (?) c.* FROM CanhBao c JOIN NguonDL n ON n.Manguon=c.Manguon
                            WHERE n.MaDiaDiem=? ORDER BY c.ThoiGian DESC, c.Macanhbao DESC""", (limit, location["MaDiaDiem"])))


@app.route("/api/phantich")
def phantich():
    limit = min(max(request.args.get("limit", 1, type=int), 1), 50)
    location = get_location(request.args.get("location"))
    location_store.ensure_schema()
    return jsonify(query("""SELECT TOP (?) p.* FROM PhanTichAI p JOIN NguonDL n ON n.Manguon=p.Manguon
                            WHERE n.MaDiaDiem=? ORDER BY p.ThoiGian DESC, p.Maphantich DESC""", (limit, location["MaDiaDiem"])))


def chat_snapshot(location, message, history):
    """Restore saved readings after a restart; chat doesn't depend on a refresh click."""
    identifier = location["MaDiaDiem"]
    cached = environment_cache.get(identifier)
    snapshot = cached.get("result") if isinstance(cached, dict) else None
    snapshot = snapshot or (last_result if identifier == DEFAULT_LOCATION else None)
    place = snapshot.get("DiaDiem") if isinstance(snapshot, dict) else None
    if (not isinstance(place, dict) or place.get("MaDiaDiem") != identifier
            or not isinstance(snapshot.get("DuLieu"), dict)):
        snapshot = None
    if not needs_environment_data(message, history):
        return snapshot or {"DiaDiem": location, "DuLieu": {}}
    if not snapshot:
        try:
            location_store.ensure_schema()
            rows = query("""SELECT TOP 1 * FROM NguonDL WHERE MaDiaDiem = ?
                            ORDER BY ThoiGian DESC, Manguon DESC""", (identifier,))
            if rows:
                row = rows[0]
                try:
                    saved = json.loads(row["ChiTiet"]) if row.get("ChiTiet") else {}
                except (ValueError, TypeError, RecursionError):
                    saved = {}
                saved_place = saved.get("DiaDiem") if isinstance(saved, dict) else None
                if (isinstance(saved_place, dict) and saved_place.get("MaDiaDiem") == identifier
                        and isinstance(saved.get("DuLieu"), dict)):
                    snapshot = {**saved, "DiaDiem": location, "ThoiGian": row["ThoiGian"]}
                else:
                    snapshot = {"DiaDiem": location, "ThoiGian": row["ThoiGian"],
                                "DuLieu": {key: row.get(key) for key in ("PM25", "PM10", "NhietDo", "DoAm", "TiengOn")}}
        except (pyodbc.Error, ValueError, TypeError):
            app.logger.warning("Chưa đọc được số liệu đã lưu cho hội thoại tại %s", identifier)
    snapshot = snapshot or {"DiaDiem": location, "DuLieu": {}}
    now = time.time()
    try:
        moment = source_moment(snapshot.get("ThoiGian"))
        if moment is None:
            raise ValueError("Missing snapshot clock")
        age = now - moment.timestamp()
    except (ValueError, TypeError, OverflowError, OSError):
        age = float("inf")
    if age < 0 or age >= API_REFRESH_SECONDS:
        snapshot = {**snapshot, "DuLieuCu": True}
    readings = snapshot["DuLieu"]
    now_local = datetime.fromtimestamp(now, VN_TIME)
    rejected = set()
    # Older snapshots omit the provider clock. An explicit null or invalid
    # clock makes only the associated readings unavailable for chat.
    for clock, fields in (
        ("ThoiGianNguonKhongKhi", ("US_AQI", "PM25", "PM10")),
        ("ThoiGianNguonThoiTiet", ("NhietDo", "DoAm")),
    ):
        if clock in readings and not is_current_source_time(readings[clock], now_local):
            rejected.update((clock, *fields))
    if rejected:
        readings = {field: value for field, value in readings.items() if field not in rejected}
        snapshot = {**snapshot, "DuLieu": readings}
    missing_air = any(air_number(readings.get(field)) is None for field in requested_air_fields(message, history))
    if needs_air_data(message, history) and (age < 0 or age >= API_REFRESH_SECONDS or missing_air):
        # This is a read-only air request, separate from writing monitoring records.
        try:
            data = get_air_data(location)
            current = current_air(data)
            readings = {field: air_number(current.get(source)) for field, source in
                        (("US_AQI", "us_aqi"), ("PM25", "pm2_5"), ("PM10", "pm10"))}
            if any(value is not None for value in readings.values()):
                snapshot = {**snapshot, "ThoiGian": data["LayLuc"], "DuLieuCu": False,
                            "ThoiTietCu": snapshot.get("ThoiTietCu", snapshot.get("DuLieuCu", False)),
                            "ThoiGianThoiTiet": snapshot.get("ThoiGianThoiTiet", snapshot.get("ThoiGian")),
                            "DuLieu": {**snapshot["DuLieu"], **readings,
                                       "ThoiGianNguonKhongKhi": current.get("time")}}
            elif age >= API_REFRESH_SECONDS:
                snapshot = {**snapshot, "DuLieuCu": True}
        except AirDataUnavailable:
            if age < 0 or age >= API_REFRESH_SECONDS:
                snapshot = {**snapshot, "DuLieuCu": True}
    return snapshot


@app.route("/api/chat", methods=["POST"])
def chat():
    if request.content_length is not None and request.content_length > 2 * 1024 * 1024:
        return jsonify({"loi": "Nội dung hội thoại quá dài."}), 413
    try:
        body = request.get_json(silent=True)
        message, history = validate_chat(body)
        location = get_location(body.get("location"))
        if is_helpful_message(message):
            if request.headers.get("Origin") not in {None, "null", request.host_url.rstrip("/")}:
                return jsonify({"loi": "Hãy gửi đánh giá từ trang Xanh Non đang mở."}), 403
            result = record_helpful_message(message, history, location, feedback_store,
                                            ACTIVE_RELEASE.get("name", "XanhNon-base"))
            if body.get("stream") is True:
                return Response(feedback_events(result), mimetype="text/event-stream",
                                headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
            return jsonify(result)
        if body.get("learn_from_chat") is True:
            if request.headers.get("Origin") not in {None, "null", request.host_url.rstrip("/")}:
                return jsonify({"loi": "Hãy trò chuyện từ trang Xanh Non đang mở."}), 403
            try:
                learned = conversation_learner.observe(message, history)
            except (OSError, ValueError, sqlite3.Error):
                app.logger.warning("Chưa cập nhật được câu hỏi tự học", exc_info=True)
                learned = None
            if learned:
                result = {"reply": learned, "truncated": False}
                if body.get("stream") is True:
                    return Response(feedback_events(result), mimetype="text/event-stream",
                                    headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
                return jsonify(result)
        snapshot = chat_snapshot(location, message, history)
        if body.get("stream") is True:
            return Response(
                stream_reply(message, history, snapshot), mimetype="text/event-stream",
                headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
            )
        return jsonify(generate_reply(message, history, snapshot))
    except ValueError as exc:
        return jsonify({"loi": str(exc)}), 400
    except ChatbotBusy as exc:
        return jsonify({"loi": str(exc)}), 429
    except (FileNotFoundError, ImportError):
        app.logger.exception("Chưa đủ tệp hoặc thư viện cho chatbot Xanh Non")
        return jsonify({"loi": "Chưa tải được Xanh Non. Hãy kiểm tra thư mục mô hình và cài requirements.txt."}), 503
    except Exception:
        app.logger.exception("Không tạo được câu trả lời từ Xanh Non")
        return jsonify({"loi": "Xanh Non chưa tạo được câu trả lời. Hãy thử lại."}), 500


@app.route("/api/chat/status")
def chat_status():
    return jsonify(runtime_status())


if __name__ == "__main__":
    # Starting from VS Code while the app is open must not load another model.
    try:
        existing = requests.get('http://127.0.0.1:5000/api/chat/status', timeout=2)
        if existing.ok and existing.json().get('state') in {'cold','loading','ready','training','error'}:
            print('Xanh Non đang chạy tại http://127.0.0.1:5000', flush=True)
            raise SystemExit(0)
    except (requests.RequestException, ValueError):
        pass
    # A reloader would unload the resident chatbot whenever source files change.
    if os.getenv("CHATBOT_PRELOAD", "1") == "1":
        warm_up_chatbot()
    app.run(host="127.0.0.1", port=5000, debug=False, threaded=True)
