"""A product a startup lists in the catalogue, with the documents that prove what it claims.
The documents asked for come from the same rules as a government problem in that category."""
import copy
import re
import time
from functools import lru_cache
import cards as card_tools
import data_loader as data
import db
import problems
import recognition
import sellers
import slots as slot_rules
import storage
import verify
from agents import skeptic, spec_cost
from agents.domain import LABELS as CATEGORIES

ID = re.compile(r"P[A-Za-z0-9]+")
PHOTO_BYTES = 5 * 1024 * 1024
MAX_PHOTOS = 4
TEXT = {"name": 120, "summary": 3000, "unit": 30, "price_item": 120, "delivery_area": 200}
NUMBERS = ("unit_price_inr", "running_cost_per_year_inr", "warranty_months", "lead_time_days")
PICTURE = "This is a picture, so a person has to read it."


def load(pid: str) -> dict:
    product = db.get("products", pid) if ID.fullmatch(pid) else None
    if not product:
        raise KeyError(pid)
    return product


def save(product: dict):
    db.put("products", product["id"], product, product["seller_id"])


def of_seller(seller_id: str) -> list[dict]:
    return db.rows("products", seller_id)


@lru_cache(maxsize=None)
def _template(category: str) -> tuple:
    if category not in data.DOMAINS:
        return ()
    cards = (card_tools.from_problem_card(c) for c in data.load_problem(category)["cards"])
    return tuple(c for c in cards if c["kind"] not in ("eligibility", "budget"))


def template(category: str) -> list[dict]:
    """What buyers in this category usually require: the sample problem's cards without eligibility and budget."""
    return copy.deepcopy(list(_template(category)))


def checklist(category: str) -> list[dict]:
    """Every document and typed detail a product in this category needs: its "perfect documents" list."""
    cards = template(category)
    out = [s for s in slot_rules.generate(cards) if s["key"] != sellers.CERTIFICATE] if cards else []
    label = CATEGORIES.get(category, "Other").lower()
    for slot in out:
        slot["why_needed"] = f"Buyers in {label} usually ask for: " + "; ".join(r.rstrip(". ") for r in slot["requirements"]) + "."
    for key, rule in slot_rules.CFG["product_documents"].items():
        slot = next((s for s in out if s["key"] == key), None)
        if slot is None:
            kind = slot_rules.CFG["slot_types"][key]
            slot = {"key": key, "title": kind["title"], "question": kind["question"], "section": kind["section"],
                    "linked": [], "requirements": [], "required": False, "accepted_types": slot_rules.ACCEPTED,
                    "fields": list(kind["fields"]), "checks": [], "why_needed": rule["why"]}
            out.append(slot)
        slot["required"] = slot["required"] or rule["required"]
        slot.update({k: rule[k] for k in ("title", "question") if k in rule})
    return out


def model_of(product: dict) -> str:
    return next((str(v["model"]) for v in product["values"].values() if str(v.get("model", "")).strip()), "")


def create(seller: dict, form: dict) -> dict:
    product = {"id": f"P{time.time_ns() // 1_000_000}", "seller_id": seller["id"], "name": "", "category": "",
               "summary": "", "unit": "per unit", "price_item": "", "delivery_area": "", "unit_price_inr": 0,
               "running_cost_per_year_inr": 0, "warranty_months": 0, "lead_time_days": 0, "values": {}, "photos": [],
               "status": "draft", "sample": False, "created_at": problems.now()}
    return update(product, form)


def update(product: dict, form: dict) -> dict:
    category = form.get("category", product["category"])
    if category not in CATEGORIES:
        raise ValueError("Choose a category")
    product["category"] = category
    for key, limit in TEXT.items():
        if key in form:
            product[key] = str(form[key]).strip()[:limit]
    for key in NUMBERS:
        if key in form:
            product[key] = max(0, int(form[key] or 0))
    if "values" in form:
        # A detail stays on the document it was typed for; it only has to be a detail the checklist knows.
        fields = {s["key"]: {f["key"] for f in s["fields"]} for s in checklist(category)}
        known = set().union(*fields.values())
        product["values"] = {slot: {k: str(v).strip()[:80] for k, v in typed.items() if k in known and str(v).strip()}
                             for slot, typed in form["values"].items() if slot in fields}
    if len(product["name"]) < 2:
        raise ValueError("Give the product a name")
    if product["status"] == "listed" and not product.get("sample") and missing(product):
        product["status"] = "draft"                                 # something required was removed
    save(product)
    return product


def add_file(product: dict, key: str, content: bytes):
    if key not in {s["key"] for s in checklist(product["category"])}:
        raise KeyError(key)
    storage.store(product, key, f"{key}.{storage.kind(content, slot_rules.MAX_BYTES)}", content)


def add_photo(product: dict, content: bytes):
    if len(product["photos"]) >= MAX_PHOTOS:
        raise ValueError(f"A product can have up to {MAX_PHOTOS} photos")
    name = f"photo-{time.time_ns() // 1_000_000}.{storage.kind(content, PHOTO_BYTES, ('jpg', 'png'))}"
    storage.put(product, name, content)
    product["photos"].append(name)
    save(product)


def remove_photo(product: dict, index: int):
    if not 0 <= index < len(product["photos"]):
        raise KeyError(index)
    (storage.folder(product) / product["photos"].pop(index)).unlink(missing_ok=True)
    save(product)


def missing(product: dict) -> list[str]:
    out = []
    if len(product["summary"]) < 20:
        out.append("Short description of the product (at least 20 characters)")
    if not product["unit_price_inr"]:
        out.append("Unit price")
    stored = storage.files(product)
    for slot in checklist(product["category"]):
        if not slot["required"]:
            continue
        if slot["key"] not in stored:
            out.append(f"{slot['title']}: upload the file")
        typed = product["values"].get(slot["key"], {})
        out += [f"{slot['title']}: {f['label']}" for f in slot["fields"] if not str(typed.get(f["key"], "")).strip()]
    return out


def checks(product: dict, seller: dict, slots: list[dict], stored: dict) -> dict:
    """Per document: a status and notes. Only the checks that need no government problem run here; the rest
    (battery maths, prices, patents, the full record checks) run when the product is offered for a problem."""
    cards = {c["id"]: c for c in template(product["category"])}
    wrong = verify.cross_check({"values": product["values"], "details": {}}, list(cards.values()), slots, stored)
    texts = {name: text for name, text in stored.values() if text}
    out = {}
    for slot in slots:
        name, text = stored.get(slot["key"], ("", ""))
        typed = product["values"].get(slot["key"], {})
        notes = [w["reason"] for w in wrong if w["slot"] == slot["key"]]
        status = "Not uploaded" if not name else "Problem found" if notes else "Uploaded"
        if name and not text:
            notes.append(PICTURE)
            status = "Needs manual check"
        for cid in slot["linked"]:
            if cards[cid]["kind"] != "licence" or not name or not typed.get("licence_no"):
                continue
            finding = spec_cost.licence_card(
                card_tools.to_agent_card(cards[cid]),
                {"company_name": seller["company_name"], "records_complete": False, "documents": texts},
                {"claim": "", "claimed_values": typed, "evidence_files": [name]})[0]
            notes.append(finding.reason)
            if finding.status not in ("met", "manual"):
                status = "Problem found"
            elif status == "Uploaded":
                status = "Verified" if finding.status == "met" else "Needs manual check"
        out[slot["key"]] = {"status": status, "notes": notes}
    return out


def facts(product: dict, slots: list[dict], stored: dict) -> list[dict]:
    """The typed specifications, each with where it was (or was not) found. A detail typed for another document of
    the same product (a lab report that states the alert delay) is shown with that document."""
    labels = {f["key"]: f["label"] for s in slots for f in s["fields"]}
    out = []
    for slot in slots:
        name, text = stored.get(slot["key"], ("", ""))
        typed = product["values"].get(slot["key"], {})
        for key in dict.fromkeys([f["key"] for f in slot["fields"]] + list(typed)):
            value = str(typed.get(key, "")).strip()
            if not value:
                continue
            if not name:
                state, tone = "No document yet", "grey"
            elif not text:
                state, tone = "Picture: a person must read it", "amber"
            elif key in verify.NOT_CROSS_CHECKED:
                state, tone = "Checked by the battery maths when offered for a problem", "grey"
            elif verify.found_in(text, value):
                state, tone = f"Found in {slot['title']}", "deep"
            else:
                state, tone = f"Not found in {slot['title']}", "red"
            out.append({"label": labels.get(key, key.replace("_", " ").capitalize()), "value": value, "file": name,
                        "state": state, "tone": tone})
    return out


def warnings(product: dict, stored: dict) -> list[str]:
    """Text that tries to instruct the evaluator. It is shown as a warning and never followed."""
    sources = [("The description", product["summary"])] + [(name, text) for name, text in stored.values()]
    return [f"{source} tries to instruct the evaluator. It was not followed: \"{sentence[:200]}\""
            for source, text in sources if (sentence := skeptic.hidden_instruction(text))]


def card(product: dict, seller: dict, seller_card: dict | None = None) -> dict:
    """The short form shown in the catalogue and on the company page."""
    slots, stored = checklist(product["category"]), storage.files(product)
    state = checks(product, seller, slots, stored)
    return {"id": product["id"], "name": product["name"], "category": product["category"],
            "category_label": CATEGORIES[product["category"]], "summary": product["summary"][:180],
            "unit_price_inr": product["unit_price_inr"], "unit": product["unit"], "model": model_of(product),
            "photo": product["photos"][0] if product["photos"] else "", "status": product["status"],
            "sample": product.get("sample", False), "seller": seller_card or sellers.card(seller),
            "verified_documents": [s["title"] for s in slots if state[s["key"]]["status"] == "Verified"],
            "problems": sum(state[s["key"]]["status"] == "Problem found" for s in slots) + len(warnings(product, stored)),
            "missing": len(missing(product)),
            "recognitions": [r["department"] for r in recognition.of_product(product["id"])]}


def listing() -> list[dict]:
    """Listed products of companies that are not debarred."""
    out = []
    for product in db.rows("products"):
        if product["status"] != "listed":
            continue
        seller = sellers.load(product["seller_id"])
        marks = sellers.card(seller)
        if not marks["debarred"]:
            out.append(card(product, seller, marks))
    return out


def view(product: dict) -> dict:
    seller = sellers.load(product["seller_id"])
    slots, stored = checklist(product["category"]), storage.files(product)
    state = checks(product, seller, slots, stored)
    needed = [s for s in slots if s["required"]]
    known = {s["key"] for s in slots}
    return {**product, "category_label": CATEGORIES[product["category"]], "model": model_of(product),
            "slots": [{**s, "file": stored.get(s["key"], ("", ""))[0], "values": product["values"].get(s["key"], {}),
                       **state[s["key"]]} for s in slots],
            "sections": list(dict.fromkeys(s["section"] for s in slots)),
            "other_files": sorted(name for key, (name, _) in stored.items() if key not in known),
            "facts": facts(product, slots, stored), "warnings": warnings(product, stored),
            "missing": missing(product), "company_missing": sellers.missing(seller), "required_total": len(needed),
            "required_done": sum(s["key"] in stored for s in needed),
            "seller": sellers.card(seller), "recognitions": recognition.of_product(product["id"]),
            "categories": CATEGORIES, "items": [r["item"] for r in data.registry("reference_prices")]}


def publish(product: dict):
    seller = sellers.load(product["seller_id"])
    if sellers.card(seller)["debarred"]:
        raise ValueError("This company is on the debarment list, so its products cannot be listed")
    left = missing(product) + [f"Company profile: {m}" for m in sellers.missing(seller)]
    if left:
        raise ValueError("Still missing: " + "; ".join(left))
    product["status"] = "listed"
    save(product)


def unpublish(product: dict):
    product["status"] = "draft"
    save(product)


def delete(product: dict):
    storage.remove(product)
    db.delete("products", product["id"])
