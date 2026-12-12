import pytest
from rest_framework.test import APIClient

from apps.weather.services import clear_forecast_cache


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture(autouse=True)
def _fresh_forecast_cache():
    clear_forecast_cache()
    yield
    clear_forecast_cache()
