import re
import slots

TYPES = ["goal", "budget", "component", "material", "standard", "patent", "data", "security", "safety",
         "deployment", "integration", "content", "accessibility", "quality", "eligibility"]


def card(kind_of_card, cid="R-01", kind="document", **extra):
    return {"id": cid, "type": kind_of_card, "text": "A plain requirement", "priority": "must", "kind": kind,
            "conditions": [], "proof_needed": [], "licence_type": "", **extra}


def test_every_requirement_type_gets_a_named_slot():
    for name in TYPES:
        made = slots.generate([card(name, kind="eligibility" if name == "eligibility" else "document")])
        assert made and not re.search(r"\bR-?\d", made[0]["title"] + made[0]["why_needed"])
        assert made[0]["required"] and made[0]["accepted_types"] == ["pdf", "jpg", "png"]


def test_one_document_for_two_cards_is_asked_once():
    made = slots.generate([card("goal", "R-01"), card("goal", "R-02")])
    assert len(made) == 1 and made[0]["linked"] == ["R-01", "R-02"]


def test_patent_slot_only_when_wanted():
    assert not slots.generate([card("patent", kind="patent")], "not_needed")
