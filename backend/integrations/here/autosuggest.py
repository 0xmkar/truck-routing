"""Partial address suggestions. HERE Autosuggest only."""

from integrations.here.auth import api_key
from integrations.here.place import Place, items, place_from_item
from integrations.http import get_json

SUGGEST_URL = "https://autosuggest.search.hereapi.com/v1/autosuggest"
# Lower 48, slightly padded. Alaska and Hawaii are outside this box.
CONTINENTAL_US_BBOX = "bbox:-125.0,24.0,-66.5,49.5"
RESULT_LIMIT = 5
FETCH_LIMIT = 20


def suggest(query: str) -> list[Place]:
    """Up to five positioned suggestions, in HERE's order."""
    payload = get_json(
        SUGGEST_URL,
        [
            ("q", query),
            ("limit", str(FETCH_LIMIT)),
            ("in", CONTINENTAL_US_BBOX),
            ("in", "countryCode:USA"),
            ("apiKey", api_key()),
        ],
    )
    places: list[Place] = []
    for item in items(payload):
        place = place_from_item(item)
        if place is None:
            continue
        places.append(place)
        if len(places) == RESULT_LIMIT:
            break
    return places
