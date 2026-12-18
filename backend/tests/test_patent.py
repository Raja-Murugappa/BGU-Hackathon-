"""The two public patent documents, and the patent agent's own rules."""
import pytest
from fastapi.testclient import TestClient
import answer_key
import names
from agents import patent
from main import app
from helpers import as_officer
from verify import check_problem

CARD = {"id": "R-07", "check": ["patent_agent"]}
PROBLEM = {"posted_text": "irrigation water system for farmers", "cards": []}


def finding(company, number, text, complete=True, images=()):
    startup = {"company_name": company, "documents": {"patent_status.pdf": text}, "images": list(images),
               "records_complete": complete,
               "answers": {"R-07": {"claimed_values": {"patent_no": number}, "evidence_files": ["patent_status.pdf"]}}}
    return patent.run(startup, PROBLEM, [CARD])[0]


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_names_are_compared_fairly():
    assert names.same("GreenDrip Analytics Pvt. Ltd.", "greendrip analytics private limited")
    assert names.owners("1.Sowmya M.R. 2.Dr. Santosh Kumar M.B.") == names.owners("Dr. Santosh Kumar M.B., Sowmya M.R.")
    assert names.owns("Sowmya M.R.", "Sowmya M.R., Dr. Santosh Kumar M.B.")


def test_number_not_in_the_file_unknown_number_and_picture(client):
    assert finding("A", "400791", "Patent No. : 111111").code == "patent_number_not_in_file"
    unknown = finding("A", "999999", "Patent No. : 999999", complete=False)
    assert unknown.status == "manual" and unknown.code == "manual_check"
    assert finding("A", "400791", "", images=["patent_status.pdf"]).code == "image_review"


def test_the_real_documents(client):
    ag = check_problem("demo-agriculture", False, answer_key.IDS["agriculture"])["results"]
    ag2 = next(r for r in ag if r["startup_id"] == "AG2")
    mine = next(f for f in ag2["findings"] if f["agent"] == "Patent agent")
    assert mine["code"] == "patent_owner" and mine["red_flag"] and "Santosh" in mine["reason"]
    assert ag[0]["startup_id"] == "AG1" and ag2["rank"] > 1 and not ag2["rejected"]

    cvr = check_problem("demo-public_safety", False, ["CVR"])["results"][0]
    mine = next(f for f in cvr["findings"] if f["agent"] == "Patent agent")
    assert not mine["red_flag"] and "not granted yet" in mine["reason"] and mine["status"] == "manual"
    assert cvr["label"] == "Real patent holder, test record"


def test_officer_check_is_saved_and_survives_a_rerun(client):
    as_officer(client)
    pid = "demo-agriculture"
    client.post(f"/api/problems/{pid}/run")
    body = {"number": "400791", "result": "does_not_match", "officer": "Test Officer", "notes": "Owner differs"}
    assert client.put(f"/api/problems/{pid}/patent-checks/AG2", json=body).status_code == 200
    client.post(f"/api/problems/{pid}/run")
    saved = client.get(f"/api/problems/{pid}/run").json()["patent_checks"]["AG2:400791"]
    assert saved["officer"] == "Test Officer" and saved["checked_at"]
