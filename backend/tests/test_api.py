"""The website's own path: post a new problem, publish it, a new startup fills the slots and submits, checks run."""
import json
import pytest
from fastapi.testclient import TestClient
import config
import llm
from main import app
from helpers import as_officer, new_company

DOCS = config.DATA / "startups" / "TR1" / "documents"


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:          # runs the startup step, which loads the sample data
        yield c


def new_problem(client, rule="preferred"):
    as_officer(client)
    body = {"title": "Bus tracking for Demo Town", "department": "Town transport (fictional)", "domain": "transport",
            "text": "We need live GPS tracking and panic buttons in 200 town buses, sending alerts to our control room. "
                    "Devices must meet the AIS-140 standard and keep working during power cuts.",
            "budget_inr_3yr": 2000000, "scale": "200 buses", "patent_rule": rule, "deadline": "2027-03-31"}
    response = client.post("/api/problems", json=body)
    assert response.status_code == 200, response.text
    return response.json()


def test_sample_data_is_loaded(client):
    as_officer(client)
    listed = {p["id"]: p for p in client.get("/api/problems").json()}
    assert listed["demo-transport"]["submitted"] == 9 and listed["demo-transport"]["status"] == "published"


def test_cards_and_slots_come_from_the_officers_values(client):
    problem = new_problem(client, "not_needed")
    kinds = {c["kind"] for c in problem["cards"]}
    assert {"budget", "licence", "battery", "eligibility"} <= kinds and "patent" not in kinds
    titles = [s["title"] for s in problem["slots"]]
    assert "AIS-140 certificate for the offered device model" in titles and "Cost sheet (one-time and yearly costs)" in titles
    assert not any("R-" in s["title"] + s["why_needed"] for s in problem["slots"])
    assert problem["status"] == "draft"
    assert client.post(f"/api/problems/{problem['id']}/run").status_code == 409     # not published


def test_new_startup_end_to_end(client):
    problem = new_problem(client)
    pid = problem["id"]
    assert all(p["id"] != pid for p in client.get("/api/portal/problems").json())   # drafts are not open to startups
    client.post(f"/api/problems/{pid}/publish")
    new_company(client, "BusTrack Kovai Pvt Ltd")                 # a startup signs up and applies as its own company
    app_ = client.post(f"/api/portal/problems/{pid}/applications", json={}).json()
    sid = app_["id"]
    assert client.post(f"/api/portal/applications/{sid}/submit").status_code == 400     # nothing uploaded yet
    assert app_["required_done"] == 0 and app_["missing"]

    slots = {s["key"]: s for s in app_["slots"]}
    files = {"licence_copy": "licence_copy.pdf", "datasheet": "datasheet.pdf", "cost_sheet": "cost_sheet.pdf",
             "company_certificate": "client_letter.pdf", "lab_test_report": "lab_test_report.pdf",
             "pilot_report": "client_letter.pdf", "api_document": "api_document.pdf", "client_letter": "client_letter.pdf"}
    for key in slots:
        source = DOCS / files.get(key, "datasheet.pdf")
        response = client.post(f"/api/portal/applications/{sid}/files/{key}", files={"file": ("anything.pdf", source.read_bytes())})
        assert response.status_code == 200, response.text
    assert client.post(f"/api/portal/applications/{sid}/files/datasheet",
                       files={"file": ("x.pdf", b"not really a pdf")}).status_code == 400

    sent = json.loads((config.DATA / "startups" / "TR1" / "submission.json").read_text(encoding="utf-8"))
    typed = {key: {f["key"]: "" for f in s["fields"]} for key, s in slots.items()}
    typed["licence_copy"].update(licence_no="AIS-DEMO-6001", model="BT-140X")
    typed["datasheet"].update(capacity_mah="5000", current_ma="400", model="BT-140X")
    for values in typed.values():
        for key in values:
            values[key] = values[key] or {"report_date": "2026-05-10", "lab_name": "x", "lab_no": "x"}.get(key, "1")
    body = {"company_name": "BusTrack Kovai Pvt Ltd", "proposal": "We fit trackers in 200 buses.",
            "details": {k: sent[k] for k in ("cin", "dpiit_no", "gstin", "udyam_no", "incorporated", "registered_state")},
            "cost": sent["cost_sheet"], "values": typed}
    view = client.put(f"/api/portal/applications/{sid}", json=body).json()
    assert view["required_done"] == view["required_total"]
    assert (config.APP_DATA / "uploads" / pid / sid / "cost_sheet.pdf").exists()      # named by slot, not by card
    assert not view["missing"], view["missing"]
    assert client.post(f"/api/portal/applications/{sid}/submit").status_code == 200

    as_officer(client)
    result = client.post(f"/api/problems/{pid}/run").json()
    mine = result["results"][0]
    codes = {f["code"] for f in mine["findings"]}
    assert mine["company_name"] == "BusTrack Kovai Pvt Ltd" and "blacklist" not in codes
    assert any(f["status"] == "met" for f in mine["findings"] if f["agent"] == "Record agent")
    assert "value_not_found" in codes                       # typed lab name "x" is not in the report
    status = {s["key"]: s["status"] for s in client.get(f"/api/portal/applications/{sid}").json()["slots"]}
    assert status["licence_copy"] == "Verified"


def test_unknown_numbers_need_a_manual_check(client):
    problem = new_problem(client)
    pid = problem["id"]
    client.post(f"/api/problems/{pid}/publish")
    new_company(client, "New Startup Pvt Ltd")
    sid = client.post(f"/api/portal/problems/{pid}/applications", json={}).json()["id"]
    import db
    startup = db.get("startups", sid)
    startup.update(details={"cin": "U72900TN2025PTC999999", "dpiit_no": "DIPP999999", "gstin": "33AAKCK1234F1ZX"}, submitted=True)
    db.put("startups", sid, startup, pid)
    as_officer(client)
    result = client.post(f"/api/problems/{pid}/run").json()["results"][0]
    statuses = {f["card_id"]: f["status"] for f in result["findings"] if f["agent"] == "Record agent"}
    assert statuses["E-01"] == "manual" and statuses["E-02"] == "manual"
    assert statuses["E-03"] == "not_met"                     # found, but held by another company
    assert not any(g["card_id"] in ("E-01", "E-02") for g in result["gate_failures"])


def test_records_can_be_added_and_used(client):
    as_officer(client)
    row = client.post("/api/records/dpiit", json={"dpiit_no": "DIPP777777", "company_name": "New Startup Pvt Ltd",
                                                  "cin": "", "recognised_on": "2026-01-01", "valid_till": "2030-01-01",
                                                  "status": "Recognised"}).json()
    tables = {t["name"]: t for t in client.get("/api/records").json()}
    assert any(r["dpiit_no"] == "DIPP777777" for r in tables["dpiit"]["rows"])
    assert client.delete(f"/api/records/dpiit/{row['_id']}").status_code == 200
    assert client.post("/api/records/nonsense", json={}).status_code == 404


def test_answer_key(client):
    as_officer(client)
    key = client.get("/api/answer-key").json()
    assert key["caught"] == key["total"] == 61


def test_ai_cards_are_checked_by_code(client, monkeypatch):
    reply = {"title": "Bus safety", "domain": "transport", "scale": "200 buses", "questions": ["By when?"],
             "requirements": [{"type": "goal", "text": "Panic alert reaches the control room fast", "priority": "must",
                               "source": "department", "kind": "numbers", "licence_type": "", "proof_needed": [],
                               "weight": 20, "conditions": [{"metric": "alert_latency_s", "op": "max", "number": 3, "text": ""}]}]}
    monkeypatch.setattr(config, "llm_key", lambda: "test-key")
    monkeypatch.setattr(llm, "_create", lambda prompt, effort, extra: json.dumps(reply))
    problem = new_problem(client)
    invented = next(c for c in problem["cards"] if c["text"].startswith("Panic alert"))
    assert invented["source"] == "ai_suggestion" and invented["priority"] == "should"    # 3 s was never written
    assert any(c["kind"] == "licence" for c in problem["cards"])                         # AIS-140 always checked
