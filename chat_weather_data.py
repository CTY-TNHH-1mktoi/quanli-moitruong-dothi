"""Read-only hourly weather forecasts for the selected place and Vietnam dates."""
import math
from threading import Lock
import time

import requests

import chat_air_data as air


WEATHER_URL = 'https://api.open-meteo.com/v1/forecast'
VARIABLES = {'NhietDo': 'temperature_2m', 'DoAm': 'relative_humidity_2m'}
_cache = {}
_lock = Lock()


class WeatherDataUnavailable(Exception):
    pass


def get_weather_data(location):
    key = (location['MaDiaDiem'], location['ViDo'], location['KinhDo'], air.local_now().date())
    with _lock:
        cached = _cache.get(key)
        if cached and 0 <= time.monotonic() - cached[0] < 600:
            return cached[1]
    try:
        response = requests.get(WEATHER_URL, params={
            'latitude': location['ViDo'], 'longitude': location['KinhDo'],
            'timezone': 'Asia/Ho_Chi_Minh', 'forecast_days': air.FORECAST_DAYS,
            'temperature_unit': 'celsius', 'hourly': ','.join(VARIABLES.values()),
        }, timeout=10)
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, dict) or payload.get('error') or payload.get('utc_offset_seconds') != 25200:
            raise ValueError('Wrong forecast shape or timezone')
        hourly, units = payload.get('hourly'), payload.get('hourly_units')
        if not isinstance(hourly, dict) or not isinstance(units, dict) or not isinstance(hourly.get('time'), list):
            raise ValueError('Missing hourly weather')
        for variable, unit in [('temperature_2m', '°C'), ('relative_humidity_2m', '%')]:
            if units.get(variable) != unit or not isinstance(hourly.get(variable), list) or len(hourly[variable]) != len(hourly['time']):
                raise ValueError('Weather arrays or units do not match')
        result = {'MaDiaDiem': location['MaDiaDiem'], 'LayLuc': air.local_now().isoformat(), 'hourly': hourly}
    except (requests.RequestException, ValueError, TypeError, KeyError) as error:
        raise WeatherDataUnavailable('Chưa lấy được dự báo thời tiết từ Open-Meteo.') from error
    with _lock:
        for previous in list(_cache):
            if previous[-1] != key[-1]:
                _cache.pop(previous)
        _cache[key] = (time.monotonic(), result)
    return result


def forecast_weather(data, window, fields):
    """Keep each requested field only when all selected hours have valid values."""
    hourly = data.get('hourly') if isinstance(data, dict) else None
    if not isinstance(hourly, dict):
        return {}
    times = hourly.get('time')
    selected = air.hourly_indices(times, window)
    if not selected:
        return {}
    values = {}
    for field in fields:
        series = hourly.get(VARIABLES.get(field))
        if not isinstance(series, list) or len(series) != len(times):
            continue
        samples = []
        for _, index in selected:
            value = series[index]
            if not isinstance(value, (int, float)) or isinstance(value, bool):
                break
            try:
                if not math.isfinite(value) or (field == 'DoAm' and not 0 <= value <= 100):
                    break
            except OverflowError:
                break
            samples.append(value)
        else:
            values[field] = samples
    return values
