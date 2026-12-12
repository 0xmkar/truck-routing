"""Trip and place HTTP. Parses input, calls one service, returns JSON."""

import math
from datetime import datetime

from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.trips.corridor import build_corridor
from apps.trips.services import TripError, build_trip, search_places


class TripView(APIView):
    """Public trip ranking. Does not read or write the database."""

    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        try:
            origin, destination, departure, load = _trip_inputs(request.data)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=400)
        try:
            payload = build_trip(origin, destination, departure, load)
        except TripError as exc:
            return Response({"detail": exc.detail}, status=exc.status)
        return Response(payload)


class CorridorView(APIView):
    """Public 48-hour corridor. Does not read or write the database."""

    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        try:
            departure, load, checkpoints = _corridor_inputs(request.data)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=400)
        try:
            payload = build_corridor(departure, load, checkpoints)
        except TripError as exc:
            return Response({"detail": exc.detail}, status=exc.status)
        return Response(payload)


class PlacesView(APIView):
    """Public address suggestions. Does not read or write the database."""

    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request):
        query = request.query_params.get("q", "")
        if not isinstance(query, str):
            query = ""
        try:
            places = search_places(query)
        except TripError as exc:
            return Response({"detail": exc.detail}, status=exc.status)
        return Response(places)


PlaceInput = str | tuple[str, float, float]


def _trip_inputs(payload: object) -> tuple[PlaceInput, PlaceInput, datetime, int]:
    if not isinstance(payload, dict):
        raise ValueError("Expected a JSON object.")
    return (
        _place_input(payload.get("origin"), "Origin is required."),
        _place_input(payload.get("destination"), "Destination is required."),
        _departure(payload.get("departure")),
        _load(payload.get("load_weight_lb")),
    )


def _place_input(value: object, missing: str) -> str | tuple[str, float, float]:
    if isinstance(value, str):
        if not value.strip():
            raise ValueError(missing)
        return value.strip()
    if isinstance(value, dict):
        return _picked_place(value, missing)
    raise ValueError(missing)


def _picked_place(value: dict[str, object], missing: str) -> tuple[str, float, float]:
    label = value.get("label")
    if not isinstance(label, str) or not label.strip():
        raise ValueError(missing)
    return (
        label.strip(),
        _axis(value.get("latitude"), -90, 90),
        _axis(value.get("longitude"), -180, 180),
    )


def _axis(value: object, low: float, high: float) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ValueError("A place must include a latitude and longitude.")
    number = float(value)
    if not math.isfinite(number) or number < low or number > high:
        raise ValueError("A place must include a latitude and longitude.")
    return number


def _departure(value: object) -> datetime:
    detail = "Departure must be a timezone-aware datetime."
    if not isinstance(value, str) or not value.strip():
        raise ValueError(detail)
    try:
        parsed = datetime.fromisoformat(value.strip())
    except ValueError as exc:
        raise ValueError(detail) from exc
    if parsed.tzinfo is None or parsed.tzinfo.utcoffset(parsed) is None:
        raise ValueError(detail)
    return parsed


def _corridor_inputs(
    payload: object,
) -> tuple[datetime, int, list[tuple[float, float]]]:
    if not isinstance(payload, dict):
        raise ValueError("Expected a JSON object.")
    return (
        _departure(payload.get("departure")),
        _load(payload.get("load_weight_lb")),
        _checkpoints(payload.get("checkpoints")),
    )


def _checkpoints(value: object) -> list[tuple[float, float]]:
    if not isinstance(value, list) or not value:
        raise ValueError("At least one checkpoint is required.")
    if len(value) > 400:
        raise ValueError("A route can include at most 400 checkpoints.")
    points: list[tuple[float, float]] = []
    for item in value:
        if not isinstance(item, dict):
            raise ValueError("A checkpoint must include a latitude and longitude.")
        latitude = item.get("latitude")
        longitude = item.get("longitude")
        if not _coordinate(latitude) or not _coordinate(longitude):
            raise ValueError("A checkpoint must include a latitude and longitude.")
        points.append((float(latitude), float(longitude)))
    return points


def _coordinate(value: object) -> bool:
    return not isinstance(value, bool) and isinstance(value, int | float)


MAX_LOAD_LB = 45_000


def _load(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(
            "Load weight must be a whole number of pounds, zero or greater.",
        )
    if value > MAX_LOAD_LB:
        raise ValueError("Load weight must be 45,000 lb or less.")
    return value
