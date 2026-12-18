"""The officer's side: a problem, its requirement cards and the document slots made from them."""
import re
import shutil
import time
from datetime import datetime
import cards as card_tools
import config
import db
import slots
from agents import requirement

ID = re.compile(r"(demo-[a-z_]+|p\d+)")


def now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def load(pid: str) -> dict:
    problem = db.get("problems", pid) if ID.fullmatch(pid) else None
    if not problem:
        raise KeyError(pid)
    return problem


def save(problem: dict):
    db.put("problems", problem["id"], problem)


def set_cards(problem: dict, cards: list[dict]):
    """Eligibility gates are fixed. Other cards keep their ID. Slots are made again and old results dropped."""
    seen = set()
    out = [card_tools.from_problem_card(c) for c in slots.CFG["eligibility_cards"]]
    for item in cards:
        if item["kind"] == "eligibility":
            continue
        if not re.fullmatch(r"R-\d{2,3}", item.get("id", "")) or item["id"] in seen:
            item = {**item, "id": f"R-{problem['next_id']:02d}"}
        seen.add(item["id"])
        problem["next_id"] = max(problem["next_id"], int(item["id"][2:]) + 1)
        out.append(item)
    pid = problem["id"]
    db.replace("cards", pid, [(f"{pid}:{c['id']}", c) for c in out])
    db.replace("slots", pid, [(f"{pid}:{s['key']}", s) for s in slots.generate(out, problem["patent_rule"])])
    db.delete("results", pid)
    problem.update(budget_inr_3yr=card_tools.budget_of(out), status="draft", choice=None)
    save(problem)


def create(form: dict) -> dict:
    """form: title, domain, department, text, budget_inr_3yr, scale, patent_rule, deadline."""
    if config.USE_LANGGRAPH:
        from graph import posting
        result = posting.analyse(form["text"], form["domain"])
    else:
        result = requirement.analyse(form["text"], form["domain"])
    cards = [c for c in result["cards"] if c["kind"] not in ("budget", "patent")]
    budget, rule = form["budget_inr_3yr"], form["patent_rule"]
    cards.append(requirement.card(f"Total 3-year cost within Rs {budget / 100000:g} lakh", "budget", weight=15,
                                  type="budget", conditions=[("tco_3yr_inr", "max", float(budget))]))
    if rule != "not_needed":
        cards.append(requirement.card(f"Patent {rule}", "patent", "must" if rule == "required" else "nice",
                                      weight=5, type="patent"))
    problem = {**form, "id": f"p{time.time_ns() // 1_000_000}", "created_at": now(), "next_id": 1,
               "records_complete": False, "questions": result["questions"], "engine": result["engine"],
               "engine_note": result["engine_note"], "status": "draft", "choice": None}
    set_cards(problem, [card_tools.Card(**c).model_dump() for c in cards])
    return problem


def publish(problem: dict):
    problem["status"] = "published"
    save(problem)


def delete(pid: str):
    load(pid)
    for startup in db.rows("startups", pid):
        db.replace("documents", startup["id"], [])
    for table in ("startups", "cards", "slots", "patent_checks"):
        db.replace(table, pid, [])
    db.delete("results", pid)
    db.delete("recognitions", pid)
    db.delete("problems", pid)
    shutil.rmtree(config.APP_DATA / "uploads" / pid, ignore_errors=True)


def view(problem: dict) -> dict:
    cards = db.rows("cards", problem["id"])
    return {**problem, "cards": cards, "slots": db.rows("slots", problem["id"]),
            "goals": card_tools.agent_goals(cards), "has_run": db.get("results", problem["id"]) is not None}
