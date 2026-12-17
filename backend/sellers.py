"""A startup's company profile. It is registered once and used for every product and every application."""
import re
import time
from datetime import date
import db
import problems
import slots as slot_rules
import storage
from agents import record
from portal import COMPANY_FIELDS, REQUIRED_COMPANY

ID = re.compile(r"C[A-Za-z0-9]+")
CERTIFICATE = "company_certificate"
# Record-agent results shown as plain badges: card -> (typed number it needs, what is checked, label when clear,
# label when the records show a problem). Tamil Nadu (E-05) depends on the problem, so it is not shown here.
BADGES = {"E-01": ("cin", "Company registration", "Company registered", "Company registration problem"),
          "E-02": ("dpiit_no", "DPIIT recognition", "DPIIT recognised", "DPIIT recognition problem"),
          "E-03": ("gstin", "GST registration", "GST active", "GST registration problem"),
          "E-04": ("", "Debarment list", "Not debarred", "On the debarment list")}


def load(cid: str) -> dict:
    seller = db.get("sellers", cid) if ID.fullmatch(cid) else None
    if not seller:
        raise KeyError(cid)
    return seller


def save(seller: dict):
    db.put("sellers", seller["id"], seller)


def clean(form: dict) -> dict:
    details = {key: str(form.get("details", {}).get(key, "")).strip()[:60] for key, _ in COMPANY_FIELDS}
    if details["incorporated"]:
        date.fromisoformat(details["incorporated"])                 # ValueError -> 400
    return {"company_name": form["company_name"].strip(), "details": details, "about": form.get("about", "").strip()[:2000]}


def create(form: dict) -> dict:
    seller = {"id": f"C{time.time_ns() // 1_000_000}", **clean(form), "sample": False, "created_at": problems.now()}
    save(seller)
    return seller


def update(seller: dict, form: dict) -> dict:
    seller.update(clean(form))
    save(seller)
    return seller


def add_certificate(seller: dict, content: bytes):
    ext = storage.kind(content, slot_rules.MAX_BYTES)
    storage.store(seller, CERTIFICATE, f"{CERTIFICATE}.{ext}", content)


def badges(seller: dict) -> list[dict]:
    """What the government records say about the company. Not in our records = amber, never a fail by itself."""
    found = {f.card_id: f for f in record.run({**seller["details"], "company_name": seller["company_name"],
                                                "records_complete": False})}
    out = []
    for cid, (needs, check, clear, problem) in BADGES.items():
        if needs and not seller["details"].get(needs):
            out.append({"check": check, "label": f"{check}: not given", "tone": "grey", "reason": "Not given yet"})
            continue
        finding = found[cid]
        tone = {"met": "green", "manual": "amber"}.get(finding.status, "red")
        label = {"green": clear, "amber": f"{check}: manual check", "red": problem}[tone]
        out.append({"check": check, "label": label, "tone": tone, "reason": finding.reason})
    return out


def debarred(marks: list[dict]) -> str:
    """The reason when the company is on the debarment list, else ""."""
    return next((b["reason"] for b in marks if b["check"] == "Debarment list" and b["tone"] == "red"), "")


def missing(seller: dict) -> list[str]:
    out = [label for key, label in COMPANY_FIELDS if key in REQUIRED_COMPANY and not seller["details"].get(key)]
    if not seller.get("sample") and CERTIFICATE not in storage.files(seller):
        out.append("Company registration certificate: upload the file")
    return out


def card(seller: dict) -> dict:
    """The short form shown next to products and in lists."""
    marks = badges(seller)
    return {"id": seller["id"], "company_name": seller["company_name"], "sample": seller.get("sample", False),
            "badges": marks, "verified": all(b["tone"] == "green" for b in marks), "debarred": debarred(marks),
            "state": seller["details"].get("registered_state", "")}


def view(seller: dict) -> dict:
    stored = storage.files(seller)
    return {**seller, **card(seller), "missing": missing(seller),
            "fields": [{"key": k, "label": l, "required": k in REQUIRED_COMPANY} for k, l in COMPANY_FIELDS],
            "certificate": stored.get(CERTIFICATE, ("", ""))[0]}
