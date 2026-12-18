"""Signing in from a test, the way the website does: log in, then send the token with every request."""
import itertools
import auth

OFFICER = ("officer", "officer123")
PASSWORD = "startup123"
_count = itertools.count(1)


def sign_in(client, role, username, password):
    response = client.post("/api/auth/login", json={"role": role, "username": username, "password": password})
    assert response.status_code == 200, response.text
    client.headers["Authorization"] = f"Bearer {response.json()['token']}"
    return response.json()["user"]


def as_officer(client):
    auth.seed()                          # the officer exists even when no startup step has run in this test file
    return sign_in(client, "government", *OFFICER)


def as_startup(client, username, password=PASSWORD):
    return sign_in(client, "startup", username, password)


def sign_out(client):
    client.headers.pop("Authorization", None)


def new_company(client, name="BusTrack Kovai Pvt Ltd"):
    """A new startup account with its own company, signed in. Returns the user (it has the company's id as seller_id)."""
    username = f"testco{next(_count)}"
    response = client.post("/api/auth/register", json={"username": username, "password": PASSWORD, "company_name": name})
    assert response.status_code == 200, response.text
    client.headers["Authorization"] = f"Bearer {response.json()['token']}"
    return response.json()["user"] | {"password": PASSWORD}
