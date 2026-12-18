"""Spec and cost agent: compares claims with documents and records, and does all the maths."""
import re
from datetime import date
import config
import data_loader as data
from models import Finding
from agents import documents as docs

AGENT = "Spec and cost agent"


def make(card, status, reason, level=0, file="", evidence="", code="", red_flag=False, mismatch=False):
    return Finding(card_id=card["id"], status=status, evidence_level=level, reason=reason, evidence_file=file,
                   evidence_quote=evidence, agent=AGENT, code=code, red_flag=red_flag, mismatch=mismatch)


def not_in_records(card, what, file):
    return make(card, "manual", f"Not in our records: needs manual check ({what})", 0, file, "", "manual_check")


def needs_review(card, file):
    return make(card, "manual", f"{file} is a picture, so its text cannot be read: needs human review", 0, file, "", "image_review")


# ---------------- cost ----------------
def cost_breakdown(startup: dict, budget: int | None) -> dict:
    """3-year cost = one-time total + 3 x yearly running total. Also compares prices with the fair list."""
    sheet = startup["cost_sheet"]
    one_time = [{**i, "amount_inr": i["qty"] * i["unit_price_inr"]} for i in sheet.get("one_time", [])]
    running = list(sheet.get("running_per_year", []))
    once = sum(i["amount_inr"] for i in one_time)
    yearly = sum(i["amount_inr"] for i in running)
    lines = [(i["item"], i["unit_price_inr"]) for i in one_time]
    for item in running:                       # "SIM data plan x 200 devices" -> price per device
        count = re.search(r" x (\d+) ", item["item"])
        lines.append((item["item"], item["amount_inr"] / (int(count.group(1)) if count else 1)))
    checks = []
    for name, unit_price in lines:
        ref = next((r for r in data.registry("reference_prices") if name.startswith(r["item"])), None)
        if ref:
            ratio = unit_price / float(ref["ref_price_inr"])
            checks.append({"item": name, "unit_price_inr": round(unit_price), "ref_price_inr": int(ref["ref_price_inr"]),
                           "ratio": round(ratio, 2), "overpriced": ratio >= config.OVERPRICE_FACTOR})
    total = once + 3 * yearly
    return {"one_time": one_time, "running_per_year": running, "one_time_total": once, "running_total_per_year": yearly,
            "tco_3yr": total, "budget": budget, "within_budget": budget is None or total <= budget,
            "price_checks": checks, "all_items_priced": len(checks) == len(lines)}


def _sheet_mismatches(startup, cost) -> list[str]:
    """Number match: the cost sheet PDF must agree with the submitted cost lines."""
    text = startup["documents"].get("cost_sheet.pdf", "")
    if not text:
        return []
    amounts = {int(a.replace(",", "")) for a in re.findall(r"\d[\d,]*", text)}
    return [i["item"] for i in cost["one_time"] + cost["running_per_year"] if i["amount_inr"] not in amounts]


def lakh(value) -> str:
    return f"Rs {value / 100000:.2f} lakh"


def budget_card(card, startup, problem) -> list[Finding]:
    cost = cost_breakdown(startup, problem.get("budget_inr_3yr"))
    over = [c for c in cost["price_checks"] if c["overpriced"]]
    summary = (f"3-year cost {lakh(cost['tco_3yr'])} (one-time {lakh(cost['one_time_total'])} + 3 x "
               f"{lakh(cost['running_total_per_year'])} per year)")
    if cost["budget"]:
        summary += f", {'within' if cost['within_budget'] else 'OVER'} the {lakh(cost['budget'])} budget"
    sheet = "cost_sheet.pdf" if "cost_sheet.pdf" in startup["documents"] else "submission.json"
    if not cost["one_time"] and not cost["running_per_year"]:
        return [make(card, "not_met", "No cost sheet found, so the 3-year cost cannot be worked out", 0, "", "", "no_proof")]
    if cost["within_budget"]:
        level = 2 if cost["all_items_priced"] and not over else 1
        out = [make(card, "met", summary, level, sheet, lakh(cost["tco_3yr"]))]
    else:
        out = [make(card, "not_met", summary, 0, sheet, lakh(cost["tco_3yr"]), "over_budget")]
    for c in over:
        out.append(make(card, "red_flag", f"{c['item']} priced Rs {c['unit_price_inr']:,} each, {c['ratio']:g}x the "
                        f"reference price of Rs {c['ref_price_inr']:,}", 0, "reference_prices.csv",
                        f"reference Rs {c['ref_price_inr']:,}", "overpriced", red_flag=True))
    wrong = _sheet_mismatches(startup, cost)
    if wrong:
        out.append(make(card, "red_flag", "Cost sheet PDF does not match the submitted amounts: " + ", ".join(wrong),
                        0, sheet, "", "cost_sheet_mismatch", red_flag=True, mismatch=True))
    return out


# ---------------- battery ----------------
BATTERY_RE = docs.reader.BATTERY_RE        # the exact datasheet patterns, still used by verify.stated()


def battery_card(card, startup, answer) -> list[Finding]:
    """Physics check: hours = capacity (mAh) / average current (mA)."""
    file = next((f for f in startup["documents"] if docs.facts(startup, f)["capacity_mah"]), "")
    found = docs.facts(startup, file) if file else {"capacity_mah": None, "current_ma": None}
    metric, rule = next(iter(card["pass_condition"].items()))
    claim = answer["claimed_values"].get(metric)
    readable = found["capacity_mah"] and found["current_ma"]
    if not readable and set(answer["evidence_files"]) & set(startup.get("images", [])):
        return [needs_review(card, sorted(set(answer["evidence_files"]) & set(startup["images"]))[0])]
    if not readable:
        return [make(card, "not_met", "Datasheet does not give battery capacity and current, so the claim cannot be checked",
                     0, file, "", "no_proof")]
    mah, ma = float(found["capacity_mah"]), float(found["current_ma"])
    unit = "months" if metric == "battery_months" else "hours"
    real = mah / ma / (24 * 30 if unit == "months" else 1)
    evidence = f"Battery {mah:,.0f} mAh, average current {ma:g} mA"
    maths = f"{mah:,.0f} mAh / {ma:g} mA = {real:.1f} {unit}"
    if claim and claim > real * (1 + config.BATTERY_TOLERANCE):
        return [make(card, "red_flag", f"Claims {claim:g} {unit}, but {maths}. The claim is impossible.", 0,
                     file, evidence, "battery_physics", red_flag=True, mismatch=True)]
    if real < rule.get("min", 0):
        return [make(card, "not_met", f"{maths}, below the {rule['min']:g} {unit} needed", 0, file, evidence, "spec_fail")]
    return [make(card, "met", f"{maths}, " + (f"supports the claim of {claim:g} {unit}" if claim else "enough"),
                 1, file, evidence)]


# ---------------- licences and audits ----------------
def licence_card(card, startup, answer) -> list[Finding]:
    """Medical device licence or AIS-140 certificate: number, holder, model and expiry."""
    kind = card["pass_condition"]["licence_type"]
    number = answer["claimed_values"].get("licence_no")
    if not number:
        return [make(card, "not_met", f"No {kind} licence number given ({answer['claim']})", 0, "", "", "no_licence")]
    row = data.find("licences", "licence_no", number)
    if not row and not startup.get("records_complete", True):
        return [not_in_records(card, f"{kind} number {number}", "licences.csv")]
    if not row or row["type"] != kind:
        return [make(card, "red_flag", f"{number} is not a {kind} record in the licence registry", 0,
                     "licences.csv", "", "licence_missing", red_flag=True)]
    evidence = f"{row['licence_no']}: {row['holder']}, model {row['product_model']}, valid till {row['valid_till']}"
    if row["holder"] != startup["company_name"]:
        return [make(card, "red_flag", f"{number} is held by {row['holder']}", 0, "licences.csv", evidence,
                     "licence_holder", red_flag=True)]
    offered = answer["claimed_values"].get("model") or next(
        (m for f in (["datasheet.pdf"] if "datasheet.pdf" in startup["documents"] else
                     [f for f in startup["documents"] if "licence" not in f.lower()])
         if (m := docs.facts(startup, f)["model"])), "")
    if offered and offered != row["product_model"]:
        return [make(card, "red_flag", f"Certificate {number} is for model {row['product_model']}, but the offered "
                     f"device is {offered}", 0, "licences.csv", evidence, "licence_model", red_flag=True)]
    if date.fromisoformat(row["valid_till"]) < config.AS_OF:
        return [make(card, "not_met", f"{kind} certificate {number} expired on {row['valid_till']}", 0,
                     "licences.csv", evidence, "licence_expired")]
    return [make(card, "met", f"{kind} {number} matches holder and model, valid till {row['valid_till']}", 2,
                 next(iter(answer["evidence_files"]), "licences.csv"), evidence)]


def audit_card(card, startup, answer) -> list[Finding]:
    number = answer["claimed_values"].get("audit_no")
    row = data.find("licences", "licence_no", number)
    if number and not row and not startup.get("records_complete", True):
        return [not_in_records(card, f"audit number {number}", "licences.csv")]
    if not row or row["type"] != "CERT-In audit" or row["holder"] != startup["company_name"]:
        return [make(card, "not_met", f"No matching CERT-In audit record for {number or 'this startup'}", 0,
                     "licences.csv", "", "no_audit")]
    issued = date.fromisoformat(row["issued"])
    months = (config.AS_OF.year - issued.year) * 12 + config.AS_OF.month - issued.month - (config.AS_OF.day < issued.day)
    limit = card["pass_condition"]["audit_age_months"]["max"]
    evidence = f"{number}: issued {row['issued']}, valid till {row['valid_till']}"
    if months > limit or date.fromisoformat(row["valid_till"]) < config.AS_OF:
        return [make(card, "not_met", f"Security audit is {months} months old (limit {limit:g}), valid only till "
                     f"{row['valid_till']}", 0, "licences.csv", evidence, "old_audit")]
    return [make(card, "met", f"Audit {number} is {months} months old and in the registry", 2,
                 next(iter(answer["evidence_files"]), "licences.csv"), evidence)]


# ---------------- evidence files ----------------
def split_evidence(card, startup, files):
    """Separate usable evidence files from findings about files that cannot be trusted."""
    good, bad = [], []
    for file in files:
        text = startup["documents"].get(file)
        if file in startup.get("images", []):
            bad.append(needs_review(card, file))
            continue
        if text is None:
            bad.append(make(card, "not_met", f"{file} was listed but not uploaded", 0, file, "", "missing_file"))
            continue
        problem = docs.problem_with(startup, file)
        if problem:
            code, reason, evidence = problem
            bad.append(make(card, "red_flag", f"{reason}. This proof is not counted.", 0, file, evidence, code, red_flag=True))
        else:
            good.append(file)
    return good, bad


def lab_card(card, startup, answer) -> list[Finding]:
    good, out = split_evidence(card, startup, answer["evidence_files"])
    if not good:
        return out or [make(card, "not_met", "No lab report uploaded", 0, "", "", "no_proof")]
    text, found = startup["documents"][good[0]], docs.facts(startup, good[0])
    number = found["lab_no"]
    if number and not data.find("labs", "accreditation_no", number) and not startup.get("records_complete", True):
        return out + [not_in_records(card, f"lab number {number}", good[0])]
    if docs.lab_of(found):
        return out + [make(card, "met", f"Report is from an accredited lab ({number})", 3, good[0],
                           data.quote(text, number) or found["quotes"].get("lab_no", ""))]
    return out + [make(card, "not_met", f"Lab {number or '(no number)'} is not in the accredited lab list", 1, good[0],
                       found["quotes"].get("issuer") or data.quote(text, "Issued by"), "unaccredited_lab")]


# ---------------- numbers and features ----------------
def value_card(card, startup, answer) -> list[Finding]:
    """Compare claimed values with the pass condition and with what the documents say."""
    good, out = split_evidence(card, startup, answer["evidence_files"])
    if not good:
        return out or [make(card, "not_met", f"Claimed only ('{answer['claim']}'), no proof uploaded", 0, "", "", "no_proof")]

    text_of = startup["documents"]
    if not card["pass_condition"]:              # free-text requirement: a supporting document is enough
        best = max(good, key=lambda f: docs.level_of(startup, f))
        level = docs.level_of(startup, best)
        return out + [make(card, "met", f"{answer['claim']}: a document supports it", level, best)]
    level, failures, shown, unread = 3, [], [], []
    for metric, rule in card["pass_condition"].items():
        claim = answer["claimed_values"].get(metric)

        if not isinstance(rule, dict):          # yes/no or text requirement: a document must back it
            if metric == "data_region":
                region = next((r for f in good if (r := docs.facts(startup, f)["data_region"])), "") or claim
                if region != rule:
                    return out + [make(card, "red_flag", f"Data is stored in {region}, not {rule}", 0, good[0],
                                       data.quote(text_of[good[0]], "region"), "data_outside_india", red_flag=True)]
            elif not (claim == rule or (isinstance(claim, str) and str(rule).lower() in claim.lower())):
                failures.append(f"{metric}: claimed {claim}")
            level = min(level, max(docs.level_of(startup, f) for f in good))
            shown.append((good[0], data.quote(text_of[good[0]], metric.split("_")[0])))
            continue

        if claim is None:
            failures.append(f"no {metric} value given")
            continue
        higher_is_better = "min" in rule
        found = []                              # (level, value, file, quoted line)
        for file in good:
            value, line = docs.read(startup, file, metric)
            if value is not None:
                found.append((docs.level_of(startup, file), value, file, line))
        if not found:                           # uploaded, but the value could not be read: a person checks
            unread.append(metric.replace("_", " "))
            continue
        tolerance = config.TOLERANCE_HIGHER if higher_is_better else config.TOLERANCE_LOWER
        for _, value, file, line in found:      # claim against every document
            gap = claim - value if higher_is_better else value - claim
            if gap > abs(value) * tolerance:
                said = ", ".join(f"{f} says {v:g}" for _, v, f, _ in found)
                out.append(make(card, "red_flag", f"Claims {metric} = {claim:g}, but {said}", 0, file, line,
                                "claim_mismatch", red_flag=True, mismatch=True))
                break
        best_level, _, file, line = max(found, key=lambda item: item[0])
        level = min(level, best_level)
        shown.append((file, line))
        values = [v for _, v, _, _ in found]
        worst = min(values) if higher_is_better else max(values)
        limit = rule["min"] if higher_is_better else rule["max"]
        if (higher_is_better and worst < limit) or (not higher_is_better and worst > limit):
            failures.append(f"{metric} is {worst:g}, needs {'at least' if higher_is_better else 'at most'} {limit:g}")

    file, line = shown[0] if shown else (good[0], "")
    if failures:
        out.append(make(card, "not_met", "Does not pass: " + "; ".join(failures), 0, file, line, "spec_fail"))
    elif any(f.code == "claim_mismatch" for f in out):
        pass
    elif unread:
        out.append(make(card, "manual", f"Could not read {', '.join(unread)} in {', '.join(good)}: a person must "
                        f"check the document", 0, good[0], "", "value_unreadable"))
    else:
        how = {3: "confirmed by an accredited lab", 2: "stated by a third party that is not in any registry",
               1: "shown only in the startup's own file"}
        out.append(make(card, "met", f"{answer['claim']}: {how[level]}", level, file, line))
    return out


def run(startup: dict, problem: dict, cards: list[dict]) -> list[Finding]:
    out = []
    for card in cards:
        checks = card.get("check", [])
        if card["type"] == "eligibility" or "patent_agent" in checks:
            continue                            # handled by the Record and Patent agents
        if card["type"] == "budget":
            out += budget_card(card, startup, problem)
            continue
        answer = startup["answers"].get(card["id"])
        if not answer:
            continue                            # the Intake agent marks it unanswered
        condition = card["pass_condition"] if isinstance(card["pass_condition"], dict) else {}
        if "licence_type" in condition:
            out += licence_card(card, startup, answer)
        elif "audit_age_months" in condition:
            out += audit_card(card, startup, answer)
        elif "physics_battery" in checks:
            out += battery_card(card, startup, answer)
        elif "lab_accredited" in condition:
            out += lab_card(card, startup, answer)
        else:
            out += value_card(card, startup, answer)
    return out
