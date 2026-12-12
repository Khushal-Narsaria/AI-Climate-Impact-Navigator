import pytest

from app import app


@pytest.fixture()
def client():
    app.config.update(TESTING=True)
    return app.test_client()


def test_index_served(client):
    r = client.get("/")
    assert r.status_code == 200
    assert b"Climate Impact Navigator" in r.data
    assert r.headers["X-Content-Type-Options"] == "nosniff"


def test_static_assets_and_data(client):
    for path in ("/calculator.js", "/app.js", "/styles.css", "/data/emission_factors.json"):
        assert client.get(path).status_code == 200, path


def test_no_path_traversal(client):
    assert client.get("/../app.py").status_code == 404
    assert client.get("/%2e%2e/app.py").status_code == 404


def test_health(client):
    assert client.get("/api/health").get_json()["status"] == "ok"


def test_factors(client):
    body = client.get("/api/factors").get_json()
    assert body["factors"]["grid_electricity"]["value"] == 0.716


def test_calculate_defaults(client):
    r = client.post("/api/calculate", json={})
    assert r.status_code == 200
    body = r.get_json()
    assert body["total_kg_day"] > 0
    assert body["recommendations"]


def test_calculate_with_inputs(client):
    r = client.post("/api/calculate", json={"commute_mode": "walk_cycle", "commute_km": 5})
    assert r.status_code == 200
    assert r.get_json()["activities"][0]["kg_day"] == 0


def test_blank_field_is_400_not_500(client):
    r = client.post("/api/calculate", json={"commute_km": ""})
    assert r.status_code == 400
    assert "commute_km" in r.get_json()["fields"]


def test_multiple_errors_reported(client):
    r = client.post("/api/calculate", json={"commute_km": -5, "commute_mode": "jet", "ac_hours": "x"})
    assert set(r.get_json()["fields"]) == {"commute_km", "commute_mode", "ac_hours"}


def test_non_json_body(client):
    r = client.post("/api/calculate", data="commute_km=5", content_type="application/x-www-form-urlencoded")
    assert r.status_code == 400


def test_json_array_rejected(client):
    assert client.post("/api/calculate", json=[1, 2]).status_code == 400


def test_body_size_limit(client):
    r = client.post("/api/calculate", data="{" + " " * 20000 + "}", content_type="application/json")
    assert r.status_code == 413
