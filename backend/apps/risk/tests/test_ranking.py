import pytest

from apps.risk.services import recommend, summary


def test_average_is_mile_weighted_and_ignores_unknown_miles():
    scored = summary([(10.0, "low"), (30.0, "moderate"), (100.0, "unknown")])

    assert scored.low_mi == 10
    assert scored.moderate_mi == 30
    assert scored.unknown_mi == 100
    assert scored.severe_mi == 0
    assert scored.average_risk == pytest.approx((10 * 1 + 30 * 2) / 40)

    measured = summary([(10.0, "low"), (30.0, "moderate")])
    heavier_moderate = summary([(40.0, "moderate")])
    assert recommend([(100, measured), (100, heavier_moderate)]) == 0


def test_no_travel_miles_rank_ahead_of_severe_miles():
    no_travel = (100, summary([(1.0, "no-travel")]))
    severe = (100, summary([(50.0, "severe")]))

    assert recommend([no_travel, severe]) == 1


def test_fewer_severe_miles_win():
    more = (100, summary([(20.0, "severe")]))
    less = (100, summary([(5.0, "severe")]))

    assert recommend([more, less]) == 1


def test_fewer_high_miles_win_before_the_average():
    some_high = (100, summary([(5.0, "high"), (5.0, "low")]))
    none_high = (100, summary([(10.0, "moderate")]))

    assert recommend([some_high, none_high]) == 1


def test_unknown_miles_lose_to_a_fully_measured_route():
    partial = (100, summary([(10.0, "low"), (500.0, "unknown")]))
    measured = (100, summary([(510.0, "moderate")]))

    assert recommend([partial, measured]) == 1


def test_missing_average_sorts_worse_than_a_measured_route():
    unknown = (100, summary([(10.0, "unknown")]))
    measured = (9_999, summary([(10.0, "low")]))

    assert unknown[1].average_risk is None
    assert recommend([unknown, measured]) == 1


def test_shorter_duration_breaks_a_risk_tie():
    slow = (500, summary([(10.0, "low")]))
    fast = (100, summary([(10.0, "low")]))

    assert recommend([slow, fast]) == 1


def test_ties_keep_the_earlier_route():
    route = (100, summary([(10.0, "moderate")]))

    assert recommend([route, route, route]) == 0


def test_zero_miles_do_not_change_the_average():
    scored = summary([(0.0, "no-travel"), (10.0, "low")])

    assert scored.no_travel_mi == 0
    assert scored.average_risk == pytest.approx(1)


def test_unrecognized_label_is_rejected():
    with pytest.raises(ValueError, match="not recognized"):
        summary([(1.0, "NoTravel")])


def test_negative_miles_are_rejected():
    with pytest.raises(ValueError, match="miles"):
        summary([(-1.0, "low")])
