"""Two separate logins, no email address, and what each kind of user may and may not do."""
import pytest
from fastapi.testclient import TestClient
import auth
import config
import db
from main import app
from helpers import PASSWORD, as_officer, as_startup, new_company, sign_in, sign_out

TR1 = config.DATA / "startups" / "TR1" / "documents"


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(autouse=True)
def anonymous(client):
    sign_out(client)


def login(client, role, username, password):
    return client.post("/api/auth/login", json={"role": role, "username": username, "password": password})


def test_each_side_has_its_own_login(client):
    assert login(client, "government", "officer", "officer123").json()["user"]["role"] == "government"
    assert login(client, "startup", "tr1", PASSWORD).json()["user"]["seller_id"] == "CTR1"
    # An officer's ID does not open the startup login, and a startup's does not open the government login.
    assert login(client, "startup", "officer", "officer123").status_code == 401
    assert login(client, "government", "tr1", PASSWORD).status_code == 401
    assert login(client, "government", "officer", "wrong-password").json()["detail"] == "Wrong ID or password"
    assert login(client, "government", "nobody", "whatever12").status_code == 401


def test_nobody_logs_in_with_an_email_address(client):
    taken = client.post("/api/auth/register", json={"username": "a.b@gmail.com", "password": PASSWORD, "company_name": "Mail Co"})
    assert taken.status_code == 400 and "email" in taken.json()["detail"]
    short = client.post("/api/auth/register", json={"username": "shortpass1", "password": "abc", "company_name": "Short Co"})
    assert short.status_code == 400 and "password" in short.json()["detail"]
    assert client.post("/api/auth/register", json={"username": "tr1", "password": PASSWORD, "company_name": "Copy"}).status_code == 400
    # An officer cannot be made through the website.
    assert client.post("/api/auth/register", json={"username": "newofficer", "password": PASSWORD, "company_name": "X Co", "role": "government"}
                       ).json()["user"]["role"] == "startup"


def test_sign_up_makes_the_company_and_signs_in(client):
    user = new_company(client, "Fresh Startup Pvt Ltd")
    assert user["name"] == "Fresh Startup Pvt Ltd" and user["role"] == "startup"
    me = client.get("/api/auth/me").json()
    assert me["seller_id"] == user["seller_id"]
    assert client.get(f"/api/sellers/{user['seller_id']}").json()["company_name"] == "Fresh Startup Pvt Ltd"


def test_logout_ends_the_session(client):
    as_officer(client)
    assert client.get("/api/auth/me").status_code == 200
    assert client.post("/api/auth/logout").status_code == 200
    assert client.get("/api/auth/me").status_code == 401


def test_passwords_and_tokens_are_not_stored_as_given(client):
    token = login(client, "government", "officer", "officer123").json()["token"]
    stored = db.get("accounts", "government:officer")
    assert "officer123" not in str(stored) and len(stored["password"]["hash"]) == 64
    assert token not in str(db.rows("sessions"))                      # only a hash of the token is kept


def test_officer_pages_need_an_officer(client):
    paths = ["/api/problems", "/api/records", "/api/answer-key", "/api/problems/demo-transport"]
    assert all(client.get(p).status_code == 401 for p in paths)       # nobody logged in
    new_company(client)
    assert all(client.get(p).status_code == 403 for p in paths)       # a startup is not an officer
    assert client.post("/api/problems/demo-transport/run").status_code == 403
    assert client.post("/api/demo/reset").status_code == 403
    as_officer(client)
    assert all(client.get(p).status_code == 200 for p in paths)


def test_startup_pages_need_a_startup(client):
    assert client.post("/api/portal/problems/demo-transport/applications", json={}).status_code == 401
    as_officer(client)
    assert client.post("/api/portal/problems/demo-transport/applications", json={}).status_code == 403
    assert client.put("/api/sellers/CTR1", json={"company_name": "Renamed"}).status_code == 403
    assert client.get("/api/portal/applications/TR1").status_code == 200          # an officer may read an application


def test_a_company_cannot_touch_another_company(client):
    mine = new_company(client, "Mine Pvt Ltd")
    assert client.put("/api/sellers/CTR1", json={"company_name": "Hijacked"}).status_code == 403
    assert client.post("/api/sellers/CTR1/products", json={"name": "Fake product", "category": "transport"}).status_code == 403
    assert client.put("/api/products/PTR1", json={"name": "Hijacked", "category": "transport"}).status_code == 403
    assert client.delete("/api/products/PTR1").status_code == 403
    assert client.post("/api/products/PTR1/unpublish").status_code == 403
    assert client.put("/api/portal/applications/TR1", json={"company_name": "Hijacked"}).status_code == 403
    assert client.get("/api/portal/applications/TR1").status_code == 403           # another company's application is private
    assert client.get("/api/sellers/CTR1").json()["company_name"] != "Hijacked"
    assert client.put(f"/api/sellers/{mine['seller_id']}", json={"company_name": "Mine Renamed Pvt Ltd"}).status_code == 200


def test_drafts_and_applications_are_private_to_the_company(client):
    owner = new_company(client, "Private Drafts Pvt Ltd")
    product = client.post(f"/api/sellers/{owner['seller_id']}/products", json={"name": "Unfinished thing", "category": "transport"}).json()
    assert client.get(f"/api/products/{product['id']}").status_code == 200
    assert [p["id"] for p in client.get(f"/api/sellers/{owner['seller_id']}").json()["products"]] == [product["id"]]
    sign_out(client)                                                               # everyone else
    assert client.get(f"/api/products/{product['id']}").status_code == 404
    assert client.get(f"/api/sellers/{owner['seller_id']}").json()["products"] == []
    assert client.get("/api/sellers/CTR1").json()["applications"] == []
    as_startup(client, "tr1")
    assert client.get("/api/sellers/CTR1").json()["applications"]                  # its own, yes


def test_applications_listed_for_a_problem_are_only_your_own(client):
    as_startup(client, "tr1")
    mine = client.get("/api/portal/problems/demo-transport/applications").json()
    assert [a["id"] for a in mine] == ["TR1"]
    assert client.get("/api/portal/problems/demo-transport/applications").status_code == 200
    assert client.post("/api/portal/problems/demo-transport/applications", json={"product_id": "PTR2"}).status_code == 403


def test_submitted_documents_are_for_officers_and_the_owner(client):
    url = "/api/problems/demo-transport/documents/TR1/datasheet.pdf"
    assert client.get(url).status_code == 401
    as_startup(client, "tr2")
    assert client.get(url).status_code == 403
    as_startup(client, "tr1")
    assert client.get(url).status_code == 200
    as_officer(client)
    assert client.get(url).status_code == 200


def test_too_many_wrong_passwords_lock_the_id(client):
    auth._failures.clear()
    for _ in range(auth.ATTEMPTS):
        assert login(client, "startup", "ag3", "not-it-at-all").status_code == 401
    assert login(client, "startup", "ag3", PASSWORD).status_code == 429          # even the right password waits
    auth._failures.clear()
    assert login(client, "startup", "ag3", PASSWORD).status_code == 200


def test_sample_logins_can_be_switched_off(client, monkeypatch):
    shown = client.get("/api/auth/samples").json()
    assert shown["government"]["username"] == "officer" and any(c["username"] == "tr1" for c in shown["startup"]["companies"])
    monkeypatch.setattr(config, "SAMPLE_LOGINS", False)
    assert client.get("/api/auth/samples").json() == {}
