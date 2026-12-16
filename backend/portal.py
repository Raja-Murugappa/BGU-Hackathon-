"""The startup's side: fill the document slots of a published problem, then submit."""
import re
import shutil
import time
import data_loader as data
import db
import problems
import slots as slot_rules
import verify

SECTIONS = ["Company details", "Technical proof", "Cost", "Compliance and licences", "Past work"]
COMPANY_FIELDS = [("cin", "CIN"), ("dpiit_no", "DPIIT number"), ("gstin", "GSTIN"), ("udyam_no", "Udyam number"),
                  ("incorporated", "Date of incorporation (YYYY-MM-DD)"), ("registered_state", "Registered state")]
REQUIRED_COMPANY = ("cin", "dpiit_no", "gstin")
ID = re.compile(r"[A-Za-z0-9]+")
MAGIC = {b"%PDF": "pdf", b"\x89PNG": "png", b"\xff\xd8\xff": "jpg"}


def load(sid: str) -> dict:
    startup = db.get("startups", sid) if ID.fullmatch(sid) else None
    if not startup:
        raise KeyError(sid)
    return startup


def save(startup: dict):
    db.put("startups", startup["id"], startup, startup["problem_id"])


def create(problem: dict, company_name: str) -> dict:
    if problem["status"] != "published":
        raise ValueError("This problem is not published yet")
    startup = {"id": f"S{time.time_ns() // 1_000_000}", "problem_id": problem["id"], "company_name": company_name.strip(),
               "details": {}, "proposal": "", "cost": {"one_time": [], "running_per_year": []}, "values": {},
               "submitted": False, "created_at": problems.now()}
    save(startup)
    return startup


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
    kind = next((ext for magic, ext in MAGIC.items() if content.startswith(magic)), None)
    if not kind:
        raise ValueError("Upload a PDF, JPG or PNG file")
    if len(content) > slot_rules.MAX_BYTES:
        raise ValueError("The file is larger than 10 MB")
    store(startup, key, f"{key}.{kind}", content)


def store(startup: dict, key: str, filename: str, content: bytes):
    folder = verify.upload_dir(startup["problem_id"], startup["id"])
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob(f"{key}.*"):
        old.unlink()
    (folder / filename).write_bytes(content)
    db.put("documents", f"{startup['id']}:{key}", {"slot": key, "filename": filename}, startup["id"])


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
    stored = verify.files(startup)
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
    slots, stored = db.rows("slots", startup["problem_id"]), verify.files(startup)
    needed = [s for s in slots if s["required"]]
    return {"id": startup["id"], "company_name": startup["company_name"], "submitted": startup["submitted"],
            "sample": "links" in startup, "required_total": len(needed),
            "required_done": sum(s["key"] in stored for s in needed), "files": len(stored),
            "details": startup["details"]}


def submit(startup: dict):
    editable(startup)
    left = missing(startup, db.rows("slots", startup["problem_id"]), verify.files(startup))
    if left:
        raise ValueError("Still missing: " + "; ".join(left))
    startup["submitted"] = True
    save(startup)
    db.delete("results", startup["problem_id"])


def delete(sid: str):
    startup = load(sid)
    db.replace("documents", sid, [])
    db.delete("startups", sid)
    db.delete("results", startup["problem_id"])
    shutil.rmtree(verify.upload_dir(startup["problem_id"], sid), ignore_errors=True)
