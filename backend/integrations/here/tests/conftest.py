import httpx
import pytest


@pytest.fixture
def here_key(monkeypatch):
    monkeypatch.setenv("HERE_API_KEY", "test-key")


@pytest.fixture
def mock_here(monkeypatch):
    def install(handler):
        transport = httpx.MockTransport(handler)

        class Client(httpx.Client):
            def __init__(self, *args, **kwargs):
                kwargs["transport"] = transport
                super().__init__(*args, **kwargs)

        monkeypatch.setattr("integrations.http.httpx.Client", Client)

    return install
