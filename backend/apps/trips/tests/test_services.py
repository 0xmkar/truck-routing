from datetime import datetime, timedelta, timezone

import pytest

from apps.trips.services import TripError, build_trip
from apps.weather.services import ArrivalWeather
from integrations.here.place import Place
from integrations.here.routing import TruckRoute
from integrations.http import VendorError
from integrations.open_meteo.forecast import Hour

DEPART = datetime(2026, 6, 1, 8, tzinfo=timezone(timedelta(hours=-5)))
ORIGIN = Place("Chicago, IL", 41.88, -87.63)
DESTINATION = Place("Denver, CO", 39.74, -104.99)


def test_safest_route_wins_without_reordering(monkeypatch):
    _install(
        monkeypatch,
        [_truck(100), _truck(200), _truck(9_000)],
        [60.0, 50.0, 10.0],
    )

    trip = build_trip("Chicago, IL", "Denver, CO", DEPART, 12_000)

    assert trip["recommended_route"] == 2
    assert [route["duration_s"] for route in trip["routes"]] == [100, 200, 9_000]
    assert trip["routes"][0]["checkpoints"][-1]["risk"] == "no-travel"
    assert trip["routes"][1]["checkpoints"][-1]["risk"] == "severe"
    assert trip["routes"][2]["checkpoints"][-1]["risk"] == "low"
    assert trip["routes"][0]["summary"]["no_travel_mi"] > 0
    assert trip["routes"][2]["summary"]["average_risk"] == pytest.approx(1)


def test_one_fast_request_and_one_weather_batch(monkeypatch):
    seen = _install(monkeypatch, [_truck(100)], [10.0])

    build_trip("Chicago, IL", "Denver, CO", DEPART, 12_000)

    assert seen["modes"] == ["fast"]
    assert seen["loads"] == [12_000]
    assert seen["origin"] == (ORIGIN.latitude, ORIGIN.longitude)
    assert seen["destination"] == (DESTINATION.latitude, DESTINATION.longitude)
    assert seen["weather_calls"] == 1
    assert seen["point_count"] == 2


def test_payload_keeps_only_the_arrival_hour(monkeypatch):
    _install(monkeypatch, [_truck(100)], [10.0])

    trip = build_trip("Chicago, IL", "Denver, CO", DEPART, 0)
    checkpoint = trip["routes"][0]["checkpoints"][1]

    assert trip["departure"] == DEPART.isoformat()
    assert trip["load_weight_lb"] == 0
    assert trip["origin"]["label"] == "Chicago, IL"
    assert set(checkpoint) == {
        "latitude",
        "longitude",
        "distance_mi",
        "arrival",
        "miles",
        "risk",
        "wind_mph",
        "rain_in",
        "snow_in",
        "segment",
    }
    assert checkpoint["wind_mph"] == 10
    assert "gust_mph" not in checkpoint
    assert trip["routes"][0]["checkpoints"][0]["segment"] == []
    assert trip["routes"][0]["checkpoints"][0]["miles"] == 0
    assert trip["routes"][0]["geometry"] == [[40.0, -100.0], [41.0, -100.0]]
    assert checkpoint["segment"][0] == [40.0, -100.0]
    assert checkpoint["segment"][-1] == [41.0, -100.0]
    assert trip["routes"][0]["spacing_mi"] == 10
    assert trip["routes"][0]["checkpoints"][0]["arrival"] == DEPART.isoformat()


def test_rain_total_includes_showers(monkeypatch):
    def conditions(points):
        assert len(points) == 2
        return [
            _hour(5, rain=0.0, showers=0.0),
            _hour(5, rain=0.06, showers=0.06),
        ]

    _install(monkeypatch, [_truck(100)], [5.0], conditions=conditions)

    checkpoint = build_trip("Chicago, IL", "Denver, CO", DEPART, 0)["routes"][0][
        "checkpoints"
    ][1]

    assert checkpoint["rain_in"] == pytest.approx(0.12)
    assert checkpoint["risk"] == "moderate"
    assert checkpoint["snow_in"] == 0


def test_missing_forecast_hour_is_unknown(monkeypatch):
    def conditions(points):
        return [_hour(5), None]

    _install(monkeypatch, [_truck(100)], [5.0], conditions=conditions)

    checkpoint = build_trip("Chicago, IL", "Denver, CO", DEPART, 0)["routes"][0][
        "checkpoints"
    ][1]

    assert checkpoint["risk"] == "unknown"
    assert checkpoint["wind_mph"] is None
    assert checkpoint["rain_in"] is None
    assert checkpoint["snow_in"] is None


def test_unresolved_origin_does_not_route(monkeypatch):
    def geocode(query):
        return None

    def truck_routes(*args):
        raise AssertionError(args)

    monkeypatch.setattr("apps.trips.services.geocode", geocode)
    monkeypatch.setattr("apps.trips.services.truck_routes", truck_routes)

    with pytest.raises(TripError, match="Origin could not be resolved") as caught:
        build_trip("Nowhere", "Denver, CO", DEPART, 0)

    assert caught.value.status == 400


def test_unresolved_destination_does_not_route(monkeypatch):
    def geocode(query):
        if query == "Chicago, IL":
            return ORIGIN
        return None

    def truck_routes(*args):
        raise AssertionError(args)

    monkeypatch.setattr("apps.trips.services.geocode", geocode)
    monkeypatch.setattr("apps.trips.services.truck_routes", truck_routes)

    with pytest.raises(TripError, match="Destination could not be resolved") as caught:
        build_trip("Chicago, IL", "Nowhere", DEPART, 0)

    assert caught.value.status == 400


def test_vendor_error_hides_the_vendor_body(monkeypatch):
    def geocode(query):
        raise VendorError("secret-token-body")

    monkeypatch.setattr("apps.trips.services.geocode", geocode)

    with pytest.raises(TripError) as caught:
        build_trip("Chicago, IL", "Denver, CO", DEPART, 0)

    assert caught.value.status == 502
    assert caught.value.detail == "A routing or weather service failed."
    assert "secret-token-body" not in caught.value.detail


def test_no_truck_route_is_an_error(monkeypatch):
    def conditions(points):
        raise AssertionError(points)

    _install(monkeypatch, [], [], conditions=conditions)

    with pytest.raises(TripError, match="No truck route was found") as caught:
        build_trip("Chicago, IL", "Denver, CO", DEPART, 0)

    assert caught.value.status == 400


def test_coordinates_skip_geocoding(monkeypatch):
    def geocode(query):
        raise AssertionError(query)

    seen = _install(monkeypatch, [_truck(100)], [10.0])
    monkeypatch.setattr("apps.trips.services.geocode", geocode)

    trip = build_trip(
        ("Springfield, IL", 39.78, -89.65),
        ("Denver, CO", 39.74, -104.99),
        DEPART,
        0,
    )

    assert seen["origin"] == (39.78, -89.65)
    assert seen["destination"] == (39.74, -104.99)
    assert trip["origin"]["label"] == "Springfield, IL"
    assert trip["origin"]["latitude"] == 39.78
    assert trip["destination"]["longitude"] == -104.99


def test_fewer_than_three_routes_are_still_ranked(monkeypatch):
    _install(monkeypatch, [_truck(100), _truck(200)], [60.0, 10.0])

    trip = build_trip("Chicago, IL", "Denver, CO", DEPART, 0)

    assert len(trip["routes"]) == 2
    assert trip["recommended_route"] == 1


def _install(monkeypatch, routes, winds, conditions=None):
    seen: dict[str, object] = {"modes": [], "loads": [], "weather_calls": 0}

    def geocode(query):
        if query == "Chicago, IL":
            return ORIGIN
        if query == "Denver, CO":
            return DESTINATION
        return None

    def truck_routes(origin, destination, cargo, mode, depart_at):
        seen["modes"].append(mode)
        seen["loads"].append(cargo)
        seen["origin"] = origin
        seen["destination"] = destination
        seen["depart_at"] = depart_at
        return list(routes)

    def conditions_at(points):
        seen["weather_calls"] = seen["weather_calls"] + 1
        seen["point_count"] = len(points)
        if conditions is not None:
            raw = conditions(points)
        else:
            raw = []
            for wind in winds:
                raw.extend([_hour(wind), _hour(wind)])
        assert len(raw) == len(points)
        return [_arrival(hour) for hour in raw]

    monkeypatch.setattr("apps.trips.services.geocode", geocode)
    monkeypatch.setattr("apps.trips.services.truck_routes", truck_routes)
    monkeypatch.setattr("apps.trips.services.conditions_at", conditions_at)
    return seen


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


def _arrival(hour: Hour | None) -> ArrivalWeather:
    if hour is None:
        return ArrivalWeather(None, None)
    return ArrivalWeather(hour, hour)


def _hour(wind: float, rain: float = 0.0, showers: float = 0.0) -> Hour:
    return Hour(
        time=DEPART,
        temperature_f=70.0,
        precipitation_probability=None,
        rain_in=rain,
        showers_in=showers,
        snowfall_in=0.0,
        weather_code=None,
        wind_mph=wind,
        gust_mph=99.0,
    )
