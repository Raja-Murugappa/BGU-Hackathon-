"""The website's workflow: problem -> cards -> startups -> agents -> officer's choice."""
import json
from fastapi.testclient import TestClient
import config
import data_loader as data
import llm
from main import app
from orchestrator import run_problem

client = TestClient(app)


def sample(name="transport"):
    return client.post("/api/projects/sample", json={"domain": name}).json()


def approve_and_run(pid):
    client.post(f"/api/projects/{pid}/approve")
    reply = client.post(f"/api/projects/{pid}/run")
    assert reply.status_code == 200, reply.text
    return {r["startup_id"]: r for r in reply.json()["results"]}


def codes(result):
    return {f["code"] for f in result["findings"]}


def test_sample_projects_score_like_the_answer_key():
    for name in data.DOMAINS:
        results = approve_and_run(sample(name)["id"])
        expected = {r["startup_id"]: (r["rank"], r["score"]) for r in run_problem(name)["results"]}
        assert {k: (v["rank"], v["score"]) for k, v in results.items()} == expected


def test_agents_wait_for_approval():
    project = sample()
    assert client.post(f"/api/projects/{project['id']}/run").status_code == 409
    goals = {g["agent"]: g["goals"] for g in project["goals"]}
    assert any("battery" in x["goal"].lower() for x in goals["Spec and cost agent"])


def test_officer_edits_change_what_the_agents_require():
    project = sample()
    cards = project["cards"]
    battery = next(c for c in cards if c["kind"] == "battery")
    battery["conditions"][0]["value"] = 12            # was 8 hours
    changed = client.put(f"/api/projects/{project['id']}/cards", json={"cards": cards}).json()
    assert changed["approved_at"] is None
    results = approve_and_run(project["id"])
    assert results["TR3"]["cells"][battery["id"]]["status"] != "met"     # 11.4 hours is now too little


def test_officer_adds_a_new_card():
    project = sample("public_safety")
    new = {"text": "Uses a CDSCO licence", "kind": "licence", "licence_type": "CDSCO", "priority": "must"}
    cards = client.put(f"/api/projects/{project['id']}/cards", json={"cards": project["cards"] + [new]}).json()["cards"]
    added = cards[-1]["id"]
    assert added not in [c["id"] for c in project["cards"]]
    assert approve_and_run(project["id"])["PS1"]["rejected"]


def test_bad_card_is_refused():
    project = sample()
    bad = {"text": "Battery backup", "kind": "battery"}       # no number
    assert client.put(f"/api/projects/{project['id']}/cards", json={"cards": [bad]}).status_code == 422


def test_new_statement_then_upload_documents():
    text = data.load_problem("transport")["posted_text"]
    project = client.post("/api/projects", json={"text": text}).json()
    kinds = {c["kind"] for c in project["cards"]}
    assert {"eligibility", "licence", "battery", "budget"} <= kinds and project["engine"] == "rules"
    pid = project["id"]
    for sid in ("TR1", "TR2"):
        folder = config.ROOT / "sample_uploads" / sid
        files = [("files", (p.name, p.read_bytes())) for p in folder.iterdir()]
        reply = client.post(f"/api/projects/{pid}/startups", files=files)
        assert reply.status_code == 200, reply.text
    assert [s["details"]["company_name"] for s in reply.json()["startups"]] == [
        "BusTrack Kovai Pvt Ltd", "RouteSafe IoT Pvt Ltd"]
    results = approve_and_run(pid)
    assert results["U1"]["rank"] == 1 and not results["U1"]["rejected"]
    assert "battery_physics" in codes(results["U2"])
    assert client.get(f"/api/projects/{pid}/documents/U1/datasheet.pdf").status_code == 200
    choice = client.post(f"/api/projects/{pid}/choice", json={"startup_id": "U1"}).json()
    assert choice["chosen_at"]


def test_sample_startups_in_a_new_project():
    text = data.load_problem("public_safety")["posted_text"]
    pid = client.post("/api/projects", json={"text": text}).json()["id"]
    project = client.post(f"/api/projects/{pid}/sample-startups", json={"domain": "public_safety"}).json()
    accuracy = {"text": "Accuracy at least 95%", "kind": "numbers", "priority": "must",
                "conditions": [{"metric": "accuracy_pct", "op": "min", "value": 95}], "proof_needed": ["lab_test_report"]}
    client.put(f"/api/projects/{pid}/cards", json={"cards": project["cards"] + [accuracy]})
    results = approve_and_run(pid)
    assert "claim_mismatch" in codes(results["PS2"]) and "hidden_instruction" in codes(results["PS4"])
    assert results["PS1"]["rank"] == 1


def test_upload_rules():
    pid = sample()["id"]
    url = f"/api/projects/{pid}/startups"
    assert client.post(url, files=[("files", ("a.exe", b"x"))]).status_code == 400
    assert client.post(url, files=[("files", ("empty.txt", b"hello"))]).status_code == 400   # no company name
    assert client.get(f"/api/projects/{pid}/documents/TR1/..%2F..%2Fsubmission.json").status_code == 404
    assert client.get("/api/projects/p1").status_code == 404
    assert client.get("/api/projects/..%2Fx").status_code == 404


# ---- the Claude path, with a stand-in for the API ----
def test_claude_cards_and_reading(monkeypatch):
    card = {"type": "component", "text": "Battery backup of 8 hours", "priority": "must", "source": "department",
            "kind": "battery", "conditions": [{"metric": "battery_hours", "op": "min", "number": 8, "text": ""}],
            "licence_type": "", "proof_needed": ["datasheet"], "weight": 10}
    latency = {**card, "text": "Alert within 30 s", "kind": "numbers",
               "conditions": [{"metric": "panic_delay", "op": "max", "number": 30, "text": ""}]}
    reading = {
        "company": {"company_name": "BusTrack Kovai Pvt Ltd", "cin": "", "dpiit_no": "", "gstin": "", "udyam_no": ""},
        "answers": [{"card_id": "R-02", "claim": "Alert in 8 s", "evidence_files": ["lab_test_report.pdf"],
                     "values": [{"metric": "panic_delay", "number": 8, "text": ""}],
                     "readings": [{"file": "lab_test_report.pdf", "metric": "panic_delay", "number": 1,
                                   "quote": "Alerts always arrive in 1 s"}]}],       # not in the file
        "costs_one_time": [], "costs_per_year": []}

    def fake(prompt, effort, extra):
        if "requirement cards" in prompt.split("\n")[0]:
            return json.dumps({"title": "Bus safety", "domain": "transport", "scale": "200 buses",
                               "requirements": [card, latency], "questions": ["By when?"]})
        if prompt.startswith("Read this startup"):
            return json.dumps(reading)
        return "YES"

    monkeypatch.setattr(config, "llm_key", lambda: "test-key")
    monkeypatch.setattr(llm, "_create", fake)
    project = client.post("/api/projects", json={"text": "We need panic buttons in 200 town buses."}).json()
    assert project["engine"] == "claude" and project["questions"] == ["By when?"]
    folder = config.ROOT / "sample_uploads" / "TR1"
    files = [("files", (p.name, p.read_bytes())) for p in folder.iterdir()]
    startup = client.post(f"/api/projects/{project['id']}/startups", files=files).json()["startups"][0]
    assert startup["engine"] == "claude" and "ignored" in startup["warnings"][0]
