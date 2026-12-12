"""Assemble a ranked trip. Calls HERE and Open-Meteo. No HTTP responses."""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from typing import Any

from apps.risk.services import label, recommend, summary
from apps.routing.services import (
    METERS_PER_MILE,
    OwnedSegment,
    SampledRoute,
    checkpoint_segments,
    checkpoints,
    simplify_for_display,
)
from apps.weather.services import ArrivalWeather, conditions_at
from integrations.here.autosuggest import suggest
from integrations.here.geocoding import geocode
from integrations.here.place import Place
from integrations.here.routing import TruckRoute, truck_routes
from integrations.http import VendorError
from integrations.open_meteo.forecast import Hour

MIN_PLACE_QUERY = 2
_VENDOR_FAILURE = "A routing or weather service failed."


class TripError(Exception):
    """A trip or place search cannot be completed."""

    def __init__(self, detail: str, status: int) -> None:
        super().__init__(detail)
        self.detail = detail
        self.status = status


def build_trip(
    origin: str | tuple[str, float, float],
    destination: str | tuple[str, float, float],
    departure: datetime,
    load_weight_lb: int,
) -> dict[str, Any]:
    """Three or fewer fast truck routes, ranked, with weather at each arrival.

    A string place is geocoded. A `(label, latitude, longitude)` tuple is used
    as given. The forecast hours after that arrival are not kept.
    """
    origin_place, destination_place = _places(origin, destination)
    routes = [
        simplify_for_display(route)
        for route in _vendor(
            truck_routes,
            (origin_place.latitude, origin_place.longitude),
            (destination_place.latitude, destination_place.longitude),
            load_weight_lb,
            "fast",
            departure,
        )
    ]
    if not routes:
        raise TripError("No truck route was found.", 400)

    sampled = [checkpoints(route, departure) for route in routes]
    segments = [
        checkpoint_segments(route, sample)
        for route, sample in zip(routes, sampled, strict=True)
    ]
    hours = _vendor(
        conditions_at,
        [
            (point.latitude, point.longitude, point.arrival)
            for sample in sampled
            for point in sample.checkpoints
        ],
    )
    built = _with_weather(routes, sampled, segments, hours, load_weight_lb)
    recommended = recommend(
        [(route["duration_s"], route["summary"]) for route in built],
    )
    return {
        "origin": _place_payload(origin_place),
        "destination": _place_payload(destination_place),
        "departure": departure.isoformat(),
        "load_weight_lb": load_weight_lb,
        "recommended_route": recommended,
        "routes": [_route_payload(route) for route in built],
    }


def search_places(query: str) -> list[dict[str, Any]]:
    """Up to five suggestions. A blank or one-character query does not call HERE."""
    text = query.strip()
    if len(text) < MIN_PLACE_QUERY:
        return []
    try:
        places = suggest(text)
    except VendorError as exc:
        raise TripError("Place search failed.", 502) from exc
    return [_place_payload(place) for place in places]


def _places(
    origin: str | tuple[str, float, float],
    destination: str | tuple[str, float, float],
) -> tuple[Place, Place]:
    origin_detail = "Origin could not be resolved."
    destination_detail = "Destination could not be resolved."
    if isinstance(origin, str) and isinstance(destination, str):
        with ThreadPoolExecutor(max_workers=2) as pool:
            found_origin = pool.submit(_located, origin, origin_detail)
            found_destination = pool.submit(_located, destination, destination_detail)
            origin_error = found_origin.exception()
            destination_error = found_destination.exception()
        if origin_error is not None:
            raise origin_error
        if destination_error is not None:
            raise destination_error
        return found_origin.result(), found_destination.result()
    return (
        _located(origin, origin_detail),
        _located(destination, destination_detail),
    )


def _located(value: str | tuple[str, float, float], detail: str) -> Place:
    if isinstance(value, tuple):
        label, latitude, longitude = value
        return Place(label, latitude, longitude)
    return _resolved(geocode, value, detail)


def _resolved(find: Callable[[str], Place | None], query: str, detail: str) -> Place:
    found = _vendor(find, query)
    if found is None:
        raise TripError(detail, 400)
    return found


def _vendor[T](call: Callable[..., T], *args: Any) -> T:
    try:
        return call(*args)
    except VendorError as exc:
        raise TripError(_VENDOR_FAILURE, 502) from exc


def _with_weather(
    routes: list[TruckRoute],
    sampled: list[SampledRoute],
    segments: list[tuple[OwnedSegment, ...]],
    hours: list[ArrivalWeather],
    load_weight_lb: int,
) -> list[dict[str, Any]]:
    built: list[dict[str, Any]] = []
    cursor = 0
    for route, sample, cuts in zip(routes, sampled, segments, strict=True):
        count = len(sample.checkpoints)
        route_hours = hours[cursor : cursor + count]
        cursor += count
        if len(route_hours) != count:
            raise TripError(_VENDOR_FAILURE, 502)
        built.append(_scored_route(route, sample, cuts, route_hours, load_weight_lb))
    if cursor != len(hours):
        raise TripError(_VENDOR_FAILURE, 502)
    return built


def _scored_route(
    route: TruckRoute,
    sample: SampledRoute,
    cuts: tuple[OwnedSegment, ...],
    hours: list[ArrivalWeather],
    load_weight_lb: int,
) -> dict[str, Any]:
    rows: list[tuple[float, str]] = []
    points: list[dict[str, Any]] = []
    for checkpoint, cut, hour in zip(
        sample.checkpoints,
        cuts,
        hours,
        strict=True,
    ):
        wind, rain, snow = _measurements(hour)
        risk = label(wind, rain, snow, load_weight_lb)
        rows.append((cut.miles, risk))
        points.append(
            {
                "latitude": checkpoint.latitude,
                "longitude": checkpoint.longitude,
                "distance_mi": checkpoint.distance_mi,
                "arrival": checkpoint.arrival.isoformat(),
                "miles": cut.miles,
                "risk": risk,
                "wind_mph": wind,
                "rain_in": rain,
                "snow_in": snow,
                "segment": _pairs(cut.points),
            }
        )
    return {
        "distance_mi": route.length_m / METERS_PER_MILE,
        "duration_s": route.duration_s,
        "spacing_mi": sample.spacing_mi,
        "geometry": _pairs(route.points),
        "summary": summary(rows),
        "checkpoints": points,
    }


def _measurements(
    weather: ArrivalWeather,
) -> tuple[float | None, float | None, float | None]:
    wind = None if weather.wind is None else weather.wind.wind_mph
    if weather.precip is None:
        return wind, None, None
    return wind, _liquid(weather.precip), weather.precip.snowfall_in


def _liquid(hour: Hour) -> float | None:
    if hour.rain_in is None and hour.showers_in is None:
        return None
    rain = 0.0 if hour.rain_in is None else hour.rain_in
    showers = 0.0 if hour.showers_in is None else hour.showers_in
    return rain + showers


def _route_payload(route: dict[str, Any]) -> dict[str, Any]:
    scored = route["summary"]
    return {
        "distance_mi": route["distance_mi"],
        "duration_s": route["duration_s"],
        "spacing_mi": route["spacing_mi"],
        "geometry": route["geometry"],
        "summary": {
            "no_travel_mi": scored.no_travel_mi,
            "severe_mi": scored.severe_mi,
            "high_mi": scored.high_mi,
            "moderate_mi": scored.moderate_mi,
            "low_mi": scored.low_mi,
            "unknown_mi": scored.unknown_mi,
            "average_risk": scored.average_risk,
        },
        "checkpoints": route["checkpoints"],
    }


def _place_payload(place: Place) -> dict[str, Any]:
    return {
        "label": place.label,
        "latitude": place.latitude,
        "longitude": place.longitude,
    }


def _pairs(
    points: tuple[tuple[float, float], ...],
) -> list[list[float]]:
    return [[latitude, longitude] for latitude, longitude in points]
