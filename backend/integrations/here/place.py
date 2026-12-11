"""A positioned HERE result, stripped of vendor field names."""

from dataclasses import dataclass
from typing import Any

from integrations.http import VendorError


@dataclass(frozen=True)
class Place:
    label: str
    latitude: float
    longitude: float


def place_from_item(item: object) -> Place | None:
    """Build a place from one HERE item. None when the item has no position."""
    if not isinstance(item, dict):
        raise VendorError("Vendor response was missing required fields")
    if item.get("position") is None:
        return None
    position = item["position"]
    title = item.get("title")
    if not isinstance(position, dict) or not isinstance(title, str) or not title:
        raise VendorError("Vendor response was missing required fields")
    return Place(
        label=title,
        latitude=_coordinate(position.get("lat")),
        longitude=_coordinate(position.get("lng")),
    )


def items(payload: dict[str, Any]) -> list[object]:
    found = payload.get("items")
    if not isinstance(found, list):
        raise VendorError("Vendor response was missing required fields")
    return found


def _coordinate(value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise VendorError("Vendor response was missing required fields")
    return float(value)
