"""The startup's side: fill the document slots of a published problem, then submit."""
import re
import time
import data_loader as data
import db
import problems
import slots as slot_rules
import storage
import verify

SECTIONS = ["Company details", "Technical proof", "Cost", "Compliance and licences", "Past work"]
COMPANY_FIELDS = [("cin", "CIN"), ("dpiit_no", "DPIIT number"), ("gstin", "GSTIN"), ("udyam_no", "Udyam number"),
                  ("incorporated", "Date of incorporation (YYYY-MM-DD)"), ("registered_state", "Registered state")]
REQUIRED_COMPANY = ("cin", "dpiit_no", "gstin")
ID = re.compile(r"[A-Za-z0-9]+")


def load(sid: str) -> dict:
    startup = db.get("startups", sid) if ID.fullmatch(sid) else None
    if not startup:
        raise KeyError(sid)
    return startup


def save(startup: dict):
    db.put("startups", startup["id"], startup, startup["problem_id"])


def create(problem: dict, company_name: str = "", seller: dict | None = None, product: dict | None = None) -> dict:
    """A new application. With a company and a catalogue product, it starts filled in from them."""
    if problem["status"] != "published":
        raise ValueError("This problem is not published yet")
    startup = {"id": f"S{time.time_ns() // 1_000_000}", "problem_id": problem["id"], "company_name": company_name.strip(),
               "details": {}, "proposal": "", "cost": {"one_time": [], "running_per_year": []}, "values": {},
               "submitted": False, "created_at": problems.now()}
    if seller and product:
        startup.update(seller_id=seller["id"], product_id=product["id"], company_name=seller["company_name"],
                       details=dict(seller["details"]), proposal=product["summary"], cost=price_lines(product))
    save(startup)
    if seller and product:
        copy_documents(startup, seller, product)
    return startup


def price_lines(product: dict) -> dict:
    """The product's price as cost lines. The startup sets the quantity for this problem."""
    item = (product.get("price_item") or product["name"])[:120]
    once = [{"item": item, "qty": 1, "unit_price_inr": product["unit_price_inr"]}] if product["unit_price_inr"] else []
    yearly = product["running_cost_per_year_inr"]
    return {"one_time": once, "running_per_year": [{"item": f"Yearly running cost: {product['name']}"[:120], "amount_inr": yearly}] if yearly else []}


def copy_documents(startup: dict, seller: dict, product: dict):
    """Every document the problem asks for that the company or product already has is copied in, with its typed values."""
    sources = {key: (seller, name) for key, (name, _) in storage.files(seller).items()}
    sources |= {key: (product, name) for key, (name, _) in storage.files(product).items()}
    for slot in db.rows("slots", startup["problem_id"]):
        if slot["key"] in sources:
            owner, name = sources[slot["key"]]
            storage.store(startup, slot["key"], f"{slot['key']}{name[name.rfind('.'):]}", (storage.folder(owner) / name).read_bytes())
        wanted = {f["key"] for f in slot["fields"]}
        typed = {k: v for k, v in product["values"].get(slot["key"], {}).items() if k in wanted}
        if typed:
            startup["values"][slot["key"]] = typed
    save(startup)


def of_seller(seller_id: str) -> list[dict]:
    """The company's applications, newest first."""
    out = []
    for startup in db.rows("startups"):
        if startup.get("seller_id") == seller_id:
            problem = db.get("problems", startup["problem_id"]) or {}
            product = db.get("products", startup.get("product_id", "")) or {}
            out.append({"id": startup["id"], "problem_id": startup["problem_id"], "problem_title": problem.get("title", ""),
                        "product_name": product.get("name", ""), "submitted": startup["submitted"], "created_at": startup["created_at"]})
    return sorted(out, key=lambda a: a["created_at"], reverse=True)


def editable(startup: dict):
    if startup["submitted"]:
        raise ValueError("Already submitted. The files can no longer be changed.")


def slot_of(startup: dict, key: str) -> dict:
    slot = next((s for s in db.rows("slots", startup["problem_id"]) if s["key"] == key), None)
    if not slot:
        raise KeyError(key)
    return slot


def add_file(startup: dict, key: str, content: bytes):
    """The file is stored under the slot's name, never under the name the startup gave it."""
    editable(startup)
    slot_of(startup, key)
    kind = storage.kind(content, slot_rules.MAX_BYTES)
    storage.store(startup, key, f"{key}.{kind}", content)


def missing(startup: dict, slots: list[dict], stored: dict) -> list[str]:
    out = [label for key, label in COMPANY_FIELDS if key in REQUIRED_COMPANY and not startup["details"].get(key)]
    for slot in (s for s in slots if s["required"]):
        if slot["key"] not in stored:
            out.append(f"{slot['title']}: upload the file")
        typed = startup["values"].get(slot["key"], {})
        out += [f"{slot['title']}: {f['label']}" for f in slot["fields"] if not str(typed.get(f["key"], "")).strip()]
        if slot["key"] == "cost_sheet" and not (startup["cost"]["one_time"] or startup["cost"]["running_per_year"]):
            out.append(f"{slot['title']}: type at least one cost line")
    return out


def status_of(slot: dict, stored: dict, problems_found: list[str], result: dict | None) -> str:
    if slot["key"] not in stored:
        return "Not uploaded"
    if problems_found:
        return "Problem found"
    if result:
        cells = [result["cells"][i] for i in slot["linked"] if i in result["cells"]]
        if any(c["status"] in ("not_met", "red_flag") for c in cells):
            return "Problem found"
        if any(c["status"] == "manual" for c in cells):
            return "Needs manual check"
        if cells and all(c["status"] == "met" and c["evidence_level"] for c in cells):
            return "Verified"
    return "Uploaded"


def view(startup: dict) -> dict:
    problem = problems.load(startup["problem_id"])
    cards, slots = db.rows("cards", problem["id"]), db.rows("slots", problem["id"])
    stored = storage.files(startup)
    wrong = verify.cross_check(startup, cards, slots, stored)
    run = db.get("results", problem["id"])
    result = next((r for r in run["results"] if r["startup_id"] == startup["id"]), None) if run else None
    out = []
    for slot in slots:
        found = [w["reason"] for w in wrong if w["slot"] == slot["key"]]
        name, text = stored.get(slot["key"], ("", ""))
        notes = found + (["This is a picture, so a person has to read it."] if name and not text else [])
        out.append({**slot, "file": name, "values": startup["values"].get(slot["key"], {}), "notes": notes,
                    "status": status_of(slot, stored, found, result)})
    needed = [s for s in slots if s["required"]]
    return {**startup, "problem_title": problem["title"], "slots": out, "sections": SECTIONS,
            "company_fields": [{"key": k, "label": l, "required": k in REQUIRED_COMPANY} for k, l in COMPANY_FIELDS],
            "required_total": len(needed), "required_done": sum(s["key"] in stored for s in needed),
            "missing": missing(startup, slots, stored),
            "items": [r["item"] for r in data.registry("reference_prices")],
            "files": [name for name, _ in stored.values()]}


def officer_summary(startup: dict) -> dict:
    """One row of the officer's list of applications."""
    slots, stored = db.rows("slots", startup["problem_id"]), storage.files(startup)
    needed = [s for s in slots if s["required"]]
    return {"id": startup["id"], "company_name": startup["company_name"], "submitted": startup["submitted"],
            "sample": "links" in startup, "label": startup.get("label", ""), "required_total": len(needed),
            "required_done": sum(s["key"] in stored for s in needed), "files": len(stored),
            "details": startup["details"]}


def submit(startup: dict):
    editable(startup)
    left = missing(startup, db.rows("slots", startup["problem_id"]), storage.files(startup))
    if left:
        raise ValueError("Still missing: " + "; ".join(left))
    startup["submitted"] = True
    save(startup)
    db.delete("results", startup["problem_id"])


def delete(sid: str):
    startup = load(sid)
    storage.remove(startup)
    db.delete("startups", sid)
    db.delete("results", startup["problem_id"])
