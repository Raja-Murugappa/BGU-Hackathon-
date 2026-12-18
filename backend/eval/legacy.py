"""FROZEN copy of how the checks read documents before the reader (December 2026).

Do not edit or import this from the app. It exists only so eval/run_eval.py can show the old rules
next to the new reader on the same documents.
"""
import re
from datetime import date
import config
import data_loader as data

PATTERNS = {
    "water_saving_pct": [r"fell ([\d.]+)%", r"([\d.]+)%[\w ]{0,20}sav"],
    "accuracy_pct": [r"\+/-\s*([\d.]+)%", r"accuracy:?\s*([\d.]+)%"],
    "sensitivity_pct": [r"sensitivity ([\d.]+)%"],
    "specificity_pct": [r"specificity ([\d.]+)%"],
    "improvement_pct": [r"rose ([\d.]+)%", r"([\d.]+)% improvement"],
    "update_s": [r"update rate:\s*([\d.]+)\s*s"],
    "alert_latency_s": [r"latency\s*([\d.]+)\s*s"],
    "uptime_pct": [r"([\d.]+)% uptime"],
    "min_ram_gb": [r"minimum ram:\s*([\d.]+)\s*gb"],
}
BATTERY_RE = {"capacity_mah": r"Battery[^\n:]*:\s*([\d,]+)\s*mAh", "current_ma": r"Average current[^:]*:\s*([\d.]+)\s*mA"}


def number(text, metric):
    for pattern in PATTERNS[metric]:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return float(match.group(1))
    return None


def battery(text, key):
    match = re.search(BATTERY_RE[key], text)
    return float(match.group(1).replace(",", "")) if match else None


def named_companies(text):
    names = [data.field(text, label) for label in ("Tested for", "Conducted for", "Company", "About")]
    issuer = data.field(text, "Issued by")
    if "(fictional startup)" in issuer:
        names.append(issuer.replace("(fictional startup)", "").strip())
    return [n for n in names if n]


def doc_date(text):
    try:
        return date.fromisoformat(data.field(text, "Report date") or data.field(text, "Date"))
    except ValueError:
        return None


def lab_of(text):
    lab = data.find("labs", "accreditation_no", data.field(text, "Lab accreditation no."))
    if not lab or lab["lab_name"] != data.field(text, "Issued by"):
        return None
    return lab if date.fromisoformat(lab["valid_till"]) >= (doc_date(text) or config.AS_OF) else None


def level_of(filename, text):
    if (data.field(text, "Lab accreditation no.") and lab_of(text)) or filename.startswith("client_letter"):
        return 3
    return 1


def read(text: str, filename: str) -> dict:
    """The facts the old checks could see in a document."""
    named = named_companies(text)
    when = doc_date(text)
    return {
        "issuer": data.field(text, "Issued by"),
        "issued_for": next((n for n in named if "(fictional" not in n), named[0] if named else ""),
        "date": when.isoformat() if when else "",
        "lab_no": data.field(text, "Lab accreditation no."),
        "model": data.field(text, "Model"),
        "data_region": data.field(text, "Data centre region"),
        "capacity_mah": battery(text, "capacity_mah"),
        "current_ma": battery(text, "current_ma"),
        "values": {m: v for m in PATTERNS if (v := number(text, m)) is not None},
        "level": level_of(filename, text),
    }
