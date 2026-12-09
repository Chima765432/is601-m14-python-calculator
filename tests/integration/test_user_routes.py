import jwt

from app.auth import ALGORITHM, SECRET_KEY
from app.models.user import User
from app.security import verify_password

NEW_USER = {"username": "chima", "email": "chima@example.com", "password": "secret123"}
LOGIN = {"email": "chima@example.com", "password": "secret123"}


def test_register_returns_a_token_and_the_user(client):
    response = client.post("/users/register", json=NEW_USER)
    assert response.status_code == 201
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["user"]["username"] == "chima"
    assert "password_hash" not in body["user"]
    payload = jwt.decode(body["access_token"], SECRET_KEY, algorithms=[ALGORITHM])
    assert payload["sub"] == str(body["user"]["id"])


def test_register_saves_a_hash_in_the_database(client, db):
    client.post("/users/register", json=NEW_USER)
    stored = db.query(User).filter_by(username="chima").one()
    assert stored.password_hash != "secret123"
    assert verify_password("secret123", stored.password_hash)


def test_register_rejects_a_taken_username(client):
    client.post("/users/register", json=NEW_USER)
    response = client.post("/users/register", json={**NEW_USER, "email": "other@example.com"})
    assert response.status_code == 400


def test_register_rejects_a_taken_email(client):
    client.post("/users/register", json=NEW_USER)
    response = client.post("/users/register", json={**NEW_USER, "username": "other"})
    assert response.status_code == 400


def test_register_rejects_bad_input(client, db):
    response = client.post("/users/register", json={**NEW_USER, "email": "not-an-email"})
    assert response.status_code == 400
    response = client.post("/users/register", json={**NEW_USER, "password": "short"})
    assert response.status_code == 400
    assert db.query(User).count() == 0


def test_login_returns_a_token(client):
    client.post("/users/register", json=NEW_USER)
    response = client.post("/users/login", json=LOGIN)
    assert response.status_code == 200
    body = response.json()
    assert body["access_token"]
    assert body["user"]["email"] == "chima@example.com"


def test_login_with_the_wrong_password(client):
    client.post("/users/register", json=NEW_USER)
    response = client.post("/users/login", json={**LOGIN, "password": "secret124"})
    assert response.status_code == 401
    assert response.json()["error"] == "Invalid email or password"


def test_login_with_an_unknown_email(client):
    response = client.post("/users/login", json={**LOGIN, "email": "nobody@example.com"})
    assert response.status_code == 401
