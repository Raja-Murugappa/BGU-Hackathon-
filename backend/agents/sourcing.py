"""Supplier search: catalogue products that may fit a problem, already checked.

Three steps, each one the officer can see and question:
  1. find    every listed product is scored against the problem's text and requirement cards (BM25 keyword
             relevance, the standard search-engine formula), plus a bonus for the same category. The words
             that matched are shown.
  2. cover   for each requirement: does the product have a document in a slot that proves it?
  3. check   the best matches go through the SAME checks as an application (company records, documents,
             battery maths, licences, hidden instructions), as if they had applied.

Cost is not scored: a catalogue lists a unit price, not a 3-year bid for this problem, so the budget card is
left out and the listed prices are only shown. Nothing is sent to any supplier and nothing is chosen: the
officer decides whom to invite.
"""
import math
import re
from collections import Counter
import db
import sellers
import storage
import verify
from agents.domain import LABELS as CATEGORIES
from cards import to_agent_card

TOP_CHECKED = 8            # how many of the best matches are run through the full checks
MIN_RELEVANCE = 0.25       # share of the best match's score; below this a product of another category is dropped
SAME_CATEGORY_BONUS = 0.3
STOP = set("""the and for with from that this are was were has have had not but all any can will shall must should
our your their its they them who what when where which while each per into over under than then also only more most
less very such been being other some may might would could about after before above below between during within
without upto upon via etc use used using provide provided system solution solutions startup startups product products
department government officer state district tamil nadu india indian year years rs lakh crore total cost budget
need needs needed require required requirement requirements least most every""".split())


def words(text: str) -> list[str]:
    """Lower-case words of 3+ letters without common words; a plain "s" plural is cut ("sensors" -> "sensor")."""
    out = []
    for word in re.findall(r"[a-z][a-z0-9]{2,}", text.lower()):
        if word in STOP:
            continue
        if len(word) > 4 and word.endswith("s") and not word.endswith("ss"):
            word = word[:-1]
        out.append(word)
    return out


def bm25(query: list[str], documents: list[list[str]], k1: float = 1.5, b: float = 0.75) -> list[tuple[float, list]]:
    """(score, matched words) per document. Rare words that match count for more than common ones."""
    n = len(documents)
    average = sum(len(d) for d in documents) / n if n else 0
    seen = Counter(w for d in documents for w in set(d))
    wanted = set(query)
    out = []
    for doc in documents:
        counts = Counter(doc)
        score, matched = 0.0, []
        for word in wanted:
            if not counts[word]:
                continue
            idf = math.log(1 + (n - seen[word] + 0.5) / (seen[word] + 0.5))
            tf = counts[word] * (k1 + 1) / (counts[word] + k1 * (1 - b + b * len(doc) / (average or 1)))
            score += idf * tf
            matched.append((idf * tf, word))
        out.append((score, [w for _, w in sorted(matched, reverse=True)]))
    return out


def query_of(problem: dict, cards: list[dict]) -> list[str]:
    asked = [c["text"] for c in cards if c["kind"] not in ("eligibility", "budget")]
    return words(" ".join([problem.get("title", ""), problem.get("text", ""), *asked]))


def text_of(product: dict, stored: dict) -> list[str]:
    typed = " ".join(f"{k} {v}" for values in product["values"].values() for k, v in values.items())
    documents = " ".join(text for _, text in stored.values())
    # The name counts three times: it is what the seller says the product IS.
    return words(" ".join([product["name"]] * 3 + [product["summary"], product.get("price_item", ""),
                                                   CATEGORIES.get(product["category"], ""), typed, documents]))


def coverage(cards: list[dict], slots: list[dict], stored: dict) -> dict:
    """Which requirements have a document from the product in a slot that proves them."""
    asked = [c for c in cards if c["kind"] not in ("eligibility", "budget")]
    covered, missing = [], []
    for card in asked:
        keys = [s["key"] for s in slots if card["id"] in s["linked"]]
        (covered if any(k in stored for k in keys) else missing).append(card)
    return {"covered": len(covered), "total": len(asked), "missing": [c["text"] for c in missing]}


def as_applicant(product: dict, seller: dict) -> dict:
    """The product as if its seller had applied with it: the same shape the portal stores for an application.
    It has no problem_id, so its files are read from the catalogue folder."""
    return {"id": product["id"], "company_name": seller["company_name"], "details": seller["details"],
            "values": product["values"], "proposal": f"{product['name']}\n{product['summary']}",
            "cost": {"one_time": [], "running_per_year": []}}


def listed() -> list[tuple[dict, dict]]:
    out = []
    for product in db.rows("products"):
        if product["status"] != "listed":
            continue
        seller = sellers.load(product["seller_id"])
        if not sellers.card(seller)["debarred"]:
            out.append((product, seller))
    return out


def search(problem_id: str, use_llm: bool = False) -> dict:
    problem = db.get("problems", problem_id)
    if not problem:
        raise KeyError(problem_id)
    cards, slots = db.rows("cards", problem_id), db.rows("slots", problem_id)
    catalogue = listed()
    if not catalogue:
        return {"suppliers": [], "searched": 0, "checked": 0}

    stored = {p["id"]: storage.files(p) for p, _ in catalogue}
    scores = bm25(query_of(problem, cards), [text_of(p, stored[p["id"]]) for p, _ in catalogue])
    best = max(s for s, _ in scores) or 1
    found = []
    for (product, seller), (score, matched) in zip(catalogue, scores):
        same = product["category"] == problem.get("domain")
        relevance = round(score / best + (SAME_CATEGORY_BONUS if same else 0), 2)
        if score / best >= MIN_RELEVANCE or same:
            found.append({"product": product, "seller": seller, "relevance": relevance, "matched": matched[:8],
                          "same_category": same})
    found.sort(key=lambda f: -f["relevance"])
    found = found[:TOP_CHECKED]

    # The same checks as an application. Budget is left out (see the top of this file).
    kept = [c for c in cards if c["kind"] != "budget"]
    agent_cards = [to_agent_card(c) for c in kept]
    wanted = {"posted_text": problem["text"], "budget_inr_3yr": None, "cards": agent_cards,
              "cost_weight": 0.0, "quality_bar": problem.get("quality_bar")}
    applicants = [verify.agent_startup(problem, as_applicant(f["product"], f["seller"]), kept, slots, use_llm)
                  for f in found]
    checked = {r["startup_id"]: r for r in verify.evaluate(wanted, agent_cards, applicants, use_llm)["results"]} \
        if applicants else {}
    applied = {s.get("product_id") for s in db.rows("startups", problem_id)}

    out = []
    for f in found:
        product, seller, result = f["product"], f["seller"], checked[f["product"]["id"]]
        out.append({
            "product_id": product["id"], "name": product["name"], "category": product["category"],
            "category_label": CATEGORIES.get(product["category"], "Other"), "summary": product["summary"][:200],
            "unit_price_inr": product["unit_price_inr"], "unit": product["unit"],
            "running_cost_per_year_inr": product["running_cost_per_year_inr"],
            "seller": sellers.card(seller), "relevance": f["relevance"], "matched": f["matched"],
            "same_category": f["same_category"], "coverage": coverage(kept, slots, stored[product["id"]]),
            "already_applied": product["id"] in applied,
            "check": {"quality": result["quality"], "group": result["group"], "group_label": result["group_label"],
                      "rejected": result["rejected"], "integrity_hold": result["integrity_hold"],
                      "gate_failures": [g["reason"] for g in result["gate_failures"]],
                      "red_flags": list(dict.fromkeys(f["reason"] for f in result["red_flags"])),
                      "manual_checks": result["manual_checks"]},
        })
    order = {"recommended": 0, "needs_check": 1, "integrity_hold": 2, "not_eligible": 3}
    out.sort(key=lambda s: (order[s["check"]["group"]], -s["check"]["quality"], -s["relevance"]))
    return {"suppliers": out, "searched": len(catalogue), "checked": len(out),
            "note": "Cost is not scored: a catalogue price is per unit, not a 3-year bid for this problem."}
