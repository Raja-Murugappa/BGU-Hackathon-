"""Collusion check: signs that applicants are not really competing. Each sign is a manual check, never a red flag."""
from agents import collusion


def bid(sid, name, price=6000, author="", documents=None, running=60000, created=""):
    return {"startup_id": sid, "company_name": name, "product_name": f"{name} tracker",
            "cost_sheet": {"one_time": [{"item": "GPS tracker", "qty": 200, "unit_price_inr": price}],
                           "running_per_year": [{"item": "Hosting", "amount_inr": running}]},
            "documents": documents or {},
            "pdf_meta": {"datasheet.pdf": {"author": author, "creator": "", "created": created}} if author else {}}


def codes(me, others, problem=None):
    return {f.code for f in collusion.run(me, [me, *others], problem)}


def test_independent_bidders_raise_nothing():
    a, b = bid("A", "Alpha", 6000, "anonymous"), bid("B", "Beta", 5800, "anonymous", running=90000)
    assert collusion.run(a, [a, b], {"budget_inr_3yr": 3000000}) == []


def test_a_shared_pdf_author_is_flagged_but_the_default_author_is_not():
    a, b = bid("A", "Alpha", author="R. Kumar Bid Services"), bid("B", "Beta", 5800, "R. Kumar Bid Services", running=90000)
    found = collusion.run(a, [a, b])
    assert [f.code for f in found] == ["shared_pdf_author"]
    assert found[0].status == "manual" and not found[0].red_flag and found[0].card_id == "GENERAL"
    assert collusion.run(bid("A", "Alpha", author="Anonymous"), [bid("A", "Alpha", author="Anonymous"),
                                                                 bid("B", "Beta", 5800, "Anonymous")]) == []


def test_identical_cost_sheets_are_flagged_one_changed_price_is_not():
    a = bid("A", "Alpha")
    assert "identical_cost_sheet" in codes(a, [bid("B", "Beta")])
    assert "identical_cost_sheet" not in codes(a, [bid("B", "Beta", 6100)])


def test_bids_packed_just_under_the_budget_cap_are_flagged():
    cap = {"budget_inr_3yr": 1_500_000}          # 200 x price + 3 x 60,000 a year
    cluster = [bid(f"S{i}", f"Firm{i}", 6500 + i * 10, running=60000 + i) for i in range(4)]
    assert "price_cluster" in codes(cluster[0], cluster[1:], cap)
    spread = [bid("S0", "Firm0", 4000), bid("S1", "Firm1", 5000), bid("S2", "Firm2", 6500), bid("S3", "Firm3", 5900)]
    assert "price_cluster" not in codes(spread[2], [spread[0], spread[1], spread[3]], cap)


def test_the_same_measured_results_in_two_companies_lab_reports_are_flagged():
    lines = "Result: average alert latency 7.9 s over 500 tests\nResult: battery lasted 8.2 hours at 450 mA"
    a = bid("A", "Alpha", documents={"lab_test_report.pdf": f"Tested for: Alpha\n{lines}"})
    b = bid("B", "Beta", 5800, documents={"lab_test_report.pdf": f"Tested for: Beta\n{lines}"}, running=90000)
    assert "shared_proof_text" in codes(a, [b])
    own = bid("B", "Beta", 5800, documents={"lab_test_report.pdf": "Result: latency 9.1 s over 300 tests\nResult: 6 hours"},
              running=90000)
    assert "shared_proof_text" not in codes(a, [own])


def test_a_single_applicant_has_nobody_to_collude_with():
    a = bid("A", "Alpha")
    assert collusion.run(a, [a], {"budget_inr_3yr": 1_500_000}) == []


def test_a_copied_cost_sheet_with_every_price_nudged_is_flagged():
    a = bid("A", "Alpha", 6000, running=60000)
    assert "scaled_cost_sheet" in codes(a, [bid("B", "Beta", 6180, running=61800)])           # +3% on every line
    assert "scaled_cost_sheet" in codes(a, [bid("B", "Beta", 5820, running=58200)])           # -3% on every line
    assert "scaled_cost_sheet" not in codes(a, [bid("B", "Beta", 6180, running=90000)])       # lines move differently
    assert "scaled_cost_sheet" not in codes(a, [bid("B", "Beta", 9000, running=90000)])       # 50% apart is just another price


def test_creation_time_only_adds_to_a_shared_author():
    near = ("D:20260315101500+05'30'", "D:20260315102200+05'30'")
    far = ("D:20260315101500+05'30'", "D:20260401090000+05'30'")
    a = bid("A", "Alpha", author="R. Kumar Bid Services", created=near[0])
    close = collusion.run(a, [a, bid("B", "Beta", 5800, "R. Kumar Bid Services", running=90000, created=near[1])])
    apart = collusion.run(a, [a, bid("B", "Beta", 5800, "R. Kumar Bid Services", running=90000, created=far[1])])
    assert "within 10 minutes" in close[0].reason and "within 10 minutes" not in apart[0].reason
    same_time_default = bid("A", "Alpha", author="Anonymous", created=near[0])
    assert collusion.run(same_time_default, [same_time_default,
                                             bid("B", "Beta", 5800, "Anonymous", running=90000, created=near[0])]) == []
