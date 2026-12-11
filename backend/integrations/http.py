"""Shared timeouts and retries for vendor clients."""

from collections.abc import Sequence
from typing import Any

import httpx

TIMEOUT_SECONDS = 15.0
ATTEMPTS = 3


class VendorError(Exception):
    """A vendor call failed, or its payload was missing required fields."""

    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


def get_json(url: str, params: Sequence[tuple[str, str]]) -> dict[str, Any]:
    """GET a JSON object. Retry twice on 429 and 5xx. Do not retry other 4xx."""
    response, body = _read_json(url, params)
    if not isinstance(body, dict):
        raise VendorError(
            "Vendor response was not a JSON object",
            status_code=response.status_code,
        )
    return body


def get_json_body(
    url: str,
    params: Sequence[tuple[str, str]],
) -> dict[str, Any] | list[dict[str, Any]]:
    """GET a JSON object or a list of objects. Same retries as `get_json`."""
    _, body = _read_json(url, params)
    return body


def _read_json(
    url: str,
    params: Sequence[tuple[str, str]],
) -> tuple[httpx.Response, dict[str, Any] | list[dict[str, Any]]]:
    with httpx.Client(timeout=TIMEOUT_SECONDS) as client:
        response = _request(client, url, list(params))
        return response, _json_body(response)


def _request(
    client: httpx.Client,
    url: str,
    params: list[tuple[str, str]],
) -> httpx.Response:
    status: int | None = None
    for attempt in range(ATTEMPTS):
        try:
            response = client.get(url, params=params)
        except httpx.HTTPError as exc:
            raise VendorError("Vendor request failed") from exc
        if response.is_success:
            return response
        status = response.status_code
        retryable = status == 429 or status >= 500
        if not retryable or attempt == ATTEMPTS - 1:
            break
    raise VendorError("Vendor request failed", status_code=status)


def _json_body(
    response: httpx.Response,
) -> dict[str, Any] | list[dict[str, Any]]:
    try:
        payload = response.json()
    except ValueError as exc:
        raise VendorError(
            "Vendor response was not JSON",
            status_code=response.status_code,
        ) from exc
    if isinstance(payload, dict):
        return payload
    if isinstance(payload, list) and all(isinstance(item, dict) for item in payload):
        return payload
    raise VendorError(
        "Vendor response was not a JSON object",
        status_code=response.status_code,
    )
