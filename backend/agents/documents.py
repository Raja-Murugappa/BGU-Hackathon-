"""Shared helpers: is a document trustworthy, and what does it state? The facts come from agents/reader.py."""
import re
from datetime import date
import config
import data_loader as data
from agents import reader

PATTERNS = reader.PATTERNS       # the exact patterns, still used by verify.stated()


def facts(startup: dict, file: str) -> dict:
    """What one uploaded document says. The AI model reads it too when the run allows AI."""
    return reader.read(startup["documents"].get(file, ""), ai=startup.get("ai_reader", False))


def generic_pattern(metric: str) -> str:
    """For a measure with no fixed pattern: its name followed or preceded by a number."""
    name = r"\s*".join(re.escape(w) for w in metric.split("_") if w not in ("pct", "s", "gb", "min", "max"))
    return rf"{name}\D{{0,25}}?(\d+(?:\.\d+)?)" if name else r"(?!x)x(\d)"


def read(startup: dict, file: str, metric: str):
    """(value, quoted line) a document states for a metric, or (None, "").
    A value the startup typed and the document contains comes first, then the reader's facts."""
    found = startup.get("readings", {}).get(file, {}).get(metric)
    if found:
        return found["value"], found["quote"]
    found = facts(startup, file)["values"].get(metric)
    if found:
        return found["value"], found["quote"]
    return (None, "") if metric in PATTERNS else number(startup["documents"][file], metric)


def number(text: str, metric: str):
    """(value, quoted line) for a metric, or (None, "")."""
    for pattern in PATTERNS.get(metric) or [generic_pattern(metric)]:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            start = text.rfind("\n", 0, match.start()) + 1
            end = text.find("\n", match.end())
            return float(match.group(1)), text[start: end if end >= 0 else len(text)].strip()
    return None, ""


def company_core(name: str) -> str:
    """A company name without legal words, case or punctuation: "Kovai Soil Sense Pvt. Ltd." -> "kovai soil sense"."""
    name = re.sub(r"\((?:fictional|fictional startup)\)", " ", name.lower())
    name = re.sub(r"[^a-z0-9]+", " ", name)
    name = re.sub(r"\b(?:private|pvt|limited|ltd|llp|inc|co)\b", " ", name)
    return " ".join(name.split())


def same_company(a: str, b: str) -> bool:
    a, b = company_core(a), company_core(b)
    return bool(a and b) and (a == b or f" {a} " in f" {b} " or f" {b} " in f" {a} ")


def is_self(issuer: str, startup: dict) -> bool:
    """True when the startup issued the document itself."""
    return "(fictional startup)" in issuer or same_company(issuer, startup["company_name"])


def named_companies(found: dict) -> list[str]:
    """Every company the document says it is about."""
    names = list(found["issued_for"])
    if "(fictional startup)" in found["issuer"]:
        names.append(found["issuer"].replace("(fictional startup)", "").strip())
    return [n for n in names if n]


def doc_date(found: dict):
    try:
        return date.fromisoformat(found["date"])
    except (TypeError, ValueError):
        return None


def lab_of(found: dict):
    """The accredited lab row for a report, or None if the lab is not accredited."""
    lab = data.find("labs", "accreditation_no", found["lab_no"])
    if not lab or " ".join(lab["lab_name"].lower().split()) != " ".join(found["issuer"].lower().split()):
        return None
    return lab if date.fromisoformat(lab["valid_till"]) >= (doc_date(found) or config.AS_OF) else None


def problem_with(startup: dict, file: str):
    """A reason this document cannot be used as proof: (code, reason, quote) or None."""
    found, text = facts(startup, file), startup["documents"].get(file, "")
    for name in named_companies(found):
        if not same_company(name, startup["company_name"]):
            return ("name_mismatch", f"Issued for '{name}', not {startup['company_name']}",
                    data.quote(text, name) or found["quotes"].get("issued_for", ""))
    when = doc_date(found)
    quote = data.quote(text, str(when)) or found["quotes"].get("date", "")
    if when and startup.get("incorporated") and when < date.fromisoformat(startup["incorporated"]):
        return "date_before_incorporation", f"Dated {when}, before the company existed ({startup['incorporated']})", quote
    if when and when > config.AS_OF:
        return "future_date", f"Dated {when}, which is in the future", quote
    return None


def level_from(found: dict, startup: dict) -> int:
    """How strong a document is as proof, from WHO wrote it (never from the file or upload slot name).
    3 = an accredited lab, confirmed in the lab registry (number, lab name and validity)
    2 = someone other than the startup, naming the startup, but not in any registry (a client letter)
    1 = the startup's own document, or one whose author cannot be told"""
    if found["lab_no"] and lab_of(found):
        return 3
    issuer = found["issuer"]
    if issuer and not is_self(issuer, startup) and any(same_company(n, startup["company_name"])
                                                       for n in found["issued_for"]):
        return 2
    return 1


def level_of(startup: dict, file: str) -> int:
    return level_from(facts(startup, file), startup)
