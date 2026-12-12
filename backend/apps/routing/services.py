"""Checkpoint spacing, ETAs, and the road each checkpoint owns. No HTTP."""

import math
from dataclasses import dataclass
from datetime import datetime, timedelta

from integrations.here.routing import TruckRoute

# International mile, in meters. Same mile used to convert Open-Meteo wind.
METERS_PER_MILE = 1609.344
EARTH_RADIUS_M = 6_371_000.0
SPACINGS = (10, 25, 50)
_METER_IN_MILES = 1 / METERS_PER_MILE


@dataclass(frozen=True)
class Checkpoint:
    latitude: float
    longitude: float
    distance_mi: float
    arrival: datetime


@dataclass(frozen=True)
class SampledRoute:
    spacing_mi: int
    checkpoints: tuple[Checkpoint, ...]


@dataclass(frozen=True)
class OwnedSegment:
    miles: float
    points: tuple[tuple[float, float], ...]


# About one screen pixel at zoom 11 over the continental United States.
_DISPLAY_TOLERANCE_M = 50.0


def simplify_for_display(route: TruckRoute) -> TruckRoute:
    """Drop vertices the map cannot show at zoom 11.

    `length_m`, `duration_s`, and `sections` stay on the HERE values, so mile
    markers and ETAs do not follow the shortened line.
    """
    points = _simplify(route.points, _DISPLAY_TOLERANCE_M)
    if points == route.points:
        return route
    return TruckRoute(
        points=points,
        length_m=route.length_m,
        duration_s=route.duration_s,
        departure=route.departure,
        arrival=route.arrival,
        sections=route.sections,
    )


def spacing_for_miles(length_miles: float) -> int:
    """10 under 100 miles, 25 from 100 through 300, and 50 above 300."""
    miles = _real_miles(length_miles)
    if miles < 0:
        raise ValueError("length must be zero or greater")
    if miles < 100:
        return 10
    if miles <= 300:
        return 25
    return 50


def checkpoints(
    route: TruckRoute,
    depart_at: datetime,
    spacing_miles: int | None = None,
    start_mi: float = 0,
    end_mi: float | None = None,
) -> SampledRoute:
    """Sample `route` at 10, 25, or 50 miles.

    `depart_at` is the driver's departure. Arrival time walks each section's
    length and duration. Omit `spacing_miles` to choose it from the span.
    `start_mi` and `end_mi` limit the sample to part of the route.
    """
    if depart_at.tzinfo is None or depart_at.tzinfo.utcoffset(depart_at) is None:
        raise ValueError("depart_at must be timezone-aware")
    if not route.points:
        raise ValueError("route has no points")

    length_mi = route.length_m / METERS_PER_MILE
    start, end = _span(start_mi, end_mi, length_mi)
    spacing = (
        spacing_for_miles(end - start)
        if spacing_miles is None
        else _explicit_spacing(spacing_miles)
    )
    if route.length_m == 0 or len(route.points) == 1:
        latitude, longitude = route.points[0]
        return SampledRoute(
            spacing_mi=spacing,
            checkpoints=(Checkpoint(latitude, longitude, 0.0, depart_at),),
        )

    cumulative = _cumulative_meters(route)
    samples = tuple(
        _checkpoint(route, depart_at, cumulative, distance_mi)
        for distance_mi in _targets(start, end, spacing)
    )
    return SampledRoute(spacing_mi=spacing, checkpoints=samples)


def checkpoint_segments(
    route: TruckRoute,
    sampled: SampledRoute,
) -> tuple[OwnedSegment, ...]:
    """The road each checkpoint stands for, in checkpoint order.

    The first checkpoint owns no miles and an empty cut. Every later
    checkpoint owns the miles since the previous one, and the vertices
    between those distances, including both endpoints.
    """
    if not route.points:
        raise ValueError("route has no points")
    if not sampled.checkpoints:
        raise ValueError("sampled route has no checkpoints")

    cumulative = _cumulative_meters(route)
    owned: list[OwnedSegment] = []
    previous: Checkpoint | None = None
    for checkpoint in sampled.checkpoints:
        if previous is None:
            owned.append(OwnedSegment(0.0, ()))
            previous = checkpoint
            continue
        miles = checkpoint.distance_mi - previous.distance_mi
        if miles < -_METER_IN_MILES:
            raise ValueError("checkpoint distances go backwards")
        owned.append(
            OwnedSegment(
                max(0.0, miles),
                _cut(
                    route.points,
                    cumulative,
                    previous.distance_mi,
                    checkpoint.distance_mi,
                ),
            )
        )
        previous = checkpoint
    return tuple(owned)


def _explicit_spacing(spacing_miles: object) -> int:
    if (
        isinstance(spacing_miles, bool)
        or not isinstance(spacing_miles, int)
        or spacing_miles not in SPACINGS
    ):
        raise ValueError("spacing_miles must be 10, 25, or 50")
    return spacing_miles


def _span(
    start_mi: object,
    end_mi: object,
    length_mi: float,
) -> tuple[float, float]:
    start = _real_miles(start_mi)
    end = length_mi if end_mi is None else _real_miles(end_mi)
    if start < -_METER_IN_MILES or end < start or end > length_mi + _METER_IN_MILES:
        raise ValueError("mile span is outside the route")
    return max(0.0, start), min(length_mi, end)


def _real_miles(value: object) -> float:
    if (
        isinstance(value, bool)
        or not isinstance(value, int | float)
        or not math.isfinite(value)
    ):
        raise ValueError("miles must be a real number")
    return float(value)


def _targets(start_mi: float, end_mi: float, spacing: int) -> list[float]:
    if end_mi - start_mi <= _METER_IN_MILES:
        return [start_mi]
    targets = [start_mi]
    marker = start_mi + spacing
    while marker < end_mi - _METER_IN_MILES:
        targets.append(marker)
        marker += spacing
    if end_mi - targets[-1] <= _METER_IN_MILES:
        targets[-1] = end_mi
    else:
        targets.append(end_mi)
    return targets


def _checkpoint(
    route: TruckRoute,
    depart_at: datetime,
    cumulative: list[float],
    distance_mi: float,
) -> Checkpoint:
    target_m = distance_mi * METERS_PER_MILE
    latitude, longitude = _locate(route.points, cumulative, target_m)
    return Checkpoint(
        latitude=latitude,
        longitude=longitude,
        distance_mi=distance_mi,
        arrival=_arrival(depart_at, route, distance_mi),
    )


def _arrival(depart_at: datetime, route: TruckRoute, distance_mi: float) -> datetime:
    """Time at `distance_mi` by walking section length and duration.

    The last meter snaps to the full duration. A target inside a section takes
    that section's share of its own duration, so a slow section is not averaged
    with a fast one.
    """
    target_m = distance_mi * METERS_PER_MILE
    if target_m >= route.length_m - 1:
        return depart_at + timedelta(seconds=route.duration_s)
    if not route.sections:
        fraction = 0.0 if route.length_m == 0 else target_m / route.length_m
        return depart_at + timedelta(seconds=route.duration_s * fraction)
    covered = 0.0
    elapsed = 0.0
    for length_m, duration_s in route.sections:
        if length_m <= 0:
            elapsed += duration_s
            continue
        end_m = covered + length_m
        if target_m <= end_m:
            fraction = (target_m - covered) / length_m
            return depart_at + timedelta(seconds=elapsed + duration_s * fraction)
        covered = end_m
        elapsed += duration_s
    return depart_at + timedelta(seconds=route.duration_s)


def _cumulative_meters(route: TruckRoute) -> list[float]:
    points = route.points
    raw = [
        _haversine_m(start, end) for start, end in zip(points, points[1:], strict=False)
    ]
    total = sum(raw)
    if total == 0:
        return [0.0] * len(points)
    scale = route.length_m / total
    cumulative = [0.0]
    for segment in raw:
        cumulative.append(cumulative[-1] + segment * scale)
    cumulative[-1] = float(route.length_m)
    return cumulative


def _locate(
    points: tuple[tuple[float, float], ...],
    cumulative: list[float],
    target_m: float,
) -> tuple[float, float]:
    if target_m <= 0:
        return points[0]
    for index in range(1, len(cumulative)):
        if cumulative[index] + 1e-6 < target_m:
            continue
        start_m = cumulative[index - 1]
        end_m = cumulative[index]
        span = end_m - start_m
        if span <= 0:
            return points[index]
        fraction = min(1.0, max(0.0, (target_m - start_m) / span))
        lat1, lon1 = points[index - 1]
        lat2, lon2 = points[index]
        return (
            lat1 + (lat2 - lat1) * fraction,
            lon1 + (lon2 - lon1) * fraction,
        )
    return points[-1]


def _cut(
    points: tuple[tuple[float, float], ...],
    cumulative: list[float],
    start_mi: float,
    end_mi: float,
) -> tuple[tuple[float, float], ...]:
    start_m = start_mi * METERS_PER_MILE
    end_m = end_mi * METERS_PER_MILE
    middle = [
        point
        for point, distance in zip(points, cumulative, strict=True)
        if start_m + 1e-6 < distance < end_m - 1e-6
    ]
    return _dedupe(
        (
            _locate(points, cumulative, start_m),
            *middle,
            _locate(points, cumulative, end_m),
        )
    )


def _dedupe(
    points: tuple[tuple[float, float], ...],
) -> tuple[tuple[float, float], ...]:
    kept: list[tuple[float, float]] = []
    for point in points:
        if not kept or kept[-1] != point:
            kept.append(point)
    return tuple(kept)


def _simplify(
    points: tuple[tuple[float, float], ...],
    tolerance_m: float,
) -> tuple[tuple[float, float], ...]:
    if len(points) <= 2:
        return points
    keep = [False] * len(points)
    keep[0] = True
    keep[-1] = True
    stack = [(0, len(points) - 1)]
    while stack:
        start, end = stack.pop()
        worst = -1
        worst_distance = tolerance_m
        for index in range(start + 1, end):
            distance = _perpendicular_m(points[start], points[end], points[index])
            if distance > worst_distance:
                worst_distance = distance
                worst = index
        if worst >= 0:
            keep[worst] = True
            stack.append((start, worst))
            stack.append((worst, end))
    return tuple(point for point, kept in zip(points, keep, strict=True) if kept)


def _perpendicular_m(
    start: tuple[float, float],
    end: tuple[float, float],
    point: tuple[float, float],
) -> float:
    lat0 = math.radians(start[0])
    east = math.radians(end[1] - start[1]) * math.cos(lat0) * EARTH_RADIUS_M
    north = math.radians(end[0] - start[0]) * EARTH_RADIUS_M
    point_east = math.radians(point[1] - start[1]) * math.cos(lat0) * EARTH_RADIUS_M
    point_north = math.radians(point[0] - start[0]) * EARTH_RADIUS_M
    length = math.hypot(east, north)
    if length == 0:
        return math.hypot(point_east, point_north)
    return abs(east * point_north - north * point_east) / length


def _haversine_m(
    start: tuple[float, float],
    end: tuple[float, float],
) -> float:
    lat1, lon1 = start
    lat2, lon2 = end
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    half = (
        math.sin(dphi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    )
    return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(min(1.0, max(0.0, half))))
