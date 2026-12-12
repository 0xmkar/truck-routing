from datetime import datetime, timedelta, timezone

import flexpolyline
import httpx
import pytest

from integrations.here.routing import truck_routes

ORIGIN = (41.88, -87.63)
DESTINATION = (39.74, -104.99)
DEPART = datetime(2026, 6, 1, 8, tzinfo=timezone(timedelta(hours=-5)))


@pytest.mark.parametrize("routing_mode", ["fast", "short"])
def test_truck_routes_send_the_fixed_vehicle(here_key, mock_here, routing_mode):
    def handler(request: httpx.Request) -> httpx.Response:
        params = request.url.params
        assert request.url.host == "router.hereapi.com"
        assert request.url.path == "/v8/routes"
        assert params["transportMode"] == "truck"
        assert params["routingMode"] == routing_mode
        assert params["alternatives"] == "2"
        assert params["origin"] == "41.88,-87.63"
        assert params["destination"] == "39.74,-104.99"
        assert params["return"] == "polyline,summary"
        assert params["vehicle[height]"] == "411"
        assert params["vehicle[width]"] == "259"
        assert params["vehicle[length]"] == "2195"
        assert params["vehicle[axleCount]"] == "5"
        assert params["vehicle[trailerCount]"] == "1"
        assert params["vehicle[currentWeight]"] == "20412"
        assert params["vehicle[grossWeight]"] == "36287"
        assert params["departureTime"] == "2026-06-01T08:00:00-05:00"
        assert params["apiKey"] == "test-key"
        return httpx.Response(200, json={"routes": []})

    mock_here(handler)

    assert truck_routes(ORIGIN, DESTINATION, 10_000, routing_mode, DEPART) == []


def test_overweight_cargo_keeps_the_rated_gross_weight(here_key, mock_here):
    def handler(request: httpx.Request) -> httpx.Response:
        params = request.url.params
        assert params["vehicle[currentWeight]"] == "38555"
        assert params["vehicle[grossWeight]"] == "36287"
        return httpx.Response(200, json={"routes": []})

    mock_here(handler)

    assert truck_routes(ORIGIN, DESTINATION, 50_000, "fast", DEPART) == []


def test_sections_join_into_one_route(here_key, mock_here):
    first = ((41.0, -87.0), (42.0, -88.0))
    second = ((42.0, -88.0), (43.0, -89.0))

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "routes": [
                    {
                        "sections": [
                            _section(
                                first,
                                departure="2026-06-01T08:00:00-05:00",
                                arrival="2026-06-01T10:00:00-05:00",
                                duration=7200,
                                length=100_000,
                            ),
                            _section(
                                second,
                                departure="2026-06-01T10:00:00-05:00",
                                arrival="2026-06-01T12:30:00-06:00",
                                duration=9000,
                                length=50_000,
                            ),
                        ]
                    }
                ]
            },
        )

    mock_here(handler)

    route = truck_routes(ORIGIN, DESTINATION, 10_000, "fast", DEPART)[0]

    assert route.points == (*first, second[1])
    assert route.length_m == 150_000
    assert route.duration_s == 16_200
    assert route.sections == ((100_000, 7_200), (50_000, 9_000))
    assert route.departure == datetime.fromisoformat("2026-06-01T08:00:00-05:00")
    assert route.arrival == datetime.fromisoformat("2026-06-01T12:30:00-06:00")


def test_naive_departure_is_rejected():
    with pytest.raises(ValueError, match="timezone-aware"):
        truck_routes(ORIGIN, DESTINATION, 0, "fast", datetime(2026, 6, 1, 8))


def _section(points, *, departure, arrival, duration, length):
    return {
        "departure": {"time": departure},
        "arrival": {"time": arrival},
        "summary": {"duration": duration, "length": length},
        "polyline": flexpolyline.encode(points),
    }
