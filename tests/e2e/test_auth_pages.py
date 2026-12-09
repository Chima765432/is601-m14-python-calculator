import uuid

import pytest
import requests
from playwright.sync_api import expect

BASE_URL = "http://127.0.0.1:8000"


def new_user():
    name = f"user{uuid.uuid4().hex[:8]}"
    return name, f"{name}@example.com"


def fill_register(page, username, email, password, confirm=None):
    page.goto(f"{BASE_URL}/register")
    page.fill("#username", username)
    page.fill("#email", email)
    page.fill("#password", password)
    page.fill("#confirm", confirm if confirm is not None else password)
    page.click("button[type=submit]")


def register_by_api(username, email, password="secret123"):
    response = requests.post(
        f"{BASE_URL}/users/register",
        json={"username": username, "email": email, "password": password},
    )
    assert response.status_code == 201


@pytest.mark.e2e
def test_register_with_valid_data(page, fastapi_server):
    username, email = new_user()
    fill_register(page, username, email, "secret123")
    expect(page.locator("#message")).to_have_text(f"Account created for {username}")
    assert page.evaluate("localStorage.getItem('token')")


@pytest.mark.e2e
def test_login_stores_a_token_that_works(page, fastapi_server):
    username, email = new_user()
    register_by_api(username, email)
    page.goto(f"{BASE_URL}/login")
    page.fill("#email", email)
    page.fill("#password", "secret123")
    page.click("button[type=submit]")
    expect(page.locator("#message")).to_have_text(f"Logged in as {username}")
    status = page.evaluate(
        """async () => {
            const token = localStorage.getItem('token');
            const response = await fetch('/calculations', {
                headers: { Authorization: `Bearer ${token}` },
            });
            return response.status;
        }"""
    )
    assert status == 200


@pytest.mark.e2e
def test_register_with_a_short_password(page, fastapi_server):
    username, email = new_user()
    fill_register(page, username, email, "short")
    expect(page.locator("#message")).to_have_text("Password must be at least 8 characters")
    expect(page.locator("#message")).to_have_class("error")


@pytest.mark.e2e
def test_register_with_a_bad_email(page, fastapi_server):
    username, _ = new_user()
    fill_register(page, username, "not-an-email", "secret123")
    expect(page.locator("#message")).to_have_text("Enter a valid email address")


@pytest.mark.e2e
def test_register_with_passwords_that_do_not_match(page, fastapi_server):
    username, email = new_user()
    fill_register(page, username, email, "secret123", confirm="secret124")
    expect(page.locator("#message")).to_have_text("Passwords do not match")


@pytest.mark.e2e
def test_register_with_a_taken_email_shows_the_server_error(page, fastapi_server):
    username, email = new_user()
    register_by_api(username, email)
    fill_register(page, f"{username}x", email, "secret123")
    expect(page.locator("#message")).to_have_text("Username or email already registered")


@pytest.mark.e2e
def test_login_with_the_wrong_password(page, fastapi_server):
    username, email = new_user()
    register_by_api(username, email)
    page.goto(f"{BASE_URL}/login")
    page.fill("#email", email)
    page.fill("#password", "wrongpass1")
    page.click("button[type=submit]")
    expect(page.locator("#message")).to_have_text("Invalid email or password")
    assert page.evaluate("localStorage.getItem('token')") is None
