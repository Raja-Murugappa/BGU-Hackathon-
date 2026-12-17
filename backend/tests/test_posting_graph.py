"""The posting graph must draft the same cards as agents.requirement.analyse(), on every path: rules, AI, AI failed."""
import pytest
import config
import data_loader as data
import llm
from agents import requirement
from graph import posting


@pytest.mark.parametrize("domain", data.DOMAINS)
@pytest.mark.parametrize("domain_name", ["", "Transport"])
def test_rules_path_same_as_before(domain, domain_name):
    text = data.load_problem(domain)["posted_text"]
    assert posting.analyse(text, domain_name) == requirement.analyse(text, domain_name)


AI_REPLY = {"title": "Track buses", "domain": "Transport", "scale": "200 buses", "questions": ["How many depots?"],
            "requirements": [{"type": "goal", "text": "Bus location is updated every 30 seconds", "priority": "must",
                              "source": "department", "kind": "numbers", "licence_type": "", "proof_needed": [],
                              "weight": 20, "conditions": [{"metric": "update_interval_s", "op": "max",
                                                            "number": 30, "text": ""}]}]}


@pytest.mark.parametrize("reply,engine", [(AI_REPLY, "groq"), (None, "rules")], ids=["ai_answer", "ai_failed"])
def test_ai_path_same_as_before(monkeypatch, reply, engine):
    """A stand-in for the AI, so this runs without a key or network."""
    text = data.load_problem("transport")["posted_text"]
    monkeypatch.setattr(llm, "structured", lambda prompt, schema: (reply, "" if reply else "AI call failed"))
    monkeypatch.setattr(config, "llm_provider", lambda: "groq")
    new = posting.analyse(text, "")
    assert new == requirement.analyse(text, "")
    assert new["engine"] == engine
