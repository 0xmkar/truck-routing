"""Truck routes for an origin, destination, and vehicle. HERE Routing only."""

from dataclasses import dataclass
from datetime import datetime
from typing import Any

import flexpolyline

from integrations.here.auth import api_key
from integrations.http import VendorError, get_json

ROUTES_URL = "https://router.hereapi.com/v8/routes"
ROUTING_MODES = ("fast", "short")
ALTERNATIVES = 2

# Fixed tractor-trailer. Dimensions are centimeters: 13 ft 6 in, 102 in, 72 ft.
HEIGHT_CM = 411
WIDTH_CM = 259
LENGTH_CM = 2195
AXLE_COUNT = 5
TRAILER_COUNT = 1

# Cargo pounds are added to the empty combination. Rated gross stays 80,000 lb.
EMPTY_WEIGHT_LB = 35_000
GROSS_WEIGHT_LB = 80_000
POUND_TO_KILOGRAM = 0.45359237


@dataclass(frozen=True)
class TruckRoute:
    points: tuple[tuple[float, float], ...]
    length_m: int
    duration_s: int
    departure: datetime
    arrival: datetime
    # Each pair is one HERE section: length in meters, then duration in seconds.
    sections: tuple[tuple[int, int], ...]


def truck_routes(
    origin: tuple[float, float],
    destination: tuple[float, float],
    cargo_weight_lb: int,
    routing_mode: str,
    depart_at: datetime,
) -> list[TruckRoute]:
    """One truck calculation. `routing_mode` is `fast` or `short`.

    `depart_at` is the driver's departure. HERE times the route from then.
    `departure` and `arrival` on each result are the times HERE returned.
    """
    if routing_mode not in ROUTING_MODES:
        raise ValueError("routing_mode must be 'fast' or 'short'")
    if isinstance(cargo_weight_lb, bool) or not isinstance(cargo_weight_lb, int):
        raise TypeError("cargo_weight_lb must be an integer number of pounds")
    if cargo_weight_lb < 0:
        raise ValueError("cargo_weight_lb must be zero or greater")
    if depart_at.tzinfo is None or depart_at.tzinfo.utcoffset(depart_at) is None:
        raise ValueError("depart_at must be timezone-aware")

    current_lb = EMPTY_WEIGHT_LB + cargo_weight_lb
    payload = get_json(
        ROUTES_URL,
        [
            ("transportMode", "truck"),
            ("routingMode", routing_mode),
            ("alternatives", str(ALTERNATIVES)),
            ("origin", _waypoint(origin)),
            ("destination", _waypoint(destination)),
            ("return", "polyline,summary"),
            ("departureTime", depart_at.isoformat()),
            ("vehicle[height]", str(HEIGHT_CM)),
            ("vehicle[width]", str(WIDTH_CM)),
            ("vehicle[length]", str(LENGTH_CM)),
            ("vehicle[axleCount]", str(AXLE_COUNT)),
            ("vehicle[trailerCount]", str(TRAILER_COUNT)),
            ("vehicle[currentWeight]", str(_kilograms(current_lb))),
            ("vehicle[grossWeight]", str(_kilograms(GROSS_WEIGHT_LB))),
            ("apiKey", api_key()),
        ],
    )
    return [_route(route) for route in _routes(payload)]


def _kilograms(pounds: int) -> int:
    return round(pounds * POUND_TO_KILOGRAM)


def _waypoint(point: tuple[float, float]) -> str:
    latitude, longitude = point
    return f"{latitude},{longitude}"


def _routes(payload: dict[str, Any]) -> list[object]:
    found = payload.get("routes")
    if not isinstance(found, list):
        raise VendorError("Vendor response was missing required fields")
    return found


def _route(route: object) -> TruckRoute:
    if not isinstance(route, dict):
        raise VendorError("Vendor response was missing required fields")
    sections = route.get("sections")
    if not isinstance(sections, list) or not sections:
        raise VendorError("Vendor response was missing required fields")
    length_m = 0
    duration_s = 0
    spans: list[tuple[int, int]] = []
    parts: list[list[tuple[float, float]]] = []
    for section in sections:
        if not isinstance(section, dict):
            raise VendorError("Vendor response was missing required fields")
        summary = section.get("summary")
        if not isinstance(summary, dict):
            raise VendorError("Vendor response was missing required fields")
        section_length = _whole_number(summary.get("length"))
        section_duration = _whole_number(summary.get("duration"))
        length_m += section_length
        duration_s += section_duration
        spans.append((section_length, section_duration))
        parts.append(_decode(section.get("polyline")))
    return TruckRoute(
        points=_join(parts),
        length_m=length_m,
        duration_s=duration_s,
        departure=_time(sections[0], "departure"),
        arrival=_time(sections[-1], "arrival"),
        sections=tuple(spans),
    )


def _whole_number(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise VendorError("Vendor response was missing required fields")
    return value


def _decode(encoded: object) -> list[tuple[float, float]]:
    if not isinstance(encoded, str) or not encoded:
        raise VendorError("Vendor response was missing required fields")
    try:
        decoded = flexpolyline.decode(encoded)
    except (ValueError, TypeError, IndexError) as exc:
        raise VendorError("Vendor response was missing required fields") from exc
    points = [(float(point[0]), float(point[1])) for point in decoded]
    if not points:
        raise VendorError("Vendor response was missing required fields")
    return points


def _join(
    parts: list[list[tuple[float, float]]],
) -> tuple[tuple[float, float], ...]:
    joined: list[tuple[float, float]] = []
    for part in parts:
        if joined and joined[-1] == part[0]:
            joined.extend(part[1:])
        else:
            joined.extend(part)
    if not joined:
        raise VendorError("Vendor response was missing required fields")
    return tuple(joined)


def _time(section: object, which: str) -> datetime:
    if not isinstance(section, dict):
        raise VendorError("Vendor response was missing required fields")
    node = section.get(which)
    if not isinstance(node, dict) or not isinstance(node.get("time"), str):
        raise VendorError("Vendor response was missing required fields")
    try:
        parsed = datetime.fromisoformat(node["time"])
    except ValueError as exc:
        raise VendorError("Vendor response was missing required fields") from exc
    if parsed.tzinfo is None or parsed.tzinfo.utcoffset(parsed) is None:
        raise VendorError("Vendor response was missing required fields")
    return parsed
