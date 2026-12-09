import uuid

import pytest
import requests
from playwright.sync_api import expect

BASE_URL = "http://127.0.0.1:8000"


def new_token():
    name = f"user{uuid.uuid4().hex[:8]}"
    response = requests.post(
        f"{BASE_URL}/users/register",
        json={"username": name, "email": f"{name}@example.com", "password": "secret123"},
    )
    return response.json()["access_token"]


def open_dashboard(page, token):
    page.goto(f"{BASE_URL}/login")
    page.evaluate("token => localStorage.setItem('token', token)", token)
    page.goto(f"{BASE_URL}/dashboard")


def add(page, a, calc_type, b):
    page.fill("#a", str(a))
    page.select_option("#type", calc_type)
    page.fill("#b", str(b))
    page.click("#save")


def row(page, index):
    return page.locator("#rows tr").nth(index)


@pytest.mark.e2e
def test_add_and_browse(page, fastapi_server):
    open_dashboard(page, new_token())
    add(page, 10, "Divide", 4)
    expect(page.locator("#message")).to_contain_text("Added calculation")
    expect(row(page, 0).locator("td").nth(4)).to_have_text("2.5")
    add(page, 3, "Multiply", 5)
    expect(page.locator("#rows tr")).to_have_count(2)
    expect(row(page, 1).locator("td").nth(4)).to_have_text("15")


@pytest.mark.e2e
def test_view_shows_the_details(page, fastapi_server):
    open_dashboard(page, new_token())
    add(page, 7, "Sub", 2)
    row(page, 0).locator("button.view").click()
    expect(page.locator("#details")).to_contain_text("7 Sub 2 = 5")


@pytest.mark.e2e
def test_edit_saves_and_persists(page, fastapi_server):
    open_dashboard(page, new_token())
    add(page, 2, "Add", 3)
    row(page, 0).locator("button.edit").click()
    expect(page.locator("#a")).to_have_value("2")
    page.select_option("#type", "Multiply")
    page.fill("#b", "6")
    page.click("#save")
    expect(page.locator("#message")).to_contain_text("Updated calculation")
    expect(row(page, 0).locator("td").nth(4)).to_have_text("12")
    page.reload()
    expect(row(page, 0).locator("td").nth(4)).to_have_text("12")


@pytest.mark.e2e
def test_delete_removes_only_that_row(page, fastapi_server):
    open_dashboard(page, new_token())
    add(page, 1, "Add", 1)
    expect(page.locator("#rows tr")).to_have_count(1)
    add(page, 9, "Sub", 4)
    expect(page.locator("#rows tr")).to_have_count(2)
    row(page, 0).locator("button.delete").click()
    expect(page.locator("#rows tr")).to_have_count(1)
    expect(row(page, 0).locator("td").nth(4)).to_have_text("5")


@pytest.mark.e2e
def test_letters_are_rejected_before_sending(page, fastapi_server):
    open_dashboard(page, new_token())
    add(page, "ten", "Add", 2)
    expect(page.locator("#message")).to_have_text("Both values must be numbers")
    expect(page.locator("#rows tr")).to_have_count(0)


@pytest.mark.e2e
def test_divide_by_zero_is_rejected(page, fastapi_server):
    open_dashboard(page, new_token())
    add(page, 8, "Divide", 0)
    expect(page.locator("#message")).to_have_text("Cannot divide by zero")
    expect(page.locator("#rows tr")).to_have_count(0)


@pytest.mark.e2e
def test_no_token_asks_to_log_in(page, fastapi_server):
    page.goto(f"{BASE_URL}/login")
    page.evaluate("localStorage.removeItem('token')")
    page.goto(f"{BASE_URL}/dashboard")
    expect(page.locator("#status")).to_contain_text("log in to see your calculations")
    expect(page.locator("#workspace")).to_be_hidden()


@pytest.mark.e2e
def test_bad_token_asks_to_log_in(page, fastapi_server):
    open_dashboard(page, "not-a-real-token")
    expect(page.locator("#status")).to_contain_text("log in to see your calculations")


@pytest.mark.e2e
def test_another_users_calculation_returns_404(page, fastapi_server):
    owner = new_token()
    calc = requests.post(
        f"{BASE_URL}/calculations",
        json={"a": 1, "b": 2, "type": "Add"},
        headers={"Authorization": f"Bearer {owner}"},
    ).json()
    open_dashboard(page, new_token())
    status = page.evaluate(
        """async (id) => {
            const response = await fetch(`/calculations/${id}`, {
                headers: { Authorization: `Bearer ${localStorage.getItem('token')}` },
            });
            return response.status;
        }""",
        calc["id"],
    )
    assert status == 404
