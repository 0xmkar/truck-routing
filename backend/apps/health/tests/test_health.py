import pytest
from django.conf import settings

EXPECTED_BODY = {"status": "ok", "service": "truck-routing-api"}


def test_api_requires_authentication_by_default():
    assert settings.REST_FRAMEWORK["DEFAULT_PERMISSION_CLASSES"] == [
        "rest_framework.permissions.IsAuthenticated",
    ]


@pytest.mark.django_db
def test_health_is_public_and_issues_no_queries(api_client, django_assert_num_queries):
    with django_assert_num_queries(0):
        response = api_client.get("/health/")

    assert response.status_code == 200
    assert response.json() == EXPECTED_BODY
    assert response["Content-Type"].startswith("application/json")


@pytest.mark.django_db
@pytest.mark.parametrize("method", ["post", "put", "patch", "delete"])
def test_health_rejects_other_methods(api_client, method):
    response = getattr(api_client, method)("/health/", format="json")

    assert response.status_code == 405
