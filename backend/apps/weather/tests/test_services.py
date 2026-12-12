from datetime import datetime, timedelta, timezone

import pytest

from apps.weather.services import ArrivalWeather, conditions_at, hour_at, wind_at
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


def test_wind_uses_the_nearer_row_and_ties_stay_earlier():
    forecast = _forecast(["2026-06-01T14:00", "2026-06-01T15:00"])
    exact = datetime(2026, 6, 1, 14, tzinfo=ZONE)
    early = datetime(2026, 6, 1, 14, 20, tzinfo=ZONE)
    tie = datetime(2026, 6, 1, 14, 30, tzinfo=ZONE)
    late = datetime(2026, 6, 1, 14, 31, tzinfo=ZONE)

    assert wind_at(forecast, exact) is forecast.hours[0]
    assert wind_at(forecast, early) is forecast.hours[0]
    assert wind_at(forecast, tie) is forecast.hours[0]
    assert wind_at(forecast, late) is forecast.hours[1]
    assert hour_at(forecast, early) is forecast.hours[1]


def test_wind_does_not_borrow_across_a_gap():
    forecast = _forecast(["2026-06-01T14:00", "2026-06-01T16:00"])
    gap = datetime(2026, 6, 1, 15, tzinfo=ZONE)

    assert wind_at(forecast, gap) is None
    assert hour_at(forecast, gap) is None


def test_naive_wind_arrival_is_rejected():
    forecast = _forecast(["2026-06-01T14:00"])

    with pytest.raises(ValueError, match="timezone-aware"):
        wind_at(forecast, datetime(2026, 6, 1, 14))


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
    assert result == [
        ArrivalWeather(None, first.hours[0]),
        ArrivalWeather(None, None),
    ]


def test_out_of_box_point_is_missing_and_not_requested(monkeypatch):
    forecast = _forecast(["2026-06-01T15:00"])
    seen: list[list[tuple[float, float]]] = []

    def fake(points):
        seen.append(list(points))
        return [forecast]

    monkeypatch.setattr("apps.weather.services.hourly_forecasts", fake)
    arrival = datetime(2026, 6, 1, 15, tzinfo=ZONE)

    result = conditions_at([(10.0, -87.0, arrival), (41.0, -87.0, arrival)])

    assert seen == [[(41.0, -87.0)]]
    assert result[0] == ArrivalWeather(None, None)
    assert result[1] == ArrivalWeather(forecast.hours[0], forecast.hours[0])


def test_rounded_points_share_one_download(monkeypatch):
    forecast = _forecast(["2026-06-01T15:00"])
    seen: list[list[tuple[float, float]]] = []

    def fake(points):
        seen.append(list(points))
        return [forecast]

    monkeypatch.setattr("apps.weather.services.hourly_forecasts", fake)
    arrival = datetime(2026, 6, 1, 15, tzinfo=ZONE)

    result = conditions_at(
        [(41.884, -87.631, arrival), (41.881, -87.634, arrival)],
    )

    assert seen == [[(41.88, -87.63)]]
    assert result[0].precip is forecast.hours[0]
    assert result[1].precip is forecast.hours[0]


def test_second_lookup_uses_the_cache(monkeypatch):
    forecast = _forecast(["2026-06-01T15:00"])
    calls = 0

    def fake(points):
        nonlocal calls
        calls += 1
        return [forecast]

    monkeypatch.setattr("apps.weather.services.hourly_forecasts", fake)
    arrival = datetime(2026, 6, 1, 15, tzinfo=ZONE)
    points = [(41.88, -87.63, arrival)]

    assert conditions_at(points)[0].precip is forecast.hours[0]
    assert conditions_at(points)[0].precip is forecast.hours[0]
    assert calls == 1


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
