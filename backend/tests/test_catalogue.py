"""Companies, catalogue products and recognitions, through the website's own API."""
import pytest
from fastapi.testclient import TestClient
import config
from main import app
from helpers import as_officer, as_startup, new_company

TR1 = config.DATA / "startups" / "TR1" / "documents"
PDF = {"datasheet": "datasheet.pdf", "licence_copy": "licence_copy.pdf", "lab_test_report": "lab_test_report.pdf",
       "api_document": "api_document.pdf", "cost_sheet": "cost_sheet.pdf", "client_letter": "client_letter.pdf"}
FORM = {"name": "BT-140X GPS tracker", "category": "transport", "summary": "AIS-140 bus tracker with panic button and open API.",
        "unit_price_inr": 6200, "running_cost_per_year_inr": 240000, "price_item": "AIS-140 GPS tracker with panic button",
        "values": {"datasheet": {"model": "BT-140X", "update_s": "5", "alert_latency_s": "8", "capacity_mah": "5000",
                                 "current_ma": "300", "battery_hours": "12"},
                   "licence_copy": {"licence_no": "AIS-DEMO-6001", "model": "BT-140X"}}}


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:          # runs the startup step, which loads the sample data
        yield c


def register(client, name="BusTrack Kovai Pvt Ltd", **details):
    """A new startup account, signed in, with the company's numbers typed on its profile. Returns the company."""
    numbers = {"cin": "U72900TN2020PTC101781", "dpiit_no": "DIPP152743", "gstin": "33AAPCV6802U1ZE",
               "registered_state": "Tamil Nadu"} | details
    user = new_company(client, name)
    response = client.put(f"/api/sellers/{user['seller_id']}", json={"company_name": name, "details": numbers, "about": "Bus trackers."})
    assert response.status_code == 200, response.text
    return response.json() | {"username": user["username"]}


def listed_product(client):
    """A registered company with a complete, published transport product."""
    seller = register(client)
    product = client.post(f"/api/sellers/{seller['id']}/products", json={"name": "Tracker", "category": "transport"}).json()
    pid = product["id"]
    for slot in product["slots"]:
        if slot["key"] in PDF:
            sent = client.post(f"/api/products/{pid}/files/{slot['key']}", files={"file": ("x.pdf", (TR1 / PDF[slot["key"]]).read_bytes())})
            assert sent.status_code == 200, sent.text
    assert client.put(f"/api/products/{pid}", json=FORM).status_code == 200
    client.post(f"/api/sellers/{seller['id']}/certificate", files={"file": ("c.pdf", (TR1 / "client_letter.pdf").read_bytes())})
    assert client.post(f"/api/products/{pid}/publish").status_code == 200
    return seller, pid


def test_company_badges_come_from_the_records(client):
    known = register(client)
    assert known["verified"] and {b["tone"] for b in known["badges"]} == {"green"}
    unknown = register(client, "New Startup Pvt Ltd", cin="U72900TN2026PTC999999", dpiit_no="DIPP999999", gstin="")
    tones = {b["check"]: b["tone"] for b in unknown["badges"]}
    assert tones["Company registration"] == "amber" and tones["DPIIT recognition"] == "amber"   # manual check, not a fail
    assert tones["GST registration"] == "grey" and not unknown["verified"]
    debarred = {b["check"]: b["label"] for b in client.get("/api/sellers/CTR4").json()["badges"]}
    assert debarred["Debarment list"] == "On the debarment list"                # never a red "Not debarred"


def test_product_checklist_checks_and_publishing(client):
    seller = register(client)
    product = client.post(f"/api/sellers/{seller['id']}/products", json={"name": "Tracker", "category": "transport"}).json()
    slots = {s["key"]: s for s in product["slots"]}
    assert slots["licence_copy"]["title"] == "AIS-140 certificate for the offered device model" and slots["licence_copy"]["required"]
    assert "update_s" in [f["key"] for f in slots["datasheet"]["fields"]]
    refused = client.post(f"/api/products/{product['id']}/publish")
    assert refused.status_code == 400 and "Still missing" in refused.json()["detail"]

    pid = product["id"]
    for key, name in PDF.items():
        client.post(f"/api/products/{pid}/files/{key}", files={"file": ("x.pdf", (TR1 / name).read_bytes())})
    view = client.put(f"/api/products/{pid}", json=FORM).json()
    facts = {f["label"]: f for f in view["facts"]}
    assert facts["Alert delay (seconds)"]["tone"] == "red"           # 8 is in the lab report, not the datasheet
    assert facts["Update interval (seconds)"]["tone"] == "deep"
    sample = {f["label"]: f for f in client.get("/api/products/PTR1").json()["facts"]}
    assert sample["Battery capacity (mAh)"]["value"] == "5000"                 # read from its own datasheet on import
    assert sample["Alert delay (seconds)"]["state"] == "Found in Lab test report"
    assert {s["key"]: s["status"] for s in view["slots"]}["licence_copy"] == "Verified"
    refused = client.post(f"/api/products/{pid}/publish")
    assert refused.status_code == 400 and "Company registration certificate" in refused.json()["detail"]
    client.post(f"/api/sellers/{seller['id']}/certificate", files={"file": ("c.pdf", (TR1 / "client_letter.pdf").read_bytes())})
    assert client.post(f"/api/products/{pid}/publish").json()["status"] == "listed"
    assert pid in [p["id"] for p in client.get("/api/catalogue").json()]


def test_apply_with_a_product_then_recognition(client):
    seller, pid = listed_product(client)
    as_officer(client)
    body = {"title": "Bus tracking for Demo Town", "department": "Town transport (fictional)", "domain": "transport",
            "text": "We need live GPS tracking and panic buttons in 200 town buses, sending alerts to our control room. "
                    "Devices must meet the AIS-140 standard and keep working during power cuts.",
            "budget_inr_3yr": 2000000, "scale": "200 buses", "patent_rule": "not_needed", "deadline": "2027-03-31"}
    problem = client.post("/api/problems", json=body).json()
    client.post(f"/api/problems/{problem['id']}/publish")
    as_startup(client, seller["username"])
    made = client.post(f"/api/portal/problems/{problem['id']}/applications", json={"product_id": pid})
    assert made.status_code == 200, made.text
    app_ = made.json()
    files = {s["key"]: s["file"] for s in app_["slots"]}
    assert files["datasheet"] == "datasheet.pdf" and files["licence_copy"] == "licence_copy.pdf"
    assert files["company_certificate"] == "company_certificate.pdf"
    assert app_["details"]["cin"] == "U72900TN2020PTC101781" and app_["values"]["licence_copy"]["licence_no"] == "AIS-DEMO-6001"
    assert app_["cost"]["one_time"][0]["unit_price_inr"] == 6200
    # Only what this problem alone asks for is left to do: proof of a past pilot.
    assert all(m.startswith("Proof of results from a past pilot") for m in app_["missing"]), app_["missing"]
    aid = app_["id"]
    client.post(f"/api/portal/applications/{aid}/files/pilot_report", files={"file": ("p.pdf", (TR1 / "client_letter.pdf").read_bytes())})
    form = {k: app_[k] for k in ("company_name", "details", "proposal", "cost")}
    saved = client.put(f"/api/portal/applications/{aid}", json=form | {"values": app_["values"] | {"pilot_report": {"report_date": "2025-11-02"}}})
    assert saved.status_code == 200 and not saved.json()["missing"], saved.text
    assert client.post(f"/api/portal/applications/{aid}/submit").status_code == 200

    as_officer(client)
    assert client.post(f"/api/problems/{problem['id']}/run").status_code == 200
    client.post(f"/api/problems/{problem['id']}/choice", json={"startup_id": app_["id"], "note": "Best evidence"})
    found = [r for r in client.get("/api/recognitions").json() if r["problem_id"] == problem["id"]]
    assert found and found[0]["product_id"] == pid and found[0]["department"] == "Town transport (fictional)"
    assert found[0]["need"] == "We need live GPS tracking and panic buttons in 200 town buses, sending alerts to our control room."
    assert not found[0]["sample"] and "note" not in found[0]                    # the officer's note stays private
    client.post(f"/api/problems/{problem['id']}/run")
    assert any(r["problem_id"] == problem["id"] for r in client.get("/api/recognitions").json())   # a re-run keeps it


def test_sample_catalogue_and_recognitions(client):
    sample = [r for r in client.get("/api/recognitions").json() if r["sample"]]
    assert {r["startup_id"] for r in sample} == {"AG1", "ED1", "HC1", "PS1", "TR1", "AP1", "ES1", "HA1", "PW1", "TD1"}
    listed = {p["id"] for p in client.get("/api/catalogue").json()}
    assert "PTR1" in listed and "PTR4" not in listed                           # TR4's company is debarred
    as_startup(client, "tr4")                                                   # a sample company's own login
    assert client.post("/api/products/PTR4/publish").status_code == 400
    tr3 = client.get("/api/products/PTR3").json()
    licence = next(s for s in tr3["slots"] if s["key"] == "licence_copy")
    assert licence["status"] == "Problem found" and any("SR-100" in n for n in licence["notes"])
    assert client.get("/api/products/PPS4").json()["warnings"]                 # hidden instruction shown, not followed
