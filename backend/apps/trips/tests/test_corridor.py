from datetime import datetime, timedelta, timezone

import pytest

from apps.trips.corridor import build_corridor, corridor_window
from apps.weather.services import conditions_at
from integrations.open_meteo.forecast import Forecast, Hour

CHICAGO = -18_000
DENVER = -21_600
CHICAGO_ZONE = timezone(timedelta(seconds=CHICAGO))
DEPARTURE = datetime(2026, 6, 1, 14, 20, tzinfo=CHICAGO_ZONE)


def test_window_has_49_stops_from_the_ceiled_departure():
    result = corridor_window([_forecast(["2026-06-01T15:00"], wind=10)], DEPARTURE, 0)
    hours = result["checkpoints"][0]["hours"]

    assert result["origin_offset_seconds"] == CHICAGO
    assert result["hour_0"] == "2026-06-01T15:00:00-05:00"
    assert [hour["offset_h"] for hour in hours] == list(range(49))
    assert hours[0]["risk"] == "low"
    assert hours[0]["held_from_h"] is None


def test_later_hour_uses_the_load_override():
    stamps = [f"2026-06-01T{hour:02d}:00" for hour in range(15, 20)]
    winds = [10, 10, 10, 36, 10]
    result = corridor_window([_forecast(stamps, winds=winds)], DEPARTURE, 40_001)
    hours = result["checkpoints"][0]["hours"]

    assert hours[0]["risk"] == "low"
    assert hours[3]["risk"] == "severe"


def test_rain_label_adds_showers_without_replacing_the_parts():
    result = corridor_window(
        [_forecast(["2026-06-01T15:00"], rain=0.06, showers=0.06)],
        DEPARTURE,
        0,
    )
    hour = result["checkpoints"][0]["hours"][0]

    assert hour["risk"] == "moderate"
    assert hour["rain_in"] == pytest.approx(0.06)
    assert hour["showers_in"] == pytest.approx(0.06)


def test_gap_holds_the_previous_hour_when_a_later_hour_exists():
    result = corridor_window(
        [_forecast(["2026-06-01T15:00", "2026-06-01T17:00"], winds=[10, 40])],
        DEPARTURE,
        0,
    )
    hours = result["checkpoints"][0]["hours"]

    assert hours[1]["held_from_h"] == 0
    assert hours[1]["risk"] == "low"
    assert hours[1]["wind_mph"] == 10
    assert hours[2]["risk"] == "high"
    assert hours[2]["held_from_h"] is None


def test_hours_before_the_first_row_stay_unpainted():
    result = corridor_window([_forecast(["2026-06-01T17:00"], wind=40)], DEPARTURE, 0)
    hours = result["checkpoints"][0]["hours"]

    assert hours[0]["risk"] is None
    assert hours[0]["held_from_h"] is None
    assert hours[1]["wind_mph"] is None
    assert hours[2]["risk"] == "high"


def test_hours_after_the_last_row_are_not_copied_forward():
    result = corridor_window([_forecast(["2026-06-01T15:00"], wind=10)], DEPARTURE, 0)
    hours = result["checkpoints"][0]["hours"]

    assert hours[0]["risk"] == "low"
    assert hours[1]["risk"] is None
    assert hours[1]["held_from_h"] is None
    assert hours[1]["wind_mph"] is None
    assert hours[48]["risk"] is None


def test_other_time_zone_uses_its_own_row_for_the_same_instant():
    result = corridor_window(
        [
            _forecast(["2026-06-01T15:00"], wind=10),
            _forecast(["2026-06-01T14:00"], offset=DENVER, wind=33),
        ],
        DEPARTURE,
        0,
    )

    denver = result["checkpoints"][1]["hours"][0]
    assert denver["wind_mph"] == 33
    assert denver["risk"] == "moderate"


def test_unknown_measurements_stay_unpainted():
    forecast = _forecast(
        ["2026-06-01T15:00"],
        wind=None,
        rain=None,
        showers=None,
        snow=None,
    )
    hour = corridor_window([forecast], DEPARTURE, 0)["checkpoints"][0]["hours"][0]

    assert hour["risk"] is None
    assert hour["held_from_h"] is None
    assert hour["gust_mph"] == 8


def test_checkpoint_outside_the_box_is_blank(monkeypatch):
    def fake(points):
        raise AssertionError(points)

    monkeypatch.setattr("apps.weather.services.hourly_forecasts", fake)

    result = build_corridor(DEPARTURE, 0, [(10.0, -87.0)])
    hours = result["checkpoints"][0]["hours"]

    assert result["origin_offset_seconds"] == CHICAGO
    assert len(hours) == 49
    assert all(hour["risk"] is None for hour in hours)


def test_corridor_reads_the_forecast_cached_by_the_trip(monkeypatch):
    forecast = _forecast(["2026-06-01T15:00"], wind=10)
    calls = 0

    def fake(points):
        nonlocal calls
        calls += 1
        return [forecast]

    monkeypatch.setattr("apps.weather.services.hourly_forecasts", fake)
    conditions_at([(41.884, -87.631, DEPARTURE)])

    build_corridor(DEPARTURE, 0, [(41.881, -87.634)])

    assert calls == 1


def test_out_of_box_checkpoint_stays_blank_beside_a_forecast(monkeypatch):
    forecast = _forecast(["2026-06-01T15:00"], wind=10)

    def fake(points):
        assert points == [(41.88, -87.63)]
        return [forecast]

    monkeypatch.setattr("apps.weather.services.hourly_forecasts", fake)

    result = build_corridor(DEPARTURE, 0, [(10.0, -87.0), (41.88, -87.63)])

    assert result["checkpoints"][0]["hours"][0]["risk"] is None
    assert result["checkpoints"][1]["hours"][0]["risk"] == "low"


def _forecast(
    stamps: list[str],
    offset: int = CHICAGO,
    wind: float | None = 5,
    winds: list[float | None] | None = None,
    rain: float | None = 0.0,
    showers: float | None = 0.0,
    snow: float | None = 0.0,
) -> Forecast:
    zone = timezone(timedelta(seconds=offset))
    hours = []
    for index, stamp in enumerate(stamps):
        speed = winds[index] if winds is not None else wind
        hours.append(
            Hour(
                time=datetime.fromisoformat(stamp).replace(tzinfo=zone),
                temperature_f=70.0,
                precipitation_probability=None,
                rain_in=rain,
                showers_in=showers,
                snowfall_in=snow,
                weather_code=None,
                wind_mph=speed,
                gust_mph=8.0,
            )
        )
    return Forecast(
        latitude=41.88,
        longitude=-87.63,
        utc_offset_seconds=offset,
        hours=tuple(hours),
    )
