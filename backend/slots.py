"""Turns requirement cards into the documents a startup is asked for. The rules are in document_slots.json."""
import json
import config

CFG = json.loads((config.BACKEND / "document_slots.json").read_text(encoding="utf-8"))
ACCEPTED, MAX_BYTES = ["pdf", "jpg", "png"], 10 * 1024 * 1024
CHECKS = {"budget": "3-year cost maths and reference prices", "licence": "licence record, holder, model and expiry",
          "audit": "audit record and age", "lab": "accredited lab list", "patent": "patent record, owner and status",
          "battery": "battery maths", "numbers": "typed value found in the document and meets the limit",
          "document": "document supports the requirement", "eligibility": "government records"}
BATTERY_FIELDS = [{"key": "capacity_mah", "label": "Battery capacity (mAh)"}, {"key": "current_ma", "label": "Average current (mA)"}]


def slot_keys(card: dict) -> list[str]:
    """The documents that can prove one card. The first is the main one."""
    kind = card["kind"]
    if kind == "eligibility":
        return ["company_certificate"]
    if kind in CFG["by_kind"]:
        return [CFG["by_kind"][kind]]
    wanted = [CFG["aliases"].get(p, p) for p in card.get("proof_needed", [])]
    found = list(dict.fromkeys(k for k in wanted if k in CFG["slot_types"]))
    return found or [CFG["by_type"].get(card["type"], "pilot_report")]


def generate(cards: list[dict], patent_rule: str = "preferred") -> list[dict]:
    """One slot per document: a document that proves two cards is asked for once and linked to both."""
    slots = {}
    for card in cards:
        if card["kind"] == "patent" and patent_rule == "not_needed":
            continue
        for position, key in enumerate(slot_keys(card)):
            kind = CFG["slot_types"][key]
            slot = slots.setdefault(key, {"key": key, "title": kind["title"], "question": kind["question"],
                                          "section": kind["section"], "linked": [], "requirements": [], "required": False,
                                          "accepted_types": ACCEPTED, "fields": list(kind["fields"]), "checks": []})
            slot["linked"].append(card["id"])
            slot["requirements"].append(card["text"])
            if card["priority"] == "must" and position == 0:
                slot["required"] = True
            if CHECKS[card["kind"]] not in slot["checks"]:
                slot["checks"].append(CHECKS[card["kind"]])
            if position:
                continue                           # typed values are asked for on the main document only
            extra = list(BATTERY_FIELDS) if card["kind"] == "battery" else []
            extra += [{"key": c["metric"], "label": CFG["metrics"].get(c["metric"], {}).get(
                "label", c["metric"].replace("_", " ").capitalize())} for c in card["conditions"]
                if card["kind"] in ("numbers", "battery") or c["metric"] == "data_region"]
            slot["fields"] += [f for f in extra if f["key"] not in [x["key"] for x in slot["fields"]]]
            if card["kind"] == "licence":
                slot["title"] = CFG["licence_titles"].get(card["licence_type"], kind["title"])
            metric = next((c["metric"] for c in card["conditions"] if c["metric"] in CFG["metrics"]), None)
            if card["kind"] == "numbers" and metric and slot["title"] == kind["title"]:
                slot["title"] = CFG["metrics"][metric]["title"]
    for slot in slots.values():
        slot["why_needed"] = "The department requires: " + "; ".join(r.rstrip(". ") for r in slot["requirements"]) + "."
    return list(slots.values())
