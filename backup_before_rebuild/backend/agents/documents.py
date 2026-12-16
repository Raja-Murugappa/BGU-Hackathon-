"""Shared helpers: is a document trustworthy, and what numbers does it state?"""
import re
from datetime import date
import config
import data_loader as data

# Patterns that pick a number out of a document, per value in a card's pass condition.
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


def generic_pattern(metric: str) -> str:
    """For a measure with no fixed pattern: its name followed or preceded by a number."""
    name = r"\s*".join(re.escape(w) for w in metric.split("_") if w not in ("pct", "s", "gb", "min", "max"))
    return rf"{name}\D{{0,25}}?(\d+(?:\.\d+)?)" if name else r"(?!x)x(\d)"


def read(startup: dict, file: str, metric: str):
    """What a document says: a verified Claude reading if there is one, else the text patterns."""
    found = startup.get("readings", {}).get(file, {}).get(metric)
    if found:
        return found["value"], found["quote"]
    return number(startup["documents"][file], metric)


def number(text: str, metric: str):
    """(value, quoted line) for a metric, or (None, "")."""
    for pattern in PATTERNS.get(metric) or [generic_pattern(metric)]:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            start = text.rfind("\n", 0, match.start()) + 1
            end = text.find("\n", match.end())
            return float(match.group(1)), text[start: end if end >= 0 else len(text)].strip()
    return None, ""


def named_companies(text: str) -> list[str]:
    """Every company the document says it is about."""
    names = [data.field(text, label) for label in ("Tested for", "Conducted for", "Company", "About")]
    issuer = data.field(text, "Issued by")
    if "(fictional startup)" in issuer:
        names.append(issuer.replace("(fictional startup)", "").strip())
    return [n for n in names if n]


def doc_date(text: str):
    try:
        return date.fromisoformat(data.field(text, "Report date") or data.field(text, "Date"))
    except ValueError:
        return None


def lab_of(text: str):
    """The accredited lab row for a report, or None if the lab is not accredited."""
    lab = data.find("labs", "accreditation_no", data.field(text, "Lab accreditation no."))
    if not lab or lab["lab_name"] != data.field(text, "Issued by"):
        return None
    return lab if date.fromisoformat(lab["valid_till"]) >= (doc_date(text) or config.AS_OF) else None


def problem_with(text: str, startup: dict):
    """A reason this document cannot be used as proof: (code, reason, quote) or None."""
    for name in named_companies(text):
        if name.lower() != startup["company_name"].lower():
            return "name_mismatch", f"Issued for '{name}', not {startup['company_name']}", data.quote(text, name)
    when = doc_date(text)
    if when and startup.get("incorporated") and when < date.fromisoformat(startup["incorporated"]):
        return ("date_before_incorporation", f"Dated {when}, before the company existed ({startup['incorporated']})",
                data.quote(text, str(when)))
    if when and when > config.AS_OF:
        return "future_date", f"Dated {when}, which is in the future", data.quote(text, str(when))
    return None


def level_of(filename: str, text: str) -> int:
    """3 = accredited lab or government/client letter, 1 = the startup's own file."""
    if (data.field(text, "Lab accreditation no.") and lab_of(text)) or filename.startswith("client_letter"):
        return 3
    return 1
