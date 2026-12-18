"""Collusion check: signs that two applicants for the same problem are not really competing.

It compares one startup with all the others, so it cannot be done inside one startup's documents. Three signs:
  1. the same PDF author or creating program on files from different companies (a shared bid writer),
  2. cost sheets with the same lines and prices, or several bids packed just under the budget,
  3. the same measured results in proof documents from different companies.

None of these proves anything: two companies can share a consultant or a lab. So each one is a **manual check** for the
officer, with the evidence shown. It is never a red flag, never costs points and never rejects a startup.
Plain code, no AI.
"""
import re
from datetime import datetime
from models import Finding

# Values that every tool or every demo file shares, so they say nothing about who wrote the file.
GENERIC = {"", "anonymous", "unspecified", "unknown", "admin", "user", "microsoft word", "microsoft office word",
           "word", "pdf", "pdfmaker", "libreoffice", "writer", "reportlab pdf library - (opensource)"}
CLUSTER_SHARE = 0.98             # a bid at or above this share of the budget cap counts as "just under" it
CLUSTER_SIZE = 3                 # how many such bids make a cluster
SCALE_RANGE = (1.005, 1.10)     # a copy priced 0.5% to 10% above or below the original
SCALE_SPREAD = 0.005             # every line must move by the same factor, within this share
SAME_TIME_MINUTES = 10           # files from two companies made this close together, by the same author or tool
SHARED_RESULT_LINES = 2          # distinctive lines two companies' proof documents may share before it is flagged
# Only independent proof is compared. Datasheets and cost sheets share standard wording by nature.
PROOF_FILE = re.compile(r"lab|test|audit|client|letter", re.IGNORECASE)
# Lines that are the same for every company by nature (registry numbers, dates, headings).
ROUTINE = re.compile(r"accreditation|licen[cs]e|cin\b|gstin|dpiit|udyam|date|issued by|valid|expiry|patent|certificate no",
                     re.IGNORECASE)


def _clean(value) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip().lower()


def _specific(value) -> str:
    """The value if it could point to one person or one organisation, else ''."""
    text = _clean(value)
    return "" if text in GENERIC or any(g and g in text for g in ("reportlab", "itextsharp")) else text


def _priced_lines(sheet: dict | None) -> dict:
    """{item name: price} for every priced line of a cost sheet."""
    lines = {}
    for row in (sheet or {}).get("one_time", []):
        lines[_clean(row.get("item"))] = ("unit", row.get("unit_price_inr"), row.get("qty"))
    for row in (sheet or {}).get("running_per_year", []):
        lines[_clean(row.get("item"))] = ("year", row.get("amount_inr"), None)
    return {k: v for k, v in lines.items() if k and v[1]}


def _relation(a: dict, b: dict) -> str:
    """How two cost sheets relate: "same" (same lines, same prices), "scaled" (every price moved by the same small
    share, the usual cover bid) or "" (nothing in common). Needs at least two priced lines."""
    if len(a) < 2 or len(a) != len(b):
        return ""
    if a == b:
        return "same"
    mine, theirs = sorted(v[1] for v in a.values()), sorted(v[1] for v in b.values())
    ratios = [t / m for m, t in zip(mine, theirs)]
    factor = sum(ratios) / len(ratios)
    low, high = SCALE_RANGE
    if (low <= factor <= high or 1 / high <= factor <= 1 / low) and all(abs(r / factor - 1) <= SCALE_SPREAD for r in ratios):
        return "scaled"
    return ""


def _when(raw) -> datetime | None:
    """A PDF date such as D:20260315101500+05'30' as a datetime (time zone ignored), or None."""
    found = re.search(r"(\d{14})", str(raw or ""))
    return datetime.strptime(found.group(1), "%Y%m%d%H%M%S") if found else None


def _distinctive(text: str, own_names: list[str]) -> set[str]:
    """Lines of a proof document that carry a measured number and are not about the company or a registry."""
    keep = set()
    for line in text.splitlines():
        line = _clean(line)
        if (len(line) < 12 or not re.search(r"\d", line) or ROUTINE.search(line)
                or any(name and name in line for name in own_names)):
            continue
        keep.add(line)
    return keep


def _meta_signs(startup: dict, other: dict) -> list[tuple[str, str, str]]:
    """(file, what is shared, other's file) for each PDF of the two companies that share a specific author or creator.
    Close creation times only add to that: files made by one tool in one batch share a time, so a time alone says nothing."""
    out = []
    for file, mine in startup.get("pdf_meta", {}).items():
        for their_file, theirs in other.get("pdf_meta", {}).items():
            for key in ("author", "creator"):
                value = _specific(mine.get(key))
                if value and value == _specific(theirs.get(key)):
                    a, b = _when(mine.get("created")), _when(theirs.get("created"))
                    close = a and b and abs((a - b).total_seconds()) <= SAME_TIME_MINUTES * 60
                    out.append((file, f"{key} '{mine.get(key)}'" + (f", and the files were made within "
                                                                     f"{SAME_TIME_MINUTES} minutes of each other" if close else ""), their_file))
    return out


def run(startup: dict, others: list[dict], problem: dict | None = None) -> list[Finding]:
    out, seen = [], set()

    def flag(code: str, reason: str, file: str, quote: str):
        if (code, reason) in seen:
            return
        seen.add((code, reason))
        out.append(Finding(card_id="GENERAL", status="manual", reason=reason, evidence_file=file,
                           evidence_quote=quote, agent="Collusion check", code=code))

    mine_names = [_clean(startup.get("company_name")), _clean(startup.get("product_name"))]
    mine_lines = _priced_lines(startup.get("cost_sheet"))
    mine_proof = {f: _distinctive(t, mine_names) for f, t in startup["documents"].items() if PROOF_FILE.search(f)}
    rivals = [o for o in others if o["startup_id"] != startup["startup_id"]]

    # A price list that most applicants share is a standard schedule (a rate contract), not two bidders copying.
    relation = {o["startup_id"]: _relation(mine_lines, _priced_lines(o.get("cost_sheet"))) for o in rivals}
    twins = [o for o in rivals if relation[o["startup_id"]]]
    standard = len(twins) >= 3 and len(twins) > len(rivals) / 2

    for other in rivals:
        name = other["company_name"]

        shared = _meta_signs(startup, other)
        if shared:
            file, value, _ = shared[0]
            flag("shared_pdf_author", f"Files from {name} carry the same {value}. They may have the same bid writer. "
                                      "A person should check that the bids are independent.", file, value)

        theirs = _priced_lines(other.get("cost_sheet"))
        same = [k for k in mine_lines if k in theirs and mine_lines[k] == theirs[k]]
        if not standard and relation[other["startup_id"]] == "same":
            flag("identical_cost_sheet", f"The cost sheet has the same {len(same)} lines and prices as {name}'s. "
                                         "Cover bidding is possible.", "cost_sheet.pdf", "; ".join(same)[:120])
        elif not standard and relation[other["startup_id"]] == "scaled":
            flag("scaled_cost_sheet", f"Every price on the cost sheet is the same small share above or below {name}'s. "
                                      "A copied sheet with all prices nudged is a common cover bid.", "cost_sheet.pdf",
                 f"{len(mine_lines)} lines, one common factor")

        their_names = [_clean(other.get("company_name")), _clean(other.get("product_name"))]
        for file, lines in mine_proof.items():
            for their_file, text in other["documents"].items():
                if not PROOF_FILE.search(their_file):
                    continue
                common = lines & _distinctive(text, their_names)
                if len(common) >= SHARED_RESULT_LINES:
                    flag("shared_proof_text", f"{file} has {len(common)} measured result lines that are word for word "
                                              f"in {name}'s {their_file}. One report may have been reused.",
                         file, sorted(common)[0][:120])

    budget = (problem or {}).get("budget_inr_3yr")
    if budget:
        from agents import spec_cost
        close = [o for o in [startup, *rivals]
                 if (spec_cost.cost_breakdown(o, budget).get("tco_3yr") or 0) >= CLUSTER_SHARE * budget
                 and (spec_cost.cost_breakdown(o, budget).get("tco_3yr") or 0) <= budget]
        if len(close) >= CLUSTER_SIZE and any(o["startup_id"] == startup["startup_id"] for o in close):
            flag("price_cluster", f"{len(close)} bids sit within {round((1 - CLUSTER_SHARE) * 100)}% under the "
                                  "budget cap. Bids packed just below the cap can mean the bidders agreed on prices.",
                 "cost_sheet.pdf", f"cap {budget}")
    return out
