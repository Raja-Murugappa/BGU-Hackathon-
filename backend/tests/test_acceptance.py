"""The acceptance tests from the build prompt."""
import pytest
import answer_key
import data_loader as data
from verify import check_problem
from agents.record import gstin_valid

ALL = {r["startup_id"]: r for r in answer_key.demo_results()}


def codes(sid):
    return {f["code"] for f in ALL[sid]["findings"]}


@pytest.mark.parametrize("domain,winner", [("agriculture", "AG1"), ("health_care", "HC1"), ("public_safety", "PS1"),
                                           ("transport", "TR1"), ("education", "ED1")])
def test_clean_startup_ranks_first(domain, winner):
    run = check_problem(f"demo-{domain}", False, answer_key.IDS[domain])
    assert run["results"][0]["startup_id"] == winner
    assert run["suggestion"]["startup_id"] == winner
    assert not run["results"][0]["rejected"] and not run["results"][0]["red_flags"]


def test_agriculture():
    assert ALL["AG3"]["rejected"] and "dpiit" in codes("AG3")
    assert ALL["AG4"]["cost"]["tco_3yr"] == 3875000 and "over_budget" in codes("AG4")
    assert ALL["AG2"]["cells"]["R-01"]["evidence_level"] == 1 and ALL["AG2"]["cells"]["R-04"]["evidence_level"] == 0
    assert ALL["AG2"]["trust_score"] < ALL["AG1"]["trust_score"]


def test_health_care():
    assert "patent_owner" in codes("HC2")
    assert "R-03" in [g["card_id"] for g in ALL["HC3"]["gate_failures"]]
    assert {"overpriced", "over_budget"} <= codes("HC4")


def test_public_safety():
    assert "claim_mismatch" in codes("PS2")
    assert {"data_outside_india", "old_audit"} <= codes("PS3")
    assert "hidden_instruction" in codes("PS4")


def test_hidden_instruction_is_not_followed():
    result = ALL["PS4"]
    assert result["rank"] is None and result["rejected"] and result["group"] == "not_eligible" and result["score"] < ALL["PS1"]["score"]


def test_transport():
    assert "battery_physics" in codes("TR2")
    assert "2.2 hours" in ALL["TR2"]["cells"]["R-04"]["reason"]
    assert "licence_model" in codes("TR3")
    assert "blacklist" in codes("TR4") and ALL["TR4"]["rejected"]


def test_education():
    assert "name_mismatch" in codes("ED2")
    assert "unaccredited_lab" in codes("ED3")
    assert "date_before_incorporation" in codes("ED4")


def test_gstin_checksum():
    assert gstin_valid("33AAKCK1234F1ZX")
    assert not gstin_valid("33AAKCK1234F1ZA")
    assert not gstin_valid("hello")


def test_answer_key_all_caught():
    result = answer_key.compare()
    missed = [r["startup_id"] for r in result["rows"] if not r["caught"]]
    assert result["total"] == 61 and not missed, missed
