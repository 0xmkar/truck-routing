"""Trip and place HTTP. Parses input, calls one service, returns JSON."""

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


def _trip_inputs(payload: object) -> tuple[str, str, datetime, int]:
    if not isinstance(payload, dict):
        raise ValueError("Expected a JSON object.")
    return (
        _place_name(payload.get("origin"), "Origin is required."),
        _place_name(payload.get("destination"), "Destination is required."),
        _departure(payload.get("departure")),
        _load(payload.get("load_weight_lb")),
    )


def _place_name(value: object, detail: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(detail)
    return value.strip()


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


def _load(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(
            "Load weight must be a whole number of pounds, zero or greater.",
        )
    return value
