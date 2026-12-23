from fastapi.testclient import TestClient

from main import app

client = TestClient(app)


def test_stations():
    response = client.get("/stations")
    assert response.status_code == 200
    assert len(response.json()) > 0


def test_unknown_station():
    assert client.get("/stations/999").status_code == 404


def test_cost():
    response = client.get("/cost?station_id=1&energy_kwh=10&hour=10")
    assert response.json()["cost_rupees"] == 180


def test_bad_hour():
    assert client.get("/cost?station_id=1&energy_kwh=10&hour=30").status_code == 422


def test_sessions_and_analytics():
    assert client.get("/sessions?limit=5").status_code == 200
    assert client.get("/analytics").json()["total_energy_kwh"] > 0
    