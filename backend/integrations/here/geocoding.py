"""Address to coordinates. HERE Geocoding only."""

from integrations.here.auth import api_key
from integrations.here.place import Place, items, place_from_item
from integrations.http import VendorError, get_json

GEOCODE_URL = "https://geocode.search.hereapi.com/v1/geocode"


def geocode(query: str) -> Place | None:
    """Best US match for a full address string. None when HERE has no items."""
    payload = get_json(
        GEOCODE_URL,
        [
            ("q", query),
            ("limit", "1"),
            ("in", "countryCode:USA"),
            ("apiKey", api_key()),
        ],
    )
    found = items(payload)
    if not found:
        return None
    place = place_from_item(found[0])
    if place is None:
        raise VendorError("Vendor response was missing required fields")
    return place
