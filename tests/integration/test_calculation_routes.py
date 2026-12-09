import pytest

from app.auth import create_access_token
from app.models.calculation import Calculation


def register(client, username):
    response = client.post(
        "/users/register",
        json={"username": username, "email": f"{username}@example.com", "password": "secret123"},
    )
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
def chima(client):
    return register(client, "chima")


@pytest.fixture
def other(client):
    return register(client, "other")


def add_calc(client, headers, a=10, b=2, calc_type="Divide"):
    return client.post("/calculations", json={"a": a, "b": b, "type": calc_type}, headers=headers)


def test_routes_need_a_valid_token(client):
    assert client.get("/calculations").status_code == 401
    bad = {"Authorization": "Bearer not-a-real-token"}
    assert client.get("/calculations", headers=bad).status_code == 401


def test_expired_token_is_rejected(client):
    response = client.post(
        "/users/register",
        json={"username": "late", "email": "late@example.com", "password": "secret123"},
    )
    expired = create_access_token(response.json()["user"]["id"], minutes=-1)
    headers = {"Authorization": f"Bearer {expired}"}
    assert client.get("/calculations", headers=headers).status_code == 401


def test_add_computes_and_saves_the_result(client, db, chima):
    response = add_calc(client, chima)
    assert response.status_code == 201
    body = response.json()
    assert body["result"] == 5
    stored = db.get(Calculation, body["id"])
    assert stored.result == 5
    assert stored.user_id == body["user_id"]


def test_read_edit_delete_flow(client, chima):
    calc_id = add_calc(client, chima).json()["id"]

    response = client.get(f"/calculations/{calc_id}", headers=chima)
    assert response.status_code == 200
    assert response.json()["type"] == "Divide"

    response = client.put(
        f"/calculations/{calc_id}", json={"a": 10, "b": 2, "type": "Multiply"}, headers=chima
    )
    assert response.status_code == 200
    assert response.json()["result"] == 20

    assert client.delete(f"/calculations/{calc_id}", headers=chima).status_code == 204
    assert client.get(f"/calculations/{calc_id}", headers=chima).status_code == 404


def test_browse_lists_only_my_calculations(client, chima, other):
    add_calc(client, chima, calc_type="Add")
    add_calc(client, chima, calc_type="Sub")
    add_calc(client, other, calc_type="Multiply")
    response = client.get("/calculations", headers=chima)
    assert response.status_code == 200
    assert [c["type"] for c in response.json()] == ["Add", "Sub"]


def test_another_users_calculation_is_hidden(client, chima, other):
    calc_id = add_calc(client, chima).json()["id"]
    assert client.get(f"/calculations/{calc_id}", headers=other).status_code == 404
    response = client.put(
        f"/calculations/{calc_id}", json={"a": 1, "b": 1, "type": "Add"}, headers=other
    )
    assert response.status_code == 404
    assert client.delete(f"/calculations/{calc_id}", headers=other).status_code == 404


def test_missing_calculation_returns_404(client, chima):
    assert client.get("/calculations/999", headers=chima).status_code == 404
    assert client.delete("/calculations/999", headers=chima).status_code == 404


@pytest.mark.parametrize(
    "payload",
    [
        {"a": 10, "b": 0, "type": "Divide"},
        {"a": 10, "b": 2, "type": "Power"},
        {"a": "ten", "b": 2, "type": "Add"},
        {"a": 10, "type": "Add"},
    ],
)
def test_bad_input_is_rejected(client, db, chima, payload):
    response = client.post("/calculations", json=payload, headers=chima)
    assert response.status_code == 400
    assert "error" in response.json()
    assert db.query(Calculation).count() == 0


def test_edit_rejects_a_zero_divisor(client, chima):
    calc_id = add_calc(client, chima).json()["id"]
    response = client.put(
        f"/calculations/{calc_id}", json={"a": 10, "b": 0, "type": "Divide"}, headers=chima
    )
    assert response.status_code == 400
