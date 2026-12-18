"""Record agent: checks company, DPIIT, GST, blacklist and office state against the registries."""
import re
from datetime import date
import config
import data_loader as data
import names
from models import Finding

CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
GSTIN_FORMAT = re.compile(r"\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]")


def gstin_valid(gstin: str) -> bool:
    """Format check plus the official check-digit (mod 36) calculation."""
    if not GSTIN_FORMAT.fullmatch(gstin or ""):
        return False
    total = 0
    for i, char in enumerate(gstin[:14]):
        product = CHARS.index(char) * (1 if i % 2 == 0 else 2)
        total += product // 36 + product % 36
    return gstin[14] == CHARS[(36 - total % 36) % 36]


def _finding(card, ok, reason, file, evidence="", code="", manual=False, flag=False):
    status = "met" if ok else "manual" if manual else "not_met"
    if status == "manual":
        reason = f"Not in our records: needs manual check ({reason})"
    return Finding(card_id=card, status=status, evidence_level=2 if ok else 0,
                   reason=reason, evidence_file=file, evidence_quote=evidence, agent="Record agent",
                   code="" if ok else code, red_flag=flag and status == "not_met")


def run(startup: dict) -> list[Finding]:
    name, cin = startup["company_name"], startup.get("cin", "")
    out = []
    # For the demo problems the records are complete, so "missing" means false. For new problems it does not.
    partial = not startup.get("records_complete", True)

    company = data.find("companies", "cin", cin)
    ok = bool(company) and company["status"] == "Active" and names.same(company["company_name"], name)
    out.append(_finding("E-01", ok,
                        f"CIN {cin} is Active in the company registry" if ok else f"CIN {cin} not found, not active, or name differs" if cin else "No CIN found in the files",
                        "companies.csv", f"{company['company_name']}, {company['status']}" if company else "", "company",
                        manual=partial and bool(cin) and not company, flag=partial and bool(company)))

    number = startup.get("dpiit_no", "")
    row = data.find("dpiit", "dpiit_no", number)
    if not number:
        ok, reason = False, "No DPIIT number found in the files"
    elif not row:
        ok, reason = False, f"DPIIT number {number} is not in the DPIIT registry"
    elif not names.same(row["company_name"], name):
        ok, reason = False, f"DPIIT number {number} belongs to {row['company_name']}"
    elif date.fromisoformat(row["valid_till"]) < config.AS_OF or row["status"] != "Recognised":
        ok, reason = False, f"DPIIT recognition {number} has expired or is not active"
    else:
        ok, reason = True, f"DPIIT {number} valid till {row['valid_till']}"
    out.append(_finding("E-02", ok, reason, "dpiit.csv", f"{row['company_name']}, {row['status']}" if row else "", "dpiit",
                        manual=partial and bool(number) and not row, flag=partial and bool(row)))

    gstin = startup.get("gstin", "")
    row = data.find("gst", "gstin", gstin)
    if not gstin:
        ok, reason = False, "No GSTIN found in the files"
    elif not gstin_valid(gstin):
        ok, reason = False, f"GSTIN {gstin} has a wrong format or check digit"
    elif not row or row["status"] != "Active" or not names.same(row["legal_name"], name):
        ok, reason = False, f"GSTIN {gstin} not found, not active, or name differs"
    else:
        ok, reason = True, f"GSTIN {gstin} passes the checksum, is Active and the name matches"
    out.append(_finding("E-03", ok, reason, "gst.csv", f"{row['legal_name']}, {row['status']}" if row else "", "gst",
                        manual=partial and gstin_valid(gstin) and not row, flag=partial and bool(row)))

    banned = next((b for b in data.registry("blacklist")
                   if (b["cin"] == cin or names.same(b["company_name"], name))
                   and date.fromisoformat(b["from"]) <= config.AS_OF <= date.fromisoformat(b["to"])), None)
    out.append(_finding("E-04", not banned,
                        f"Blacklisted until {banned['to']}: {banned['reason']}" if banned else "Not on the debarment list",
                        "blacklist.csv", f"{banned['debarred_by']}, {banned['from']} to {banned['to']}" if banned else "", "blacklist"))

    state = company["state"] if company else startup.get("registered_state", "")
    out.append(_finding("E-05", state == "Tamil Nadu", f"Registered office is in {state or 'an unknown state'}",
                        "companies.csv", state, "outside_tn", manual=partial and not company))
    if startup.get("label"):                       # a test record must never pass for a real one
        for finding in out:
            finding.reason += f" ({startup['label']}: invented numbers)"
    return out
