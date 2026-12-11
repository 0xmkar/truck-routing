from datetime import datetime, timedelta, timezone

import pytest

from apps.weather.services import conditions_at, hour_at
from integrations.open_meteo.forecast import Forecast, Hour

OFFSET = -18_000
ZONE = timezone(timedelta(seconds=OFFSET))


def test_exact_hour_stays_on_that_row():
    forecast = _forecast(["2026-06-01T14:00", "2026-06-01T15:00"])
    arrival = datetime(2026, 6, 1, 14, tzinfo=ZONE)

    assert hour_at(forecast, arrival) is forecast.hours[0]


def test_minutes_past_the_hour_use_the_next_row():
    forecast = _forecast(["2026-06-01T14:00", "2026-06-01T15:00"])
    arrival = datetime(2026, 6, 1, 14, 20, tzinfo=ZONE)

    assert hour_at(forecast, arrival) is forecast.hours[1]


def test_one_second_past_the_hour_uses_the_next_row():
    forecast = _forecast(["2026-06-01T14:00", "2026-06-01T15:00"])
    arrival = datetime(2026, 6, 1, 14, 0, 1, tzinfo=ZONE)

    assert hour_at(forecast, arrival) is forecast.hours[1]


def test_late_evening_rolls_to_the_next_midnight():
    forecast = _forecast(["2026-06-01T23:00", "2026-06-02T00:00"])
    arrival = datetime(2026, 6, 1, 23, 20, tzinfo=ZONE)

    chosen = hour_at(forecast, arrival)

    assert chosen is forecast.hours[1]
    assert chosen is not None
    assert chosen.time == datetime(2026, 6, 2, tzinfo=ZONE)


def test_ceil_uses_the_forecast_offset():
    mountain = -21_600
    forecast = _forecast(["2026-06-01T15:00"], offset=mountain)
    # 15:20 at UTC-5 is 14:20 at UTC-6, so the row that covers it is 15:00 there.
    arrival = datetime(2026, 6, 1, 15, 20, tzinfo=ZONE)

    assert hour_at(forecast, arrival) is forecast.hours[0]


def test_missing_hour_returns_none():
    forecast = _forecast(["2026-06-01T14:00"])
    arrival = datetime(2026, 6, 1, 14, 20, tzinfo=ZONE)

    assert hour_at(forecast, arrival) is None


def test_naive_arrival_is_rejected():
    forecast = _forecast(["2026-06-01T14:00"])

    with pytest.raises(ValueError, match="timezone-aware"):
        hour_at(forecast, datetime(2026, 6, 1, 14))


def test_conditions_at_calls_the_client_once(monkeypatch):
    first = _forecast(["2026-06-01T15:00"])
    second = _forecast(["2026-06-01T10:00"])
    seen: list[list[tuple[float, float]]] = []

    def fake(points):
        seen.append(list(points))
        return [first, second]

    monkeypatch.setattr("apps.weather.services.hourly_forecasts", fake)
    arrival = datetime(2026, 6, 1, 14, 20, tzinfo=ZONE)

    result = conditions_at([(41.0, -87.0, arrival), (39.0, -104.0, arrival)])

    assert seen == [[(41.0, -87.0), (39.0, -104.0)]]
    assert result == [first.hours[0], None]


def test_empty_conditions_do_not_call_the_client(monkeypatch):
    def fake(points):
        raise AssertionError(points)

    monkeypatch.setattr("apps.weather.services.hourly_forecasts", fake)

    assert conditions_at([]) == []


def _forecast(stamps: list[str], offset: int = OFFSET) -> Forecast:
    zone = timezone(timedelta(seconds=offset))
    hours = tuple(
        Hour(
            time=datetime.fromisoformat(stamp).replace(tzinfo=zone),
            temperature_f=70.0,
            precipitation_probability=0.0,
            rain_in=0.0,
            showers_in=0.0,
            snowfall_in=0.0,
            weather_code=0,
            wind_mph=5.0,
            gust_mph=8.0,
        )
        for stamp in stamps
    )
    return Forecast(
        latitude=41.0,
        longitude=-87.0,
        utc_offset_seconds=offset,
        hours=hours,
    )
