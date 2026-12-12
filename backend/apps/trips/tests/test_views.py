from datetime import datetime, timedelta, timezone

import pytest

from apps.weather.services import ArrivalWeather
from integrations.here.place import Place
from integrations.here.routing import TruckRoute
from integrations.http import VendorError
from integrations.open_meteo.forecast import Hour

DEPART = datetime(2026, 6, 1, 8, tzinfo=timezone(timedelta(hours=-5)))
ORIGIN = Place("Chicago, IL", 41.88, -87.63)
DESTINATION = Place("Denver, CO", 39.74, -104.99)


@pytest.mark.django_db
def test_trip_is_public_and_issues_no_queries(
    api_client,
    monkeypatch,
    django_assert_num_queries,
):
    _install(monkeypatch, [_truck(100), _truck(200), _truck(9_000)], [60.0, 50.0, 10.0])

    with django_assert_num_queries(0):
        response = api_client.post(
            "/api/v1/trips/",
            {
                "origin": " Chicago, IL ",
                "destination": "Denver, CO",
                "departure": DEPART.isoformat(),
                "load_weight_lb": 0,
            },
            format="json",
        )

    assert response.status_code == 200
    assert response["Content-Type"].startswith("application/json")
    body = response.json()
    assert body["recommended_route"] == 2
    assert body["load_weight_lb"] == 0
    assert body["origin"]["label"] == "Chicago, IL"
    assert len(body["routes"]) == 3
    assert set(body["routes"][0]["summary"]) == {
        "no_travel_mi",
        "severe_mi",
        "high_mi",
        "moderate_mi",
        "low_mi",
        "unknown_mi",
        "average_risk",
    }


@pytest.mark.django_db
def test_naive_departure_is_400(api_client, monkeypatch):
    def fail(*args):
        raise AssertionError(args)

    monkeypatch.setattr("apps.trips.views.build_trip", fail)

    response = api_client.post(
        "/api/v1/trips/",
        _body(departure="2026-06-01T12:00:00"),
        format="json",
    )

    assert response.status_code == 400
    assert response.json() == {
        "detail": "Departure must be a timezone-aware datetime.",
    }


@pytest.mark.django_db
def test_unknown_place_is_400(api_client, monkeypatch, django_assert_num_queries):
    def geocode(query):
        return None

    monkeypatch.setattr("apps.trips.services.geocode", geocode)

    with django_assert_num_queries(0):
        response = api_client.post("/api/v1/trips/", _body(), format="json")

    assert response.status_code == 400
    assert response.json() == {"detail": "Origin could not be resolved."}


@pytest.mark.django_db
def test_vendor_failure_is_502(api_client, monkeypatch, django_assert_num_queries):
    def geocode(query):
        raise VendorError("secret-dump")

    monkeypatch.setattr("apps.trips.services.geocode", geocode)

    with django_assert_num_queries(0):
        response = api_client.post("/api/v1/trips/", _body(), format="json")

    assert response.status_code == 502
    assert response.json() == {"detail": "A routing or weather service failed."}


@pytest.mark.django_db
@pytest.mark.parametrize("load", [True, -1, 1.5, "10"])
def test_load_must_be_whole_pounds(api_client, monkeypatch, load):
    def fail(*args):
        raise AssertionError(args)

    monkeypatch.setattr("apps.trips.views.build_trip", fail)

    response = api_client.post(
        "/api/v1/trips/",
        _body(load_weight_lb=load),
        format="json",
    )

    assert response.status_code == 400
    assert "whole number of pounds" in response.json()["detail"]


@pytest.mark.django_db
def test_load_above_the_gross_limit_is_400(api_client, monkeypatch):
    def fail(*args):
        raise AssertionError(args)

    monkeypatch.setattr("apps.trips.views.build_trip", fail)

    response = api_client.post(
        "/api/v1/trips/",
        _body(load_weight_lb=45_001),
        format="json",
    )

    assert response.status_code == 400
    assert response.json() == {"detail": "Load weight must be 45,000 lb or less."}


@pytest.mark.django_db
def test_picked_place_skips_geocoding(api_client, monkeypatch):
    seen: dict[str, tuple[float, float]] = {}

    def geocode(query):
        raise AssertionError(query)

    def truck_routes(origin, destination, cargo, mode, depart_at):
        seen["origin"] = origin
        seen["destination"] = destination
        return [_truck(100)]

    def conditions_at(points):
        return [ArrivalWeather(_hour(10), _hour(10)) for _point in points]

    monkeypatch.setattr("apps.trips.services.geocode", geocode)
    monkeypatch.setattr("apps.trips.services.truck_routes", truck_routes)
    monkeypatch.setattr("apps.trips.services.conditions_at", conditions_at)

    response = api_client.post(
        "/api/v1/trips/",
        {
            "origin": {
                "label": " Springfield, IL ",
                "latitude": 39.78,
                "longitude": -89.65,
            },
            "destination": {
                "label": "Denver, CO",
                "latitude": 39.74,
                "longitude": -104.99,
            },
            "departure": DEPART.isoformat(),
            "load_weight_lb": 0,
        },
        format="json",
    )

    assert response.status_code == 200
    body = response.json()
    assert body["origin"]["label"] == "Springfield, IL"
    assert body["origin"]["latitude"] == 39.78
    assert seen["origin"] == (39.78, -89.65)
    assert seen["destination"] == (39.74, -104.99)


@pytest.mark.django_db
def test_place_latitude_out_of_range_is_400(api_client, monkeypatch):
    def fail(*args):
        raise AssertionError(args)

    monkeypatch.setattr("apps.trips.views.build_trip", fail)

    response = api_client.post(
        "/api/v1/trips/",
        {
            "origin": {"label": "Nowhere", "latitude": 95, "longitude": -87},
            "destination": "Denver, CO",
            "departure": DEPART.isoformat(),
            "load_weight_lb": 0,
        },
        format="json",
    )

    assert response.status_code == 400
    assert response.json() == {
        "detail": "A place must include a latitude and longitude.",
    }


@pytest.mark.django_db
def test_empty_place_query_is_public_and_skips_here(
    api_client,
    monkeypatch,
    django_assert_num_queries,
):
    def suggest(query):
        raise AssertionError(query)

    monkeypatch.setattr("apps.trips.services.suggest", suggest)

    with django_assert_num_queries(0):
        response = api_client.get("/api/v1/places/")

    assert response.status_code == 200
    assert response["Content-Type"].startswith("application/json")
    assert response.json() == []


@pytest.mark.django_db
def test_short_place_query_skips_here(api_client, monkeypatch):
    def suggest(query):
        raise AssertionError(query)

    monkeypatch.setattr("apps.trips.services.suggest", suggest)

    response = api_client.get("/api/v1/places/", {"q": " a "})

    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.django_db
def test_place_search_returns_suggestions(
    api_client,
    monkeypatch,
    django_assert_num_queries,
):
    def suggest(query):
        assert query == "Chicago"
        return [Place("Chicago, IL", 41.88, -87.63)]

    monkeypatch.setattr("apps.trips.services.suggest", suggest)

    with django_assert_num_queries(0):
        response = api_client.get("/api/v1/places/", {"q": " Chicago "})

    assert response.status_code == 200
    assert response.json() == [
        {"label": "Chicago, IL", "latitude": 41.88, "longitude": -87.63},
    ]


@pytest.mark.django_db
def test_place_search_failure_is_502(api_client, monkeypatch):
    def suggest(query):
        raise VendorError("secret-dump")

    monkeypatch.setattr("apps.trips.services.suggest", suggest)

    response = api_client.get("/api/v1/places/", {"q": "Chicago"})

    assert response.status_code == 502
    assert response.json() == {"detail": "Place search failed."}


def _install(monkeypatch, routes, winds):
    def geocode(query):
        if query == "Chicago, IL":
            return ORIGIN
        if query == "Denver, CO":
            return DESTINATION
        return None

    def truck_routes(origin, destination, cargo, mode, depart_at):
        return list(routes)

    def conditions_at(points):
        hours = []
        for wind in winds:
            hours.extend([_hour(wind), _hour(wind)])
        assert len(hours) == len(points)
        return [
            ArrivalWeather(None, None) if hour is None else ArrivalWeather(hour, hour)
            for hour in hours
        ]

    monkeypatch.setattr("apps.trips.services.geocode", geocode)
    monkeypatch.setattr("apps.trips.services.truck_routes", truck_routes)
    monkeypatch.setattr("apps.trips.services.conditions_at", conditions_at)


def _body(
    departure: str | None = None,
    load_weight_lb: object = 0,
) -> dict[str, object]:
    return {
        "origin": "Chicago, IL",
        "destination": "Denver, CO",
        "departure": DEPART.isoformat() if departure is None else departure,
        "load_weight_lb": load_weight_lb,
    }


def _truck(duration_s: int) -> TruckRoute:
    length_m = round(5 * 1609.344)
    return TruckRoute(
        points=((40.0, -100.0), (41.0, -100.0)),
        length_m=length_m,
        duration_s=duration_s,
        departure=DEPART,
        arrival=DEPART,
        sections=((length_m, duration_s),),
    )


def _hour(wind: float) -> Hour:
    return Hour(
        time=DEPART,
        temperature_f=70.0,
        precipitation_probability=None,
        rain_in=0.0,
        showers_in=0.0,
        snowfall_in=0.0,
        weather_code=None,
        wind_mph=wind,
        gust_mph=99.0,
    )
