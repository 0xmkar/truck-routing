"""Forecast hour at a checkpoint arrival. Calls Open-Meteo. No risk scores."""

import threading
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta, timezone

from integrations.open_meteo.forecast import (
    Forecast,
    Hour,
    hourly_forecasts,
    is_forecastable,
)

# Halfway between hourly stamps. Farther than this is a gap, not this arrival.
_WIND_WINDOW_S = 30 * 60
_CACHE_TTL = timedelta(minutes=10)
_CacheKey = tuple[float, float, datetime]
_cache: dict[_CacheKey, tuple[datetime, Forecast]] = {}
_cache_lock = threading.Lock()


@dataclass(frozen=True)
class ArrivalWeather:
    """Wind row and precipitation row for one arrival. Either may be missing."""

    wind: Hour | None
    precip: Hour | None


def hour_at(forecast: Forecast, arrival: datetime) -> Hour | None:
    """The forecast hour at or after `arrival`, in that forecast's offset.

    An exact hour stays on that row. Rain and snow on the row are the
    preceding hour, which covers the arrival. None when the series has no
    such hour. Wind uses `wind_at` instead.
    """
    target = ceil_hour(arrival, forecast.utc_offset_seconds)
    for hour in forecast.hours:
        if hour.time == target:
            return hour
    return None


def wind_at(forecast: Forecast, arrival: datetime) -> Hour | None:
    """The forecast row nearest `arrival`. A tie stays on the earlier row.

    None when the nearest row is more than 30 minutes away, so a gap does
    not borrow wind from another hour.
    """
    aware = _aware(arrival)
    best: Hour | None = None
    best_delta: float | None = None
    for hour in forecast.hours:
        delta = abs((hour.time - aware).total_seconds())
        if (
            best is None
            or best_delta is None
            or delta < best_delta
            or (delta == best_delta and hour.time < best.time)
        ):
            best = hour
            best_delta = delta
    if best is None or best_delta is None or best_delta > _WIND_WINDOW_S:
        return None
    return best


def ceil_hour(instant: datetime, offset_seconds: int) -> datetime:
    """The forecast timestamp at or after `instant`, in that offset."""
    return _ceil_hour(_aware(instant), offset_seconds)


def clear_forecast_cache() -> None:
    """Drop cached forecasts. Tests use this so one case cannot feed the next."""
    with _cache_lock:
        _cache.clear()


def forecasts_at(
    points: Sequence[tuple[float, float]],
) -> list[Forecast | None]:
    """One forecast per coordinate, in order. Outside the lower 48 is None.

    Points that round to the same hundredth of a degree share one download.
    A hit from the last 10 minutes is not downloaded again. A point outside
    the continental United States is not stored.
    """
    if not points:
        return []
    now = datetime.now(UTC)
    day = now.replace(hour=0, minute=0, second=0, microsecond=0)
    slots: list[Forecast | None] = [None] * len(points)
    missing: dict[tuple[float, float], list[int]] = {}
    with _cache_lock:
        _drop_expired(now)
        for index, (latitude, longitude) in enumerate(points):
            if not is_forecastable(latitude, longitude):
                continue
            rounded = (_hundredth(latitude), _hundredth(longitude))
            cached = _cache.get((*rounded, day))
            if cached is not None:
                slots[index] = cached[1]
                continue
            missing.setdefault(rounded, []).append(index)
    if not missing:
        return slots
    forecasts = hourly_forecasts(list(missing))
    with _cache_lock:
        for key, forecast in zip(missing, forecasts, strict=True):
            _cache[(*key, day)] = (now, forecast)
            for index in missing[key]:
                slots[index] = forecast
    return slots


def conditions_at(
    points: Sequence[tuple[float, float, datetime]],
) -> list[ArrivalWeather]:
    """Wind and precipitation rows for each arrival. Order matches.

    A coordinate outside the continental United States is missing weather.
    """
    if not points:
        return []
    arrivals = [_aware(arrival) for _, _, arrival in points]
    forecasts = forecasts_at(
        [(latitude, longitude) for latitude, longitude, _ in points],
    )
    return [
        _arrival_weather(forecast, arrival)
        for forecast, arrival in zip(forecasts, arrivals, strict=True)
    ]


def _arrival_weather(forecast: Forecast | None, arrival: datetime) -> ArrivalWeather:
    if forecast is None:
        return ArrivalWeather(None, None)
    return ArrivalWeather(wind_at(forecast, arrival), hour_at(forecast, arrival))


def _hundredth(value: float) -> float:
    return round(float(value), 2)


def _drop_expired(now: datetime) -> None:
    stale = [key for key, (stored, _) in _cache.items() if now - stored >= _CACHE_TTL]
    for key in stale:
        del _cache[key]


def _aware(arrival: datetime) -> datetime:
    if arrival.tzinfo is None or arrival.tzinfo.utcoffset(arrival) is None:
        raise ValueError("arrival must be timezone-aware")
    return arrival


def _ceil_hour(arrival: datetime, offset_seconds: int) -> datetime:
    zone = timezone(timedelta(seconds=offset_seconds))
    local = arrival.astimezone(zone)
    floored = local.replace(minute=0, second=0, microsecond=0)
    if local == floored:
        return floored
    return floored + timedelta(hours=1)
