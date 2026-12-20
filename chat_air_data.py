"""Read-only, location-scoped CAMS air data for conversations, with a short cache."""

from datetime import datetime, time as day_time, timedelta, timezone
import math
import re
from threading import Lock
import time

import requests

from chat_knowledge import normalized


AIR_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
VN_TIME = timezone(timedelta(hours=7))
CACHE_SECONDS = 600
CURRENT_MAX_AGE_SECONDS = 3600
FORECAST_DAYS = 5
# Open-Meteo SDK Unit.swift: US AQI is an index, PM values are concentrations.
AIR_UNITS = {"us_aqi": ("USAQI",), "pm2_5": ("μg/m³", "µg/m³"), "pm10": ("μg/m³", "µg/m³")}
_cache = {}
_lock = Lock()


class AirDataUnavailable(Exception):
    pass


def local_now():
    return datetime.now(VN_TIME)


def source_moment(value):
    """Parse a source clock without rounding sub-microsecond values or dates."""
    if not isinstance(value, str) or not re.fullmatch(
            r"\d{4}-\d{2}-\d{2}[Tt ]\d{2}:\d{2}(?::\d{2}(?:\.\d{1,6})?)?(?:Z|[+-](?:[01]\d|2[0-3]):[0-5]\d)?", value):
        return None
    try:
        moment = datetime.fromisoformat(value)
        return moment.replace(tzinfo=VN_TIME) if moment.tzinfo is None else moment.astimezone(VN_TIME)
    except (ValueError, OverflowError):
        return None


def is_current_source_time(value, now=None):
    """Accept source clocks from less than an hour ago, in Vietnam time."""
    moment = source_moment(value)
    if moment is None:
        return False
    age = ((now or local_now()).astimezone(VN_TIME) - moment).total_seconds()
    return 0 <= age < CURRENT_MAX_AGE_SECONDS


def current_air(data, now=None):
    """Use the source clock, rather than fetch time, to accept current readings."""
    current = data.get("current") if isinstance(data, dict) else None
    if isinstance(current, dict) and is_current_source_time(current.get("time"), now):
        return current
    return {}


def number(value):
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return None
    try:
        return value if math.isfinite(value) and value >= 0 else None
    except OverflowError:
        return None


def get_air_data(location):
    key = (location["MaDiaDiem"], location["ViDo"], location["KinhDo"], local_now().date())
    with _lock:
        entry = _cache.get(key)
        if entry and 0 <= time.monotonic() - entry[0] < CACHE_SECONDS:
            return entry[1]
    try:
        response = requests.get(AIR_URL, params={
            "latitude": location["ViDo"], "longitude": location["KinhDo"],
            "timezone": "Asia/Ho_Chi_Minh", "forecast_days": FORECAST_DAYS,
            "current": "us_aqi,pm2_5,pm10",
            "hourly": "us_aqi,pm2_5,pm10",
        }, timeout=10)
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, dict) or payload.get("error") or payload.get("utc_offset_seconds") != 25200:
            raise ValueError("Invalid air data or timezone")
        current = payload.get("current")
        hourly = payload.get("hourly")
        if not isinstance(current, dict) or not isinstance(hourly, dict):
            raise ValueError("Missing air data")
        if not isinstance(hourly.get("time"), list):
            raise ValueError("Missing hourly array")
        for section in ("current_units", "hourly_units"):
            units = payload.get(section)
            if not isinstance(units, dict) or any(units.get(field) not in allowed
                                                 for field, allowed in AIR_UNITS.items()):
                raise ValueError("Missing or incompatible air units")
        for field in AIR_UNITS:
            if not isinstance(hourly.get(field), list) or len(hourly[field]) != len(hourly["time"]):
                raise ValueError("Mismatched hourly array")
        result = {"MaDiaDiem": location["MaDiaDiem"], "LayLuc": local_now().isoformat(),
                  "current": current, "hourly": hourly,
                  "current_units": payload["current_units"], "hourly_units": payload["hourly_units"]}
    except (requests.RequestException, ValueError, TypeError, KeyError) as exc:
        raise AirDataUnavailable("Chưa lấy được dữ liệu không khí từ Open-Meteo/CAMS.") from exc
    with _lock:
        # Keep only this day's cache rather than retaining yesterday's entries.
        for previous in list(_cache):
            if previous[-1] != key[-1]:
                _cache.pop(previous)
        _cache[key] = (time.monotonic(), result)
    return result


def _supported_window(start, end, now):
    # forecast_days includes today, starting at Vietnam midnight.
    first_hour = now.replace(minute=0, second=0, microsecond=0)
    limit = first_hour.replace(hour=0) + timedelta(days=FORECAST_DAYS)
    return (start, end) if first_hour <= start < end <= limit else None


def forecast_window(message, now=None):
    """Resolve a requested relative date/period in Vietnam local time."""
    now = (now or local_now()).astimezone(VN_TIME)
    question = normalized(message)
    from chat_time_context import explicit_clock, invalid_clock, relative_duration, time_choice_kind
    if invalid_clock(message) or time_choice_kind(message):
        return None
    date = now.date()
    if re.search(r"\bngay kia\b", question):
        date += timedelta(days=2)
    elif re.search(r"\bmai\b", question):
        date += timedelta(days=1)
    elif re.search(r"\bcuoi tuan\b", question):
        date += timedelta(days=(5 - date.weekday()) % 7)
        if re.search(r"\bcuoi tuan toi\b", question) and date == now.date():
            date += timedelta(days=7)
    elif re.search(r"\b(?:ngay|tuan|thang|nam) (?:sau|toi)\b", question):
        if re.search(r"\bngay (sau|toi)\b", question):
            date += timedelta(days=1)
        else:
            return None  # An unspecified week/month is not one forecast day.
    relative = relative_duration(message)
    if relative:
        amount = relative[1].strip()
        if not amount.isdigit() and amount not in {"mot", "hai", "ba"}:
            return None  # Do not turn -2 or 1,5 into a positive integer suffix.
        if amount.isdigit():
            # Bound the significant digits before Python's integer conversion.
            amount = amount.lstrip("0") or "0"
            if len(amount) > 4:
                return None
            count = int(amount)
        else:
            count = {"mot": 1, "hai": 2, "ba": 3}[amount]
        if count > 1000:
            return None
        if relative[2] == "ngay":
            date += timedelta(days=count)
        else:
            target = now + timedelta(**({"hours": count} if relative[2] == "gio" else {"minutes": count}))
            start = target.replace(minute=0, second=0, microsecond=0)
            return _supported_window(start, start + timedelta(hours=1), now)
    start = datetime.combine(date, day_time.min, VN_TIME)
    end = start + timedelta(days=1)
    clock=explicit_clock(message)
    if clock is not None:
        # The provider supplies hourly values, not minute-resolution forecasts.
        start=start.replace(hour=clock[0])
        end=start+timedelta(hours=1)
        return _supported_window(start, end, now)
    periods = {"sang": (5, 12), "trua": (11, 14), "chieu": (12, 18), "toi": (18, 24), "dem": (20, 24)}
    day_phrase = r"(?:ngay kia|(?:ngay )?mai|(?:hom )?nay)"
    part = re.search(r"\b(sang|trua|chieu|toi|dem) " + day_phrase + r"\b", question)
    if not part:
        part = re.search(r"\b" + day_phrase + r" (?:vao )?buoi (sang|trua|chieu|toi|dem)\b", question)
    if part:
        first, last = periods[part[1]]
        start += timedelta(hours=first)
        end = datetime.combine(date, day_time.min, VN_TIME) + timedelta(hours=last)
    if date == now.date():
        start = max(start, now.replace(minute=0, second=0, microsecond=0))
    return _supported_window(start, end, now)


def hourly_indices(times, window):
    """Select exactly one sample at each whole hour in a half-open window."""
    if not window or not isinstance(times, list):
        return None
    start, end = window
    if (start.tzinfo is None or end.tzinfo is None or start >= end
            or any((stamp.minute, stamp.second, stamp.microsecond) != (0, 0, 0)
                   for stamp in (start, end))):
        return None
    expected = {start + timedelta(hours=i)
                for i in range(int((end - start).total_seconds() // 3600))}
    selected = {}
    for index, stamp in enumerate(times):
        moment = source_moment(stamp)
        if moment is None:
            continue
        if start <= moment < end:
            if moment not in expected or moment in selected:
                return None
            selected[moment] = index
    if set(selected) != expected:
        return None
    return sorted(selected.items())


def forecast_air(data, window, field):
    """Read one provider field without converting PM concentrations to AQI."""
    if field not in AIR_UNITS:
        return []
    hourly = data.get("hourly") if isinstance(data, dict) else None
    if not isinstance(hourly, dict):
        return []
    times, values = hourly.get("time"), hourly.get(field)
    if not isinstance(times, list) or not isinstance(values, list) or len(times) != len(values):
        return []
    selected = hourly_indices(times, window)
    if not selected:
        return []
    points = []
    for moment, index in selected:
        value = number(values[index])
        if value is None:
            return []
        points.append((moment, value))
    return points


def forecast_aqi(data, window):
    return forecast_air(data, window, "us_aqi")
