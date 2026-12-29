import pytest
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db


def test_liveness_is_public():
    response = APIClient().get("/api/health/live/")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_readiness_checks_dependencies():
    response = APIClient().get("/api/health/ready/")
    assert response.status_code == 200
    body = response.json()
    assert body["checks"]["database"]["ok"] is True
    assert body["checks"]["cache"]["ok"] is True


def test_request_id_is_echoed_or_generated():
    client = APIClient()
    echoed = client.get("/api/health/live/", HTTP_X_REQUEST_ID="abc-123")
    assert echoed["X-Request-ID"] == "abc-123"
    generated = client.get("/api/health/live/", HTTP_X_REQUEST_ID="bad id with spaces!")
    assert generated["X-Request-ID"] != "bad id with spaces!"
    assert len(generated["X-Request-ID"]) == 32


def test_error_envelope_shape():
    response = APIClient().get("/api/courses/")
    assert response.status_code == 401
    body = response.json()
    assert body["error"]["status"] == 401
    assert body["error"]["code"] == "not_authenticated"
    assert "request_id" in body


def test_openapi_schema_renders():
    response = APIClient().get("/api/schema/")
    assert response.status_code == 200
    assert b"CourseCore API" in response.content


def test_metrics_endpoint():
    response = APIClient().get("/metrics")
    assert response.status_code == 200
    assert b"django_http_requests" in response.content
