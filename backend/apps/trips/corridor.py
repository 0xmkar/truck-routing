"""49-hour corridor at checkpoint coordinates. No ranking and no HTTP responses."""

from datetime import datetime, timedelta
from typing import Any

from apps.risk.services import UNKNOWN, label
from apps.trips.services import TripError
from apps.weather.services import ceil_hour, hour_at
from integrations.http import VendorError
from integrations.open_meteo.forecast import Forecast, Hour, hourly_forecasts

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
        forecasts = hourly_forecasts(checkpoints)
    except VendorError as exc:
        raise TripError(_FAILURE, 502) from exc
    except ValueError as exc:
        raise TripError(
            "A checkpoint is outside the continental United States.",
            400,
        ) from exc
    return corridor_window(forecasts, departure, load_weight_lb)


def corridor_window(
    forecasts: list[Forecast] | tuple[Forecast, ...],
    departure: datetime,
    load_weight_lb: int,
) -> dict[str, Any]:
    """Forty-nine hours starting at the departure's forecast hour.

    Hour 0 uses the first checkpoint's offset. Each later stop is that instant
    plus one hour, looked up in the checkpoint's own offset.
    """
    if not forecasts:
        raise TripError("At least one checkpoint is required.", 400)
    origin_offset = forecasts[0].utc_offset_seconds
    hour_0 = ceil_hour(departure, origin_offset)
    instants = [hour_0 + timedelta(hours=offset) for offset in range(WINDOW)]
    return {
        "origin_offset_seconds": origin_offset,
        "hour_0": hour_0.isoformat(),
        "checkpoints": [
            {
                "hours": _align(
                    [hour_at(forecast, instant) for instant in instants],
                    load_weight_lb,
                ),
            }
            for forecast in forecasts
        ],
    }


def _align(rows: list[Hour | None], load_weight_lb: int) -> list[dict[str, Any]]:
    real: list[dict[str, Any] | None] = [
        None if hour is None else _real(offset, hour, load_weight_lb)
        for offset, hour in enumerate(rows)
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


def _real(offset: int, hour: Hour, load_weight_lb: int) -> dict[str, Any]:
    risk = label(hour.wind_mph, _liquid(hour), hour.snowfall_in, load_weight_lb)
    return {
        "offset_h": offset,
        "risk": None if risk == UNKNOWN else risk,
        "held_from_h": None,
        "wind_mph": hour.wind_mph,
        "gust_mph": hour.gust_mph,
        "rain_in": hour.rain_in,
        "showers_in": hour.showers_in,
        "snowfall_in": hour.snowfall_in,
        "temperature_f": hour.temperature_f,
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


def _liquid(hour: Hour) -> float | None:
    if hour.rain_in is None and hour.showers_in is None:
        return None
    return (0.0 if hour.rain_in is None else hour.rain_in) + (
        0.0 if hour.showers_in is None else hour.showers_in
    )
