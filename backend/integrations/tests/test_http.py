import httpx
import pytest

from integrations.http import VendorError, get_json


def test_busy_vendor_waits_longer_each_time(monkeypatch):
    waits: list[float] = []
    calls = 0
    monkeypatch.setattr("integrations.http._sleep", waits.append)

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls < 3:
            return httpx.Response(503, json={"reason": "unavailable"})
        return httpx.Response(200, json={"ok": True})

    _install(monkeypatch, handler)

    assert get_json("https://vendor.test/item", []) == {"ok": True}
    assert calls == 3
    assert waits == [0.25, 0.5]


def test_network_error_retries_once(monkeypatch):
    calls = 0
    monkeypatch.setattr("integrations.http._sleep", lambda seconds: None)

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise httpx.ConnectError("down")
        return httpx.Response(200, json={"ok": True})

    _install(monkeypatch, handler)

    assert get_json("https://vendor.test/item", []) == {"ok": True}
    assert calls == 2


def test_second_network_error_is_not_retried(monkeypatch):
    calls = 0
    monkeypatch.setattr("integrations.http._sleep", lambda seconds: None)

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        raise httpx.ConnectError("down")

    _install(monkeypatch, handler)

    with pytest.raises(VendorError, match="Vendor request failed"):
        get_json("https://vendor.test/item", [])

    assert calls == 2


def test_one_client_is_reused(monkeypatch):
    created = 0

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"ok": True})

    transport = httpx.MockTransport(handler)

    class Client(httpx.Client):
        def __init__(self, *args, **kwargs):
            nonlocal created
            created += 1
            kwargs["transport"] = transport
            super().__init__(*args, **kwargs)

    monkeypatch.setattr("integrations.http.httpx.Client", Client)

    get_json("https://vendor.test/one", [])
    get_json("https://vendor.test/two", [])

    assert created == 1


def _install(monkeypatch, handler) -> None:
    transport = httpx.MockTransport(handler)

    class Client(httpx.Client):
        def __init__(self, *args, **kwargs):
            kwargs["transport"] = transport
            super().__init__(*args, **kwargs)

    monkeypatch.setattr("integrations.http.httpx.Client", Client)
