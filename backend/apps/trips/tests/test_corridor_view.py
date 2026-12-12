from datetime import datetime, timedelta, timezone

import pytest

from integrations.open_meteo.forecast import Forecast, Hour

DEPARTURE = "2026-06-01T14:20:00-05:00"
OFFSET = -18_000


@pytest.mark.django_db
def test_corridor_is_public_and_issues_no_queries(
    api_client,
    monkeypatch,
    django_assert_num_queries,
):
    monkeypatch.setattr(
        "apps.weather.services.hourly_forecasts",
        lambda points: [_forecast() for _ in points],
    )

    with django_assert_num_queries(0):
        response = api_client.post("/api/v1/corridors/", _body(), format="json")

    assert response.status_code == 200
    assert response["Content-Type"].startswith("application/json")
    body = response.json()
    assert body["origin_offset_seconds"] == OFFSET
    assert len(body["checkpoints"]) == 1
    assert len(body["checkpoints"][0]["hours"]) == 49
    assert body["checkpoints"][0]["hours"][0]["risk"] == "low"


@pytest.mark.django_db
def test_empty_checkpoint_list_is_rejected(
    api_client,
    monkeypatch,
    django_assert_num_queries,
):
    def fail(points):
        raise AssertionError(points)

    monkeypatch.setattr("apps.weather.services.hourly_forecasts", fail)

    with django_assert_num_queries(0):
        response = api_client.post(
            "/api/v1/corridors/",
            _body(checkpoints=[]),
            format="json",
        )

    assert response.status_code == 400
    assert response.json() == {"detail": "At least one checkpoint is required."}


def _body(checkpoints: list[dict[str, float]] | None = None) -> dict[str, object]:
    return {
        "departure": DEPARTURE,
        "load_weight_lb": 0,
        "checkpoints": (
            [{"latitude": 41.88, "longitude": -87.63}]
            if checkpoints is None
            else checkpoints
        ),
    }


def _forecast() -> Forecast:
    zone = timezone(timedelta(seconds=OFFSET))
    return Forecast(
        latitude=41.88,
        longitude=-87.63,
        utc_offset_seconds=OFFSET,
        hours=(
            Hour(
                time=datetime(2026, 6, 1, 15, tzinfo=zone),
                temperature_f=70.0,
                precipitation_probability=None,
                rain_in=0.0,
                showers_in=0.0,
                snowfall_in=0.0,
                weather_code=None,
                wind_mph=10.0,
                gust_mph=12.0,
            ),
        ),
    )
