"""Forecast hour at a checkpoint arrival. Calls Open-Meteo. No risk scores."""

from collections.abc import Sequence
from datetime import datetime, timedelta, timezone

from integrations.open_meteo.forecast import Forecast, Hour, hourly_forecasts


def hour_at(forecast: Forecast, arrival: datetime) -> Hour | None:
    """The forecast hour at or after `arrival`, in that forecast's offset.

    An exact hour stays on that row. Rain on the row is the preceding hour,
    which covers the arrival. None when the series has no such hour.
    """
    target = ceil_hour(arrival, forecast.utc_offset_seconds)
    for hour in forecast.hours:
        if hour.time == target:
            return hour
    return None


def ceil_hour(instant: datetime, offset_seconds: int) -> datetime:
    """The forecast timestamp at or after `instant`, in that offset."""
    return _ceil_hour(_aware(instant), offset_seconds)


def conditions_at(
    points: Sequence[tuple[float, float, datetime]],
) -> list[Hour | None]:
    """Forecast hour for each latitude, longitude, and arrival. Order matches."""
    if not points:
        return []
    arrivals = [_aware(arrival) for _, _, arrival in points]
    forecasts = hourly_forecasts(
        [(latitude, longitude) for latitude, longitude, _ in points],
    )
    return [
        hour_at(forecast, arrival)
        for forecast, arrival in zip(forecasts, arrivals, strict=True)
    ]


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
