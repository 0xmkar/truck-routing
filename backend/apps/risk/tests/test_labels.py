import pytest

from apps.risk.services import label


@pytest.mark.parametrize(
    ("wind", "expected"),
    [
        (24.999, "low"),
        (25, "moderate"),
        (34.999, "moderate"),
        (35, "high"),
        (44.999, "high"),
        (45, "severe"),
        (54.999, "severe"),
        (55, "no-travel"),
        (70, "no-travel"),
    ],
)
def test_wind_band_edges(wind, expected):
    assert label(wind, None, None, 0) == expected


@pytest.mark.parametrize(
    ("rain", "expected"),
    [
        (0.099, "low"),
        (0.10, "moderate"),
        (0.249, "moderate"),
        (0.25, "high"),
        (0.499, "high"),
        (0.50, "severe"),
        (1.00, "severe"),
        (1.01, "no-travel"),
    ],
)
def test_rain_band_edges(rain, expected):
    assert label(None, rain, None, 0) == expected


@pytest.mark.parametrize(
    ("snow", "expected"),
    [
        (0.49, "low"),
        (0.5, "moderate"),
        (0.99, "moderate"),
        (1.0, "high"),
        (1.99, "high"),
        (2.0, "severe"),
        (3.0, "severe"),
        (3.01, "no-travel"),
    ],
)
def test_snow_band_edges(snow, expected):
    assert label(None, None, snow, 0) == expected


@pytest.mark.parametrize(
    ("wind", "load", "expected"),
    [
        (45, 30_000, "severe"),
        (45, 30_001, "no-travel"),
        (54.999, 30_001, "no-travel"),
        (35, 40_000, "high"),
        (35, 40_001, "severe"),
        (44.999, 40_001, "severe"),
        (55, 0, "no-travel"),
        (34.999, 80_000, "moderate"),
    ],
)
def test_load_overrides_apply_to_wind_only(wind, load, expected):
    assert label(wind, None, None, load) == expected


def test_heavy_load_does_not_change_rain_or_snow():
    assert label(None, 0.60, None, 50_000) == "severe"
    assert label(None, None, 2.5, 50_000) == "severe"


def test_worst_band_wins():
    assert label(10, 0.60, 0.1, 0) == "severe"
    assert label(60, 0.0, 0.0, 0) == "no-travel"
    assert label(10, 1.5, 0.1, 0) == "no-travel"


def test_missing_measurement_does_not_vote():
    assert label(None, 0.0, None, 0) == "low"


def test_all_missing_measurements_are_unknown():
    assert label(None, None, None, 40_001) == "unknown"


@pytest.mark.parametrize("load", [True, False, -1, 1.5, "1000"])
def test_load_must_be_whole_pounds(load):
    with pytest.raises(ValueError, match="load_lb"):
        label(10, 0, 0, load)
