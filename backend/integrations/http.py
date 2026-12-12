"""Shared timeouts and retries for vendor clients."""

import time
from collections.abc import Sequence
from typing import Any

import httpx

TIMEOUT_SECONDS = 15.0
ATTEMPTS = 3
_BACKOFF_SECONDS = 0.25


class VendorError(Exception):
    """A vendor call failed, or its payload was missing required fields."""

    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


def get_json(url: str, params: Sequence[tuple[str, str]]) -> dict[str, Any]:
    """GET a JSON object.

    Retry twice on 429 and 5xx, waiting longer each time. Do not retry other
    4xx. A network error on the first attempt may retry once.
    """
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


_clients: dict[type[httpx.Client], httpx.Client] = {}


def _read_json(
    url: str,
    params: Sequence[tuple[str, str]],
) -> tuple[httpx.Response, dict[str, Any] | list[dict[str, Any]]]:
    response = _request(_shared_client(), url, list(params))
    return response, _json_body(response)


def _shared_client() -> httpx.Client:
    factory = httpx.Client
    client = _clients.get(factory)
    if client is None or client.is_closed:
        client = factory(timeout=TIMEOUT_SECONDS)
        _clients[factory] = client
    return client


def _request(
    client: httpx.Client,
    url: str,
    params: list[tuple[str, str]],
) -> httpx.Response:
    status: int | None = None
    attempt = 0
    while attempt < ATTEMPTS:
        try:
            response = client.get(url, params=params)
        except httpx.HTTPError as exc:
            if attempt != 0:
                raise VendorError("Vendor request failed") from exc
            _sleep(_backoff(attempt))
            attempt += 1
            continue
        if response.is_success:
            return response
        status = response.status_code
        retryable = status == 429 or status >= 500
        if not retryable or attempt == ATTEMPTS - 1:
            break
        _sleep(_backoff(attempt))
        attempt += 1
    raise VendorError("Vendor request failed", status_code=status)


def _backoff(attempt: int) -> float:
    return _BACKOFF_SECONDS * (2**attempt)


def _sleep(seconds: float) -> None:
    time.sleep(seconds)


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
