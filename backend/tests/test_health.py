import pytest
from django.db import OperationalError, connection
from django.urls import reverse


@pytest.mark.django_db
def test_health_queries_disposable_postgres(client):
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_database(), current_user")
        assert cursor.fetchone() == ("petstop_test", "petstop_test")

    response = client.get(reverse("health"))
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_unavailable_database_returns_generic_health_error(client, monkeypatch):
    def unavailable():
        raise OperationalError("internal database detail")

    monkeypatch.setattr(connection, "cursor", unavailable)
    response = client.get(reverse("health"))
    assert response.status_code == 503
    assert response.json() == {"status": "unavailable", "database": "unavailable"}


def test_openapi_and_swagger_are_available(client):
    schema = client.get(reverse("api-schema"), HTTP_ACCEPT="application/json")
    assert schema.status_code == 200
    assert "/api/v1/auth/profile/" in schema.json()["paths"]
    assert client.get(reverse("api-docs")).status_code == 200
