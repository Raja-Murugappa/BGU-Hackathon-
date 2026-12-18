"""The ranking and suggestion rules, on small made-up startups (no documents, no agents)."""
import config
import scoring
from models import Finding
from orchestrator import rank, suggest

CARDS = [
    {"id": "R-01", "text": "Accuracy at least 95%", "priority": "must", "weight": 20, "type": "goal"},
    {"id": "R-02", "text": "Total 3-year cost within budget", "priority": "must", "weight": 15, "type": "budget"},
    {"id": "R-03", "text": "Works offline", "priority": "should", "weight": 10, "type": "goal"},
]


def met(card, level):
    return Finding(card_id=card, status="met", evidence_level=level, reason=f"{card} met")


def startup(sid, findings, tco):
    result = scoring.score(CARDS, findings)
    result.update(startup_id=sid, company_name=f"Company {sid}", findings=[f.model_dump() for f in findings],
                  cost={"tco_3yr": tco}, report="")
    return result


def clean(sid, tco, r01=3, r03=3, extra=()):
    return startup(sid, [met("R-01", r01), met("R-02", 2), met("R-03", r03), *extra], tco)


def ranked(*results, **problem):
    out = rank(list(results), problem)
    return out, suggest(out, CARDS, problem)


def test_budget_card_gives_no_quality_points():
    result = clean("A", 100)
    assert result["max_points"] == 30 and result["quality"] == 100.0


def test_cheaper_equal_product_wins():
    results, suggestion = ranked(clean("A", 2_000_000), clean("B", 1_400_000))
    assert [r["startup_id"] for r in results] == ["B", "A"]
    assert results[0]["cost_score"] == 100.0 and results[1]["cost_score"] == 70.0
    assert suggestion["startup_id"] == "B"


def test_cost_weight_zero_lets_quality_decide():
    results, _ = ranked(clean("A", 2_000_000), clean("B", 1_400_000, r03=1), cost_weight=0)
    assert results[0]["startup_id"] == "A"


def test_one_issue_in_three_places_is_penalised_once():
    flag = dict(status="red_flag", reason="Issued for 'Other Pvt Ltd'", code="name_mismatch", red_flag=True)
    findings = [met("R-01", 3), met("R-02", 2), met("R-03", 3)] + [Finding(card_id=c, **flag) for c in ("R-01", "R-03", "GENERAL")]
    assert scoring.score(CARDS, findings)["penalty"] == config.RED_FLAG_PENALTY


def test_penalties_are_capped():
    flags = [Finding(card_id="GENERAL", status="red_flag", reason=f"issue {i}", code=f"c{i}", red_flag=True) for i in range(20)]
    assert scoring.score(CARDS, [met("R-01", 3), *flags])["penalty"] == config.PENALTY_CAP


def test_integrity_hold_is_never_suggested():
    borrowed = Finding(card_id="GENERAL", status="red_flag", reason="Patent belongs to another company",
                       code="patent_owner", red_flag=True)
    cheat = clean("A", 1_000_000, extra=[borrowed])         # best quality and cheapest, but on hold
    honest = clean("B", 2_000_000, r01=2)
    results, suggestion = ranked(cheat, honest)
    assert cheat["integrity_hold"] and cheat["group"] == "integrity_hold"
    assert cheat["final"] > honest["final"] and results[0]["startup_id"] == "B"
    assert suggestion["startup_id"] == "B" and suggestion["on_hold"][0]["startup_id"] == "A"


def test_not_eligible_gets_no_rank_number():
    failed = startup("A", [Finding(card_id="R-01", status="not_met", reason="Accuracy 90%")], 1_000_000)
    results, _ = ranked(failed, clean("B", 2_000_000))
    assert [(r["startup_id"], r["rank"], r["group"]) for r in results] == [("B", 1, "recommended"), ("A", None, "not_eligible")]


def test_manual_check_is_conditional_not_last():
    pending = Finding(card_id="R-03", status="manual", reason="Lab number not in our records: needs a manual check")
    strong = startup("X", [met("R-01", 3), met("R-02", 2), pending], 1_000_000)
    weak = clean("Y", 1_000_000, r01=1, r03=1)
    results, suggestion = ranked(weak, strong)
    assert results[0]["startup_id"] == "X" and results[0]["group"] == "needs_check"
    assert suggestion["conditional"] and suggestion["fallback"]["startup_id"] == "Y"
    assert any(n.startswith("Conditional") for n in suggestion["notes"])


def test_weak_winner_is_marked():
    _, suggestion = ranked(clean("A", 1_000_000, r01=1, r03=1))
    assert suggestion["strength"] == "weak" and suggestion["notes"][0].startswith("Weak candidate")


def test_close_call_and_stability():
    # A is better proven on accuracy, B on offline use: close, and the winner depends on the weights.
    a = clean("A", 1_000_000, r01=3, r03=1)
    b = clean("B", 1_000_000, r01=2, r03=3)
    results, suggestion = ranked(a, b)
    assert suggestion["runner_up"]["startup_id"] == results[1]["startup_id"]
    assert suggestion["close_call"] and suggestion["gap"] < config.CLOSE_CALL_GAP
    assert suggestion["stability"]["variations"] == 4                  # 2 weighted cards x up and down; budget skipped
    assert not suggestion["stability"]["stable"] and suggestion["stability"]["changes"]


def test_clear_winner_is_stable():
    _, suggestion = ranked(clean("A", 1_000_000), clean("B", 1_000_000, r01=1, r03=1))
    assert suggestion["stability"]["stable"] and not suggestion["close_call"]
