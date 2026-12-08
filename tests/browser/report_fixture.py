"""Saved report data for browser checks; no SQL or external measurements."""

from datetime import datetime, timedelta, timezone


def saved_report(place, identifier=31):
    start = datetime(2026, 12, 1, 9, tzinfo=timezone(timedelta(hours=7)))
    return {
        "MaBaoCao": identifier, "DiaDiem": place, "SoNgay": 7,
        "TuNgay": start.isoformat(), "DenNgay": (start + timedelta(days=7)).isoformat(),
        "ThoiGianTao": (start + timedelta(days=7)).isoformat(),
        "TongQuan": {"SoBanGhi": 35, "SoCanhBao": 0, "SoCanhBaoCao": 0, "SoNguon": 1,
                     "MucUuTien": "Theo dõi", "TomTat": "Dữ liệu giả lập để kiểm tra giao diện.",
                     "ThoiGianDau": start.isoformat(), "ThoiGianCuoi": (start + timedelta(days=6)).isoformat()},
        "ChiSo": [{"Ten": name, "DonVi": unit, "SoBanGhi": 35,
                   "TrungBinh": 20, "ThapNhat": 10, "CaoNhat": 30, "GanNhat": 20,
                   "ThayDoi": 0, "VuotNguongLuuY": 0, "TyLeNguongLuuY": 0}
                  for name, unit in (("PM2.5", "µg/m³"), ("PM10", "µg/m³"), ("Nhiệt độ", "°C"))],
        "QuyHoach": [], "XuLySuCo": [], "CanhBaoTheoLoai": [], "CanhBao": [],
        "GhiChu": ["Chỉ dùng cho kiểm thử trình duyệt."],
        "Nguon": [{"TenNguon": "Nguồn giả lập", "SoBanGhi": 35}],
        "XuHuong": [{"ThoiGian": (start + timedelta(hours=index)).isoformat(),
                     "SoBanGhiPM25": 1, "SoBanGhi": 1, "TrungBinhPM25": 20, "CaoNhatPM25": 20}
                    for index in range(35)],
        "DuLieu": [{"Manguon": 1, "TenNguon": "Nguồn giả lập", "ThoiGian": start.isoformat(),
                    "PM25": 20, "PM10": 30, "NhietDo": 25, "DoAm": 60, "TiengOn": None}],
    }
