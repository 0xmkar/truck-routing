import httpx

from integrations.here.autosuggest import suggest


def test_suggest_keeps_five_positioned_results_in_order(here_key, mock_here):
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "autosuggest.search.hereapi.com"
        assert request.url.path == "/v1/autosuggest"
        assert request.url.params["q"] == "chic"
        assert request.url.params["limit"] == "20"
        assert request.url.params.get_list("in") == [
            "bbox:-125.0,24.0,-66.5,49.5",
            "countryCode:USA",
        ]
        assert request.url.params["apiKey"] == "test-key"
        return httpx.Response(
            200,
            json={
                "items": [
                    _item("A", 41.1, -87.1),
                    {"title": "chicago"},
                    _item("B", 41.2, -87.2),
                    _item("C", 41.3, -87.3),
                    _item("D", 41.4, -87.4),
                    _item("E", 41.5, -87.5),
                    _item("F", 41.6, -87.6),
                ]
            },
        )

    mock_here(handler)

    places = suggest("chic")

    assert [place.label for place in places] == ["A", "B", "C", "D", "E"]
    assert places[0].latitude == 41.1
    assert places[0].longitude == -87.1


def _item(label: str, latitude: float, longitude: float) -> dict:
    return {
        "title": label,
        "position": {"lat": latitude, "lng": longitude},
    }
