import httpx
import pytest

from integrations.here.geocoding import geocode
from integrations.http import VendorError


def test_geocode_returns_the_best_us_match(here_key, mock_here):
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "geocode.search.hereapi.com"
        assert request.url.path == "/v1/geocode"
        assert request.url.params["q"] == "Chicago, IL"
        assert request.url.params["limit"] == "1"
        assert request.url.params["in"] == "countryCode:USA"
        assert request.url.params["apiKey"] == "test-key"
        return httpx.Response(
            200,
            json={
                "items": [
                    {
                        "title": "Chicago, IL, United States",
                        "position": {"lat": 41.88, "lng": -87.63},
                    }
                ]
            },
        )

    mock_here(handler)

    place = geocode("Chicago, IL")

    assert place is not None
    assert place.label == "Chicago, IL, United States"
    assert place.latitude == 41.88
    assert place.longitude == -87.63


def test_geocode_returns_none_when_here_has_no_items(here_key, mock_here):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"items": []})

    mock_here(handler)

    assert geocode("nowhere") is None


def test_missing_api_key_raises_before_any_request(monkeypatch, mock_here):
    monkeypatch.delenv("HERE_API_KEY", raising=False)
    called = False

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal called
        called = True
        return httpx.Response(200, json={"items": []})

    mock_here(handler)

    with pytest.raises(VendorError, match="HERE_API_KEY"):
        geocode("Chicago, IL")

    assert called is False


def test_503_is_retried(here_key, mock_here):
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(503, json={"title": "unavailable"})
        return httpx.Response(200, json={"items": []})

    mock_here(handler)

    assert geocode("Chicago, IL") is None
    assert calls == 2


def test_400_is_not_retried(here_key, mock_here):
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(400, json={"title": "bad request"})

    mock_here(handler)

    with pytest.raises(VendorError) as raised:
        geocode("Chicago, IL")

    assert raised.value.status_code == 400
    assert calls == 1
