"""Weather thresholds, load rules, and route ranking. No HTTP and no vendor payloads."""

import math
from collections.abc import Sequence
from dataclasses import dataclass

NO_TRAVEL = "no-travel"
SEVERE = "severe"
HIGH = "high"
MODERATE = "moderate"
LOW = "low"
UNKNOWN = "unknown"

# Worst first. `min` on this order keeps the worst band.
_WORST_FIRST = (NO_TRAVEL, SEVERE, HIGH, MODERATE, LOW)
_RANK = {label: index for index, label in enumerate(_WORST_FIRST)}
_SCORES = {LOW: 1, MODERATE: 2, HIGH: 3, SEVERE: 4, NO_TRAVEL: 5}
_LABELS = frozenset((*_WORST_FIRST, UNKNOWN))


@dataclass(frozen=True)
class RiskSummary:
    no_travel_mi: float
    severe_mi: float
    high_mi: float
    moderate_mi: float
    low_mi: float
    unknown_mi: float
    average_risk: float | None


def label(
    wind_mph: object,
    rain_in: object,
    snow_in: object,
    load_lb: object,
) -> str:
    """Worst band for sustained wind, liquid rain, and snow at one load.

    A missing measurement does not vote. All three missing is `unknown`.
    Gusts are not an input. `load_lb` is cargo weight, not gross vehicle weight.
    """
    cargo = _load(load_lb)
    bands = [
        band
        for band in (
            _wind_band(_optional_measurement(wind_mph), cargo),
            _rain_band(_optional_measurement(rain_in)),
            _snow_band(_optional_measurement(snow_in)),
        )
        if band is not None
    ]
    if not bands:
        return UNKNOWN
    return min(bands, key=_RANK.__getitem__)


def summary(checkpoints: Sequence[tuple[float, str]]) -> RiskSummary:
    """Mile totals and the mile-weighted average. Unknown miles stay out of it.

    Each pair is owned miles and a label from `label`. The origin's zero miles
    do not move the totals.
    """
    totals = {name: 0.0 for name in _LABELS}
    weighted = 0.0
    counted = 0.0
    for miles, risk in checkpoints:
        distance = _miles(miles)
        if not isinstance(risk, str) or risk not in totals:
            raise ValueError("risk label is not recognized")
        totals[risk] += distance
        if risk != UNKNOWN and distance > 0:
            weighted += _SCORES[risk] * distance
            counted += distance
    average = None if counted == 0 else weighted / counted
    return RiskSummary(
        no_travel_mi=totals[NO_TRAVEL],
        severe_mi=totals[SEVERE],
        high_mi=totals[HIGH],
        moderate_mi=totals[MODERATE],
        low_mi=totals[LOW],
        unknown_mi=totals[UNKNOWN],
        average_risk=average,
    )


def recommend(routes: Sequence[tuple[int, RiskSummary]]) -> int:
    """Index of the safest route, in the order the routes were given.

    Fewest no-travel miles, then fewest severe, then fewest high, then fewest
    unknown, then lowest average, then shortest duration. A missing average
    sorts worse than any computed average. A tie keeps the earlier route.
    """
    if len(routes) == 0:
        raise ValueError("at least one route is required")
    order = sorted(
        range(len(routes)),
        key=lambda index: _rank_key(index, routes[index]),
    )
    return order[0]


def _wind_band(speed: float | None, load_lb: int) -> str | None:
    if speed is None:
        return None
    if speed < 25:
        return LOW
    if speed < 35:
        return MODERATE
    if speed < 45:
        if load_lb > 40_000:
            return SEVERE
        return HIGH
    if speed < 55:
        if load_lb > 30_000:
            return NO_TRAVEL
        return SEVERE
    return NO_TRAVEL


def _rain_band(amount: float | None) -> str | None:
    if amount is None:
        return None
    if amount < 0.10:
        return LOW
    if amount < 0.25:
        return MODERATE
    if amount < 0.50:
        return HIGH
    if amount <= 1.00:
        return SEVERE
    return NO_TRAVEL


def _snow_band(amount: float | None) -> str | None:
    if amount is None:
        return None
    if amount < 0.5:
        return LOW
    if amount < 1.0:
        return MODERATE
    if amount < 2.0:
        return HIGH
    if amount <= 3.0:
        return SEVERE
    return NO_TRAVEL


def _rank_key(index: int, route: tuple[int, RiskSummary]) -> tuple[object, ...]:
    duration, scored = route
    if not isinstance(scored, RiskSummary):
        raise ValueError("route risk summary is required")
    average = math.inf if scored.average_risk is None else scored.average_risk
    return (
        scored.no_travel_mi,
        scored.severe_mi,
        scored.high_mi,
        scored.unknown_mi,
        average,
        _duration(duration),
        index,
    )


def _optional_measurement(value: object) -> float | None:
    if value is None:
        return None
    return _measurement(value)


def _measurement(value: object) -> float:
    if (
        isinstance(value, bool)
        or not isinstance(value, int | float)
        or not math.isfinite(value)
    ):
        raise ValueError("weather measurement must be a real number")
    return float(value)


def _load(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(
            "load_lb must be a whole number of pounds, zero or greater",
        )
    return value


def _miles(value: object) -> float:
    if (
        isinstance(value, bool)
        or not isinstance(value, int | float)
        or not math.isfinite(value)
        or value < 0
    ):
        raise ValueError("miles must be zero or greater")
    return float(value)


def _duration(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError("duration must be a whole number of seconds")
    return value
