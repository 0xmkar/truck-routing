from datetime import datetime, timedelta, timezone

import httpx
import pytest

from integrations.http import VendorError
from integrations.open_meteo.forecast import hourly_forecast, hourly_forecasts

HOURLY = (
    "temperature_2m,precipitation_probability,rain,showers,"
    "snowfall,weather_code,wind_speed_10m,wind_gusts_10m"
)
CHICAGO = (41.88, -87.63)
DENVER = (39.74, -104.99)


def test_hourly_forecast_requests_the_default_series(mock_open_meteo):
    def handler(request: httpx.Request) -> httpx.Response:
        params = request.url.params
        assert request.url.host == "api.open-meteo.com"
        assert request.url.path == "/v1/forecast"
        assert params["latitude"] == "41.88"
        assert params["longitude"] == "-87.63"
        assert params["hourly"] == HOURLY
        assert params["timezone"] == "auto"
        for name in (
            "apikey",
            "models",
            "forecast_days",
            "wind_speed_unit",
            "precipitation_unit",
            "temperature_unit",
        ):
            assert name not in params
        return httpx.Response(200, json=_body())

    mock_open_meteo(handler)

    forecast = hourly_forecast(*CHICAGO)

    assert forecast.latitude == 41.9
    assert forecast.longitude == -87.6
    assert forecast.utc_offset_seconds == -18_000
    hour = forecast.hours[0]
    assert hour.time == datetime(
        2026,
        6,
        1,
        15,
        tzinfo=timezone(timedelta(seconds=-18_000)),
    )
    assert hour.temperature_f == 32
    assert hour.precipitation_probability == 40
    assert hour.rain_in == pytest.approx(1)
    assert hour.showers_in == pytest.approx(1)
    assert hour.snowfall_in == pytest.approx(1)
    assert hour.weather_code == 0
    assert hour.wind_mph == pytest.approx(1)
    assert hour.gust_mph is None


def test_batch_keeps_request_order(mock_open_meteo):
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.params["latitude"] == "41.88,39.74"
        assert request.url.params["longitude"] == "-87.63,-104.99"
        return httpx.Response(
            200,
            json=[
                _body(latitude=41.9, longitude=-87.6, offset=-18_000),
                _body(latitude=39.8, longitude=-105.0, offset=-21_600),
            ],
        )

    mock_open_meteo(handler)

    forecasts = hourly_forecasts([CHICAGO, DENVER])

    assert [item.latitude for item in forecasts] == [41.9, 39.8]
    assert forecasts[0].utc_offset_seconds == -18_000
    assert forecasts[1].utc_offset_seconds == -21_600
    assert forecasts[1].hours[0].time.utcoffset() == timedelta(seconds=-21_600)


def test_chunks_run_in_order(mock_open_meteo, monkeypatch):
    monkeypatch.setattr("integrations.open_meteo.forecast.CHUNK_SIZE", 1)
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        latitude = request.url.params["latitude"]
        calls.append(latitude)
        return httpx.Response(200, json=_body(latitude=float(latitude)))

    mock_open_meteo(handler)

    forecasts = hourly_forecasts([CHICAGO, DENVER])

    assert calls == ["41.88", "39.74"]
    assert [item.latitude for item in forecasts] == [41.88, 39.74]


def test_empty_batch_makes_no_request(mock_open_meteo):
    called = False

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal called
        called = True
        return httpx.Response(200, json=_body())

    mock_open_meteo(handler)

    assert hourly_forecasts([]) == []
    assert called is False


@pytest.mark.parametrize(
    "point",
    [(49.5, -66.5), (24.0, -125.0)],
)
def test_box_edges_are_included(mock_open_meteo, point):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=_body())

    mock_open_meteo(handler)

    assert hourly_forecast(*point).hours


def test_point_outside_the_box_makes_no_request(mock_open_meteo):
    called = False

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal called
        called = True
        return httpx.Response(200, json=_body())

    mock_open_meteo(handler)

    with pytest.raises(ValueError, match="continental United States"):
        hourly_forecasts([CHICAGO, (21.3, -157.8)])

    assert called is False


@pytest.mark.parametrize("latitude", [True, float("nan"), float("inf")])
def test_bad_coordinate_makes_no_request(mock_open_meteo, latitude):
    called = False

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal called
        called = True
        return httpx.Response(200, json=_body())

    mock_open_meteo(handler)

    with pytest.raises(ValueError, match="real numbers"):
        hourly_forecast(latitude, -87.63)

    assert called is False


def test_missing_series_raises(mock_open_meteo):
    def handler(request: httpx.Request) -> httpx.Response:
        body = _body()
        del body["hourly"]["snowfall"]
        return httpx.Response(200, json=body)

    mock_open_meteo(handler)

    with pytest.raises(VendorError, match="required fields"):
        hourly_forecast(*CHICAGO)


def test_503_is_retried(mock_open_meteo):
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(503, json={"reason": "unavailable"})
        return httpx.Response(200, json=_body())

    mock_open_meteo(handler)

    assert hourly_forecast(*CHICAGO).hours
    assert calls == 2


def test_400_is_not_retried(mock_open_meteo):
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(400, json={"reason": "bad request"})

    mock_open_meteo(handler)

    with pytest.raises(VendorError) as raised:
        hourly_forecast(*CHICAGO)

    assert raised.value.status_code == 400
    assert calls == 1


def _body(
    *,
    latitude: float = 41.9,
    longitude: float = -87.6,
    offset: int = -18_000,
) -> dict:
    return {
        "latitude": latitude,
        "longitude": longitude,
        "utc_offset_seconds": offset,
        "hourly": {
            "time": ["2026-06-01T15:00"],
            "temperature_2m": [0],
            "precipitation_probability": [40],
            "rain": [25.4],
            "showers": [25.4],
            "snowfall": [2.54],
            "weather_code": [0],
            "wind_speed_10m": [1.609344],
            "wind_gusts_10m": [None],
        },
    }
