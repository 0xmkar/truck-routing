"""Hourly forecast for continental US coordinates. Open-Meteo only."""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from integrations.http import VendorError, get_json_body

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
# Keep each GET URL small. Open-Meteo allows 1,000 locations per request.
CHUNK_SIZE = 100

HOURLY_FIELDS = (
    "temperature_2m",
    "precipitation_probability",
    "rain",
    "showers",
    "snowfall",
    "weather_code",
    "wind_speed_10m",
    "wind_gusts_10m",
)
HOURLY = ",".join(HOURLY_FIELDS)

# Same edges as HERE autosuggest: bbox:-125.0,24.0,-66.5,49.5.
SOUTH = 24.0
WEST = -125.0
NORTH = 49.5
EAST = -66.5

# International mile. Open-Meteo wind is km/h; rain and showers are millimeters.
KM_PER_MILE = 1.609344
MM_PER_INCH = 25.4
# Snowfall stays in centimeters when precipitation is left in millimeters.
CM_PER_INCH = 2.54


@dataclass(frozen=True)
class Hour:
    time: datetime
    temperature_f: float | None
    precipitation_probability: float | None
    rain_in: float | None
    showers_in: float | None
    snowfall_in: float | None
    weather_code: int | None
    wind_mph: float | None
    gust_mph: float | None


@dataclass(frozen=True)
class Forecast:
    latitude: float
    longitude: float
    utc_offset_seconds: int
    hours: tuple[Hour, ...]


def hourly_forecast(latitude: float, longitude: float) -> Forecast:
    """Seven-day hourly forecast for one continental US coordinate."""
    return hourly_forecasts([(latitude, longitude)])[0]


def hourly_forecasts(
    points: Sequence[tuple[float, float]],
) -> list[Forecast]:
    """Forecasts in request order. An empty list makes no request.

    Match results by index. The coordinates on each forecast are the grid
    cell Open-Meteo used, which can differ from the coordinate requested.
    """
    checked = [_checked_point(point) for point in points]
    if not checked:
        return []
    forecasts: list[Forecast] = []
    for start in range(0, len(checked), CHUNK_SIZE):
        forecasts.extend(_fetch(checked[start : start + CHUNK_SIZE]))
    return forecasts


def _checked_point(point: object) -> tuple[float, float]:
    if isinstance(point, str) or not isinstance(point, Sequence) or len(point) != 2:
        raise ValueError("a point must be a latitude and longitude")
    return _in_box(point[0], point[1])


def _in_box(latitude: object, longitude: object) -> tuple[float, float]:
    lat = _real(latitude)
    lon = _real(longitude)
    if not (SOUTH <= lat <= NORTH and WEST <= lon <= EAST):
        raise ValueError("coordinate is outside the continental United States")
    return lat, lon


def _real(value: object) -> float:
    if (
        isinstance(value, bool)
        or not isinstance(value, int | float)
        or not math.isfinite(value)
    ):
        raise ValueError("latitude and longitude must be real numbers")
    return float(value)


def _fetch(points: list[tuple[float, float]]) -> list[Forecast]:
    body = get_json_body(
        FORECAST_URL,
        [
            ("latitude", ",".join(str(latitude) for latitude, _ in points)),
            ("longitude", ",".join(str(longitude) for _, longitude in points)),
            ("hourly", HOURLY),
            ("timezone", "auto"),
        ],
    )
    rows = body if isinstance(body, list) else [body]
    if len(rows) != len(points):
        raise VendorError("Vendor response was missing required fields")
    return [_forecast(row) for row in rows]


def _forecast(row: dict[str, Any]) -> Forecast:
    offset = row.get("utc_offset_seconds")
    if isinstance(offset, bool) or not isinstance(offset, int):
        raise VendorError("Vendor response was missing required fields")
    hourly = row.get("hourly")
    if not isinstance(hourly, dict):
        raise VendorError("Vendor response was missing required fields")
    times = hourly.get("time")
    if not isinstance(times, list) or not times:
        raise VendorError("Vendor response was missing required fields")
    count = len(times)
    series = {name: _series(hourly, name, count) for name in HOURLY_FIELDS}
    hours = tuple(
        _hour(times[index], offset, index, series) for index in range(count)
    )
    return Forecast(
        latitude=_required_number(row.get("latitude")),
        longitude=_required_number(row.get("longitude")),
        utc_offset_seconds=offset,
        hours=hours,
    )


def _series(hourly: dict[str, Any], name: str, count: int) -> list[object]:
    values = hourly.get(name)
    if not isinstance(values, list) or len(values) != count:
        raise VendorError("Vendor response was missing required fields")
    return values


def _hour(
    stamp: object,
    offset: int,
    index: int,
    series: dict[str, list[object]],
) -> Hour:
    return Hour(
        time=_time(stamp, offset),
        temperature_f=_fahrenheit(series["temperature_2m"][index]),
        precipitation_probability=_optional_number(
            series["precipitation_probability"][index],
        ),
        rain_in=_divided(series["rain"][index], MM_PER_INCH),
        showers_in=_divided(series["showers"][index], MM_PER_INCH),
        snowfall_in=_divided(series["snowfall"][index], CM_PER_INCH),
        weather_code=_code(series["weather_code"][index]),
        wind_mph=_divided(series["wind_speed_10m"][index], KM_PER_MILE),
        gust_mph=_divided(series["wind_gusts_10m"][index], KM_PER_MILE),
    )


def _divided(value: object, divisor: float) -> float | None:
    number = _optional_number(value)
    if number is None:
        return None
    return number / divisor


def _fahrenheit(value: object) -> float | None:
    number = _optional_number(value)
    if number is None:
        return None
    return number * 9 / 5 + 32


def _code(value: object) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        raise VendorError("Vendor response was missing required fields")
    return value


def _required_number(value: object) -> float:
    number = _optional_number(value)
    if number is None:
        raise VendorError("Vendor response was missing required fields")
    return number


def _optional_number(value: object) -> float | None:
    if value is None:
        return None
    if (
        isinstance(value, bool)
        or not isinstance(value, int | float)
        or not math.isfinite(value)
    ):
        raise VendorError("Vendor response was missing required fields")
    return float(value)


def _time(value: object, offset_seconds: int) -> datetime:
    if not isinstance(value, str) or not value:
        raise VendorError("Vendor response was missing required fields")
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError as exc:
        raise VendorError("Vendor response was missing required fields") from exc
    if parsed.tzinfo is not None and parsed.tzinfo.utcoffset(parsed) is not None:
        return parsed
    return parsed.replace(tzinfo=timezone(timedelta(seconds=offset_seconds)))
