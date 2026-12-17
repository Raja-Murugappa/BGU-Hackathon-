"""The LangGraph workflow must give exactly what the old orchestrator gave: same findings, scores, ranks, log and reasons.
The baseline files were saved from the old orchestrator by tests/make_baseline.py."""
import json
from pathlib import Path
import pytest
import answer_key
import config
import data_loader as data
import import_demo
import db
from verify import check_problem

BASELINE = Path(__file__).parent / "baseline"


def plain(result: dict):
    return json.loads(json.dumps(result, sort_keys=True, default=str))


@pytest.fixture(scope="module", autouse=True)
def demo():
    if not all(db.get("problems", f"demo-{d}") for d in data.DOMAINS):
        import_demo.run()


@pytest.mark.parametrize("use_graph", [True, False], ids=["langgraph", "orchestrator"])
@pytest.mark.parametrize("domain", data.DOMAINS)
def test_same_as_baseline(domain, use_graph, monkeypatch):
    monkeypatch.setattr(config, "USE_LANGGRAPH", use_graph)
    expected = json.loads((BASELINE / f"{domain}.json").read_text(encoding="utf-8"))
    assert plain(check_problem(f"demo-{domain}", False, answer_key.IDS[domain])) == expected


def test_graph_runs_with_no_startups():
    from graph import evaluation
    out = evaluation.evaluate({"posted_text": "", "budget_inr_3yr": 0, "cards": []}, [], [], False)
    assert out["results"] == [] and out["log"] == [] and out["suggestion"] is None
