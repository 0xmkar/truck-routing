import httpx
import pytest


@pytest.fixture
def mock_open_meteo(monkeypatch):
    def install(handler):
        transport = httpx.MockTransport(handler)

        class Client(httpx.Client):
            def __init__(self, *args, **kwargs):
                kwargs["transport"] = transport
                super().__init__(*args, **kwargs)

        monkeypatch.setattr("integrations.http.httpx.Client", Client)

    return install
