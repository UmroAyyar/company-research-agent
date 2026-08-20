from fastapi.testclient import TestClient

from backend.main import app


client = TestClient(app)


def test_local_frontend_cors_preflight_is_allowed():
    response = client.options(
        "/research",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"
    assert "POST" in response.headers["access-control-allow-methods"]


def test_unlisted_frontend_origin_is_not_allowed():
    response = client.get(
        "/health",
        headers={"Origin": "http://127.0.0.1:3000"},
    )

    assert response.status_code == 200
    assert "access-control-allow-origin" not in response.headers
