"""49-hour corridor at checkpoint coordinates. No ranking and no HTTP responses."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from apps.risk.services import UNKNOWN, label
from apps.trips.services import TripError
from apps.weather.services import ceil_hour, forecasts_at, hour_at, wind_at
from integrations.http import VendorError
from integrations.open_meteo.forecast import Forecast, Hour

WINDOW = 49
MAX_CHECKPOINTS = 400
_FAILURE = "A routing or weather service failed."


def build_corridor(
    departure: datetime,
    load_weight_lb: int,
    checkpoints: list[tuple[float, float]],
) -> dict[str, Any]:
    """Hourly risk for one route. `checkpoints` stay in the caller's order."""
    if not checkpoints:
        raise TripError("At least one checkpoint is required.", 400)
    if len(checkpoints) > MAX_CHECKPOINTS:
        raise TripError("A route can include at most 400 checkpoints.", 400)
    try:
        forecasts = forecasts_at(checkpoints)
    except VendorError as exc:
        raise TripError(_FAILURE, 502) from exc
    except ValueError as exc:
        raise TripError(str(exc), 400) from exc
    return corridor_window(forecasts, departure, load_weight_lb)


def corridor_window(
    forecasts: Sequence[Forecast | None],
    departure: datetime,
    load_weight_lb: int,
) -> dict[str, Any]:
    """Forty-nine hours starting at the departure's forecast hour.

    Hour 0 uses the first checkpoint that has a forecast. A checkpoint outside
    the lower 48 has blank hours. Each later stop is that instant plus one
    hour, looked up in the checkpoint's own offset.
    """
    if not forecasts:
        raise TripError("At least one checkpoint is required.", 400)
    origin_offset = _origin_offset(forecasts, departure)
    hour_0 = ceil_hour(departure, origin_offset)
    instants = [hour_0 + timedelta(hours=offset) for offset in range(WINDOW)]
    return {
        "origin_offset_seconds": origin_offset,
        "hour_0": hour_0.isoformat(),
        "checkpoints": [
            {
                "hours": _align(
                    [_reading(forecast, instant) for instant in instants],
                    load_weight_lb,
                ),
            }
            for forecast in forecasts
        ],
    }


@dataclass(frozen=True)
class _Reading:
    wind: Hour | None
    precip: Hour | None


def _origin_offset(forecasts: Sequence[Forecast | None], departure: datetime) -> int:
    for forecast in forecasts:
        if forecast is not None:
            return forecast.utc_offset_seconds
    offset = departure.utcoffset()
    if offset is None:
        raise TripError("Departure must be a timezone-aware datetime.", 400)
    return int(offset.total_seconds())


def _reading(forecast: Forecast | None, instant: datetime) -> _Reading | None:
    if forecast is None:
        return None
    wind = wind_at(forecast, instant)
    precip = hour_at(forecast, instant)
    if wind is None and precip is None:
        return None
    return _Reading(wind, precip)


def _align(rows: list[_Reading | None], load_weight_lb: int) -> list[dict[str, Any]]:
    real: list[dict[str, Any] | None] = [
        None if reading is None else _real(offset, reading, load_weight_lb)
        for offset, reading in enumerate(rows)
    ]
    present = [index for index, row in enumerate(real) if row is not None]
    aligned: list[dict[str, Any]] = []
    for offset, row in enumerate(real):
        if row is not None:
            aligned.append(row)
            continue
        previous = next((index for index in reversed(present) if index < offset), None)
        later = any(index > offset for index in present)
        if previous is None or not later:
            aligned.append(_blank(offset))
            continue
        source = real[previous]
        assert source is not None
        aligned.append({**source, "offset_h": offset, "held_from_h": previous})
    return aligned


def _real(offset: int, reading: _Reading, load_weight_lb: int) -> dict[str, Any]:
    wind = reading.wind
    precip = reading.precip
    rain = None if precip is None else precip.rain_in
    showers = None if precip is None else precip.showers_in
    snow = None if precip is None else precip.snowfall_in
    risk = label(
        None if wind is None else wind.wind_mph,
        _liquid_parts(rain, showers),
        snow,
        load_weight_lb,
    )
    return {
        "offset_h": offset,
        "risk": None if risk == UNKNOWN else risk,
        "held_from_h": None,
        "wind_mph": None if wind is None else wind.wind_mph,
        "gust_mph": None if wind is None else wind.gust_mph,
        "rain_in": rain,
        "showers_in": showers,
        "snowfall_in": snow,
        "temperature_f": None if precip is None else precip.temperature_f,
    }


def _blank(offset: int) -> dict[str, Any]:
    return {
        "offset_h": offset,
        "risk": None,
        "held_from_h": None,
        "wind_mph": None,
        "gust_mph": None,
        "rain_in": None,
        "showers_in": None,
        "snowfall_in": None,
        "temperature_f": None,
    }


def _liquid_parts(rain: float | None, showers: float | None) -> float | None:
    if rain is None and showers is None:
        return None
    return (0.0 if rain is None else rain) + (0.0 if showers is None else showers)
