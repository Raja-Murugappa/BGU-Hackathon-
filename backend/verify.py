"""Turns what is stored (cards, typed values, uploaded files) into what the agents check, then runs them."""
import re
import data_loader as data
import db
import slots as slot_rules
import storage
from agents import documents as docs
from agents.spec_cost import BATTERY_RE
from cards import to_agent_card
from models import Finding
import config
import orchestrator


def evaluate(problem: dict, cards: list[dict], startups: list[dict], use_llm: bool,
             include_promises: bool = False) -> dict:
    """The LangGraph workflow, or the old orchestrator when USE_LANGGRAPH=0. Same input, same output."""
    if config.USE_LANGGRAPH:
        from graph import evaluation
        return evaluation.evaluate(problem, cards, startups, use_llm, include_promises=include_promises)
    return orchestrator.evaluate(problem, cards, startups, use_llm, include_promises=include_promises)

# Typed values that code can point to in a document, and the label the checks look for.
LABELS = {"capacity_mah": "Battery capacity", "current_ma": "Average current", "lab_no": "Lab accreditation no.",
          "lab_name": "Issued by", "report_date": "Report date", "model": "Model", "data_region": "Data centre region"}
UNITS = {"capacity_mah": " mAh", "current_ma": " mA"}
NOT_CROSS_CHECKED = ("battery_hours", "battery_months")      # the claim is tested by the battery maths instead


def number(value) -> float | None:
    try:
        return float(str(value).replace(",", "").rstrip("% "))
    except ValueError:
        return None


def found_in(text: str, value: str) -> str:
    """The line of the document that states the value, or ""."""
    wanted = number(value)
    # A typed "93" matches a document's "93.1": the startup rounded it. "98" never matches "91".
    places = len(str(value).strip().rstrip("% ").partition(".")[2])
    margin = 0.5 * 10 ** -places + 1e-9
    for line in text.splitlines():
        if wanted is not None:
            plain = re.sub(r"(?<=\d),(?=\d)", "", line)
            if any(abs(float(n) - wanted) <= margin for n in re.findall(r"(?<![\d.])\d+(?:\.\d+)?", plain)):
                return line.strip()
        elif " ".join(value.lower().split()) in " ".join(line.lower().split()):
            return line.strip()
    return ""


def stated(text: str, key: str) -> str:
    """The value a document states for a typed field, read the way the checks read it, or ""."""
    if key in BATTERY_RE:
        match = re.search(BATTERY_RE[key], text)
        return match.group(1).replace(",", "") if match else ""
    if key in docs.PATTERNS:
        value = docs.number(text, key)[0]
        return f"{value:g}" if value is not None else ""
    return data.field(text, LABELS[key]) if key in LABELS else ""


def cross_check(startup: dict, cards: list[dict], slots: list[dict], stored: dict) -> list[dict]:
    """Every typed value that is NOT written in its own document."""
    out, by_id = [], {c["id"]: c for c in cards}
    for slot in slots:
        name, text = stored.get(slot["key"], ("", ""))
        values = dict(startup["values"].get(slot["key"], {}))
        if slot["key"] == "company_certificate":
            values["cin"] = startup["details"].get("cin", "")
        labels = {f["key"]: f["label"] for f in slot["fields"]} | {"cin": "CIN"}
        for key, value in values.items():
            if not text or not str(value).strip() or key in NOT_CROSS_CHECKED or found_in(text, str(value)):
                continue
            card = next((i for i in slot["linked"] if key in [c["metric"] for c in by_id[i]["conditions"]]),
                        slot["linked"][0] if slot["linked"] else "")
            out.append({"card_id": card, "slot": slot["key"], "file": name, "key": key,
                        "reason": f"{labels.get(key, key)}: '{value}' was not found in {slot['title']}"})
    return out


def pdf_meta(startup: dict) -> dict:
    """{file name: {author, creator}} for the startup's PDFs, for the collusion check. Unreadable files are skipped."""
    from pypdf import PdfReader
    out = {}
    for doc in db.rows("documents", startup["id"]):
        try:
            meta = PdfReader(str(storage.path(startup, doc["filename"]))).metadata or {}
        except Exception:
            continue
        out[doc["filename"]] = {"author": str(meta.get("/Author") or ""), "creator": str(meta.get("/Creator") or ""),
                                "created": str(meta.get("/CreationDate") or "")}
    return out


def agent_startup(problem: dict, startup: dict, cards: list[dict], slots: list[dict], use_llm: bool = False) -> dict:
    stored = storage.files(startup)
    texts = {name: text for name, text in stored.values() if text}
    images = [name for name, text in stored.values() if not text]

    for slot, (name, text) in stored.items():
        if not text:
            continue
        for key, value in startup["values"].get(slot, {}).items():
            line = found_in(text, str(value)) if str(value).strip() else ""
            if key in LABELS and line and not data.field(text, LABELS[key]):      # state it the way checks read it
                texts[name] += f"\n{LABELS[key]}: {value}{UNITS.get(key, '')}"

    answers, readings = {}, {}
    demo = "links" in startup
    for card in cards:
        if card["kind"] in ("eligibility", "budget"):
            continue
        cid = card["id"]
        linked = [s["key"] for s in slots if cid in s["linked"]]
        proof = [stored[k][0] for k in linked if k in stored]
        metrics = [c["metric"] for c in card["conditions"]]
        claimed = {}
        for key in linked:
            for field, value in startup["values"].get(key, {}).items():
                if str(value).strip() and field in metrics + ["licence_no", "model", "audit_no", "patent_no"]:
                    claimed[field] = number(value) if field in metrics and number(value) is not None else str(value).strip()
        claim = ", ".join(f"{k.replace('_', ' ')} {v:g}" if isinstance(v, float) else str(v) for k, v in claimed.items())
        if demo and cid in startup["known"]:                    # demo startups keep their own claims and proof
            if cid not in startup["links"]:
                continue
            proof, claimed, claim = startup["links"][cid], dict(startup["claimed"][cid]), startup["claims"][cid]
        elif not proof and not claimed:
            continue
        for condition in card["conditions"]:
            metric = condition["metric"]
            if condition["op"] == "equals" and metric != "data_region" and proof:
                claimed.setdefault(metric, condition["value"])
            for name in proof:                                  # a typed number the text patterns cannot find
                typed = number(claimed.get(metric))
                if typed is not None and name in texts and docs.number(texts[name], metric)[0] is None:
                    line = found_in(texts[name], f"{typed:g}")
                    if line:
                        readings.setdefault(name, {})[metric] = {"value": typed, "quote": line}
        answers[cid] = {"claim": claim or f"{len(proof)} document(s) uploaded", "claimed_values": claimed, "evidence_files": proof}

    extra = [Finding(card_id=p["card_id"], status="not_met", reason=p["reason"], evidence_file=p["file"],
                     agent="Intake agent", code="value_not_found") for p in cross_check(startup, cards, slots, stored)
             if p["key"] != "patent_no"]                 # the patent agent reports this one itself
    details = startup["details"]
    company = data.find("companies", "cin", details.get("cin", ""))
    return {**details, "startup_id": startup["id"], "company_name": startup["company_name"],
            "incorporated": company["incorporated"] if company else details.get("incorporated", ""),
            "documents": texts, "images": images, "readings": readings, "answers": answers, "cost_sheet": startup["cost"],
            "proposal": startup["proposal"], "application": "", "records_complete": problem["records_complete"],
            "ai_reader": use_llm, "pdf_meta": pdf_meta(startup),
            "extra_findings": extra, "label": startup.get("label", "")}


def check_problem(problem_id: str, use_llm: bool, startup_ids: list[str] | None = None,
                  include_promises: bool = False) -> dict:
    """Runs every agent over the submitted startups of one published problem."""
    problem = db.get("problems", problem_id)
    cards, slots = db.rows("cards", problem_id), db.rows("slots", problem_id)
    startups = [s for s in db.rows("startups", problem_id)
                if s["submitted"] and (startup_ids is None or s["id"] in startup_ids)]
    agent_cards = [to_agent_card(c) for c in cards]
    wanted = {"posted_text": problem["text"], "budget_inr_3yr": problem["budget_inr_3yr"], "cards": agent_cards,
              "cost_weight": problem.get("cost_weight"), "quality_bar": problem.get("quality_bar")}
    agent_startups = [agent_startup(problem, s, cards, slots, use_llm) for s in startups]
    result = evaluate(wanted, agent_cards, agent_startups, use_llm, include_promises=include_promises)
    if use_llm and config.USE_INVESTIGATOR and config.llm_key():
        from agents import investigator
        result["investigations"] = investigator.run_all(result["results"], agent_startups, agent_cards)
    titles = {c["id"]: c["text"] for c in cards}
    result["titles"] = titles
    return result
