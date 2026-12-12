from datetime import UTC, datetime, timedelta

import pytest

from apps.routing.services import (
    checkpoint_segments,
    checkpoints,
    simplify_for_display,
    spacing_for_miles,
)
from integrations.here.routing import TruckRoute

DEPART = datetime(2026, 6, 1, 12, tzinfo=UTC)
METERS_PER_MILE = 1609.344
UNDER_100_M = int(100 * METERS_PER_MILE) - 1
AT_LEAST_100_M = int(100 * METERS_PER_MILE) + 1
UNDER_300_M = int(300 * METERS_PER_MILE)
OVER_300_M = int(300 * METERS_PER_MILE) + 1
AT_LEAST_50_M = int(50 * METERS_PER_MILE) + 1
AT_LEAST_400_M = int(400 * METERS_PER_MILE) + 1


@pytest.mark.parametrize(
    ("miles", "spacing"),
    [(99.9, 10), (100, 25), (300, 25), (300.1, 50)],
)
def test_spacing_bands(miles, spacing):
    assert spacing_for_miles(miles) == spacing


@pytest.mark.parametrize(
    ("length_m", "spacing"),
    [
        (UNDER_100_M, 10),
        (AT_LEAST_100_M, 25),
        (UNDER_300_M, 25),
        (OVER_300_M, 50),
    ],
)
def test_route_length_selects_spacing(length_m, spacing):
    assert checkpoints(_route(length_m), DEPART).spacing_mi == spacing


def test_explicit_spacing_overrides_the_length():
    sampled = checkpoints(_route(AT_LEAST_50_M), DEPART, spacing_miles=50)

    assert sampled.spacing_mi == 50
    assert len(sampled.checkpoints) == 2


def test_rejected_spacing():
    with pytest.raises(ValueError, match="10, 25, or 50"):
        checkpoints(_route(1_000), DEPART, spacing_miles=15)


def test_short_route_keeps_the_ends_only():
    route = _route(round(5 * METERS_PER_MILE), duration_s=1_800)
    sampled = checkpoints(route, DEPART)

    assert sampled.spacing_mi == 10
    assert len(sampled.checkpoints) == 2
    assert sampled.checkpoints[0].latitude == 40
    assert sampled.checkpoints[0].arrival == DEPART
    assert sampled.checkpoints[1].latitude == pytest.approx(41)
    assert sampled.checkpoints[1].arrival == DEPART + timedelta(seconds=1_800)


def test_arrivals_follow_distance():
    route = _route(round(30 * METERS_PER_MILE), duration_s=3_000)
    sampled = checkpoints(route, DEPART, spacing_miles=10)
    middle = sampled.checkpoints[1]

    assert middle.distance_mi == 10
    elapsed = (middle.arrival - DEPART).total_seconds()
    assert elapsed == pytest.approx(3_000 * (10 * METERS_PER_MILE) / route.length_m)
    fraction = (10 * METERS_PER_MILE) / route.length_m
    assert middle.latitude == pytest.approx(40 + fraction)
    assert sampled.checkpoints[-1].arrival == DEPART + timedelta(seconds=3_000)
    assert len(sampled.checkpoints) == 4


def test_exact_spacing_does_not_duplicate_the_end():
    route = _route(round(20 * METERS_PER_MILE), duration_s=2_000)
    sampled = checkpoints(route, DEPART, spacing_miles=10)

    assert len(sampled.checkpoints) == 3
    assert sampled.checkpoints[-1].latitude == pytest.approx(41)
    assert sampled.checkpoints[-1].arrival == DEPART + timedelta(seconds=2_000)


def test_visible_span_can_select_a_tighter_spacing():
    route = _route(AT_LEAST_400_M)
    sampled = checkpoints(route, DEPART, end_mi=80)

    assert checkpoints(route, DEPART).spacing_mi == 50
    assert sampled.spacing_mi == 10
    distances = [point.distance_mi for point in sampled.checkpoints]
    assert distances == list(range(0, 81, 10))
    assert sampled.checkpoints[-1].latitude != pytest.approx(41)


def test_naive_departure_is_rejected():
    with pytest.raises(ValueError, match="timezone-aware"):
        checkpoints(_route(1_000), datetime(2026, 6, 1, 12))


def test_midpoint_uses_the_section_duration():
    half = round(10 * METERS_PER_MILE)
    route = TruckRoute(
        points=((40.0, -100.0), (41.0, -100.0)),
        length_m=half * 2,
        duration_s=400,
        departure=DEPART,
        arrival=DEPART + timedelta(seconds=400),
        sections=((half, 100), (half, 300)),
    )

    sampled = checkpoints(route, DEPART, spacing_miles=10)
    elapsed = (sampled.checkpoints[1].arrival - DEPART).total_seconds()

    assert sampled.checkpoints[1].distance_mi == 10
    assert elapsed == pytest.approx(100, abs=0.05)
    assert abs(elapsed - 200) > 50
    assert sampled.checkpoints[-1].arrival == DEPART + timedelta(seconds=400)


def test_empty_polyline_is_rejected():
    route = TruckRoute(
        points=(),
        length_m=1_000,
        duration_s=60,
        departure=DEPART,
        arrival=DEPART,
        sections=((1_000, 60),),
    )

    with pytest.raises(ValueError, match="no points"):
        checkpoints(route, DEPART)


def test_span_outside_the_route_is_rejected():
    with pytest.raises(ValueError, match="outside the route"):
        checkpoints(_route(round(METERS_PER_MILE)), DEPART, end_mi=50)


def test_zero_length_route_is_one_checkpoint():
    sampled = checkpoints(_route(0, duration_s=100), DEPART)

    assert len(sampled.checkpoints) == 1
    assert sampled.checkpoints[0].arrival == DEPART
    assert sampled.checkpoints[0].distance_mi == 0


def test_owned_miles_sum_to_the_route_and_meet_at_checkpoints():
    route = _route(round(30 * METERS_PER_MILE), duration_s=3_000)
    sampled = checkpoints(route, DEPART, spacing_miles=10)
    owned = checkpoint_segments(route, sampled)

    assert owned[0].miles == 0
    assert owned[0].points == ()
    assert sum(segment.miles for segment in owned) == pytest.approx(
        route.length_m / METERS_PER_MILE
    )
    for previous, segment, checkpoint in zip(
        sampled.checkpoints[:-1],
        owned[1:],
        sampled.checkpoints[1:],
        strict=True,
    ):
        assert segment.points[0] == (previous.latitude, previous.longitude)
        assert segment.points[-1] == (checkpoint.latitude, checkpoint.longitude)
        assert segment.miles == pytest.approx(
            checkpoint.distance_mi - previous.distance_mi
        )


def test_owned_segment_keeps_vertices_between_checkpoints():
    length_m = round(30 * METERS_PER_MILE)
    route = TruckRoute(
        points=(
            (40.0, -100.0),
            (40.4, -100.0),
            (40.8, -100.0),
            (41.0, -100.0),
        ),
        length_m=length_m,
        duration_s=3_000,
        departure=DEPART,
        arrival=DEPART + timedelta(seconds=3_000),
        sections=((length_m, 3_000),),
    )
    owned = checkpoint_segments(route, checkpoints(route, DEPART, spacing_miles=10))

    assert (40.4, -100.0) in owned[2].points
    assert (40.8, -100.0) in owned[3].points
    assert (40.4, -100.0) not in owned[1].points


def test_dense_straight_line_collapses_and_miles_stay_official():
    length_m = round(30 * METERS_PER_MILE)
    points = tuple((40.0 + index * 0.01, -100.0) for index in range(31))
    route = TruckRoute(
        points=points,
        length_m=length_m,
        duration_s=3_000,
        departure=DEPART,
        arrival=DEPART + timedelta(seconds=3_000),
        sections=((length_m, 3_000),),
    )

    drawn = simplify_for_display(route)
    sampled = checkpoints(drawn, DEPART, spacing_miles=10)
    owned = checkpoint_segments(drawn, sampled)

    assert drawn.points == (points[0], points[-1])
    assert drawn.length_m == length_m
    assert drawn.duration_s == route.duration_s
    assert drawn.sections == route.sections
    assert sampled.checkpoints[-1].arrival == DEPART + timedelta(seconds=3_000)
    assert sum(segment.miles for segment in owned) == pytest.approx(
        length_m / METERS_PER_MILE
    )


def test_zero_length_route_owns_an_empty_segment():
    route = _route(0, duration_s=100)
    owned = checkpoint_segments(route, checkpoints(route, DEPART))

    assert len(owned) == 1
    assert owned[0].miles == 0
    assert owned[0].points == ()


def _route(length_m: int, duration_s: int = 3_600) -> TruckRoute:
    return TruckRoute(
        points=((40.0, -100.0), (41.0, -100.0)),
        length_m=length_m,
        duration_s=duration_s,
        departure=DEPART,
        arrival=DEPART + timedelta(seconds=duration_s),
        sections=((length_m, duration_s),),
    )
