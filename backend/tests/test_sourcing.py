"""Supplier search (W4): catalogue products matched to a problem, then put through the application checks."""
import pytest
from fastapi.testclient import TestClient
from agents import sourcing
from helpers import as_officer
from main import app

CLEAN = {"agriculture": "PAG1", "education": "PED1", "public_safety": "PPS1", "transport": "PTR5",
         "health_care": "PHC1"}


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:          # runs the startup step, which loads the sample data
        yield c


def test_words_and_bm25_prefer_the_rare_matching_word():
    docs = [sourcing.words("GPS tracker with panic button"), sourcing.words("soil moisture sensor with SMS"),
            sourcing.words("GPS tracker for fleets")]
    scores = sourcing.bm25(sourcing.words("panic buttons and GPS trackers"), docs)
    assert scores[0][0] > scores[2][0] > scores[1][0] == 0
    assert scores[0][1][0] == "panic"          # the rarer word explains the match first


@pytest.mark.parametrize("domain", list(CLEAN))
def test_suggestions_stay_in_the_field_and_the_clean_product_comes_first(client, domain):
    found = client.get(f"/api/problems/demo-{domain}/suppliers").json()
    assert found["searched"] >= 19 and found["suppliers"]
    assert {s["category"] for s in found["suppliers"]} == {domain}
    first = found["suppliers"][0]
    assert first["product_id"] == CLEAN[domain] and first["check"]["group"] == "recommended"
    assert first["coverage"]["covered"] == first["coverage"]["total"]


def test_a_debarred_seller_is_never_suggested(client):
    found = client.get("/api/problems/demo-transport/suppliers").json()
    assert "PTR4" not in {s["product_id"] for s in found["suppliers"]}      # TR4's company is blacklisted


def test_problems_found_by_the_checks_are_shown(client):
    found = {s["product_id"]: s for s in client.get("/api/problems/demo-agriculture/suppliers").json()["suppliers"]}
    fake = found["PAG3"]["check"]                                           # DPIIT number not in the registry
    assert fake["rejected"] and fake["group"] == "not_eligible" and fake["gate_failures"]


def test_a_new_problem_nobody_applied_to(client):
    body = {"title": "School van tracking", "department": "Demo Corporation (fictional)", "domain": "transport",
            "text": "GPS trackers with a panic button for 300 school vans. Location every 10 seconds, 8 hours on "
                    "battery during power cuts, AIS-140 certified.", "budget_inr_3yr": 3000000, "scale": "300 vans",
            "patent_rule": "not_needed", "deadline": ""}
    as_officer(client)
    pid = client.post("/api/problems", json=body).json()["id"]
    found = client.get(f"/api/problems/{pid}/suppliers").json()["suppliers"]
    assert found[0]["product_id"] == "PTR5" and not found[0]["already_applied"]
    assert all(s["category"] == "transport" for s in found)


def test_unknown_problem(client):
    assert client.get("/api/problems/p0/suppliers").status_code == 404
