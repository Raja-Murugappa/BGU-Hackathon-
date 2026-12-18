"""Document reader: turns a document's text into the facts every check uses.

Each fact is taken from the first of three layers that finds it:
  1. label    the exact "Label: value" lines and patterns the demo documents use (the old rules, unchanged)
  2. ai       the AI model reads the document (only when asked and a key is set). Code then checks every
              answer: a name must appear in the document, a number must appear in the line it quotes,
              and code (not the model) converts units and dates. Anything that fails is dropped.
  3. pattern  wider rules: common other labels, sentences, other units and date formats

The reader never decides anything. It reports what a document says and where; the checks decide.
"""
import re
from datetime import date
from functools import lru_cache
from pathlib import Path
import config
import llm

# ---------------- layer 1: the exact labels and patterns of the demo documents ----------------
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
# How a datasheet states the battery, e.g. "Battery: 5,000 mAh" and "Average current on battery: 300 mA".
BATTERY_RE = {"capacity_mah": r"Battery[^\n:]*:\s*([\d,]+)\s*mAh", "current_ma": r"Average current[^:]*:\s*([\d.]+)\s*mA"}
LABEL = {"issuer": ["Issued by"], "issued_for": ["Tested for", "Conducted for", "Company", "About"],
         "date": ["Report date", "Date"], "lab_no": ["Lab accreditation no."], "model": ["Model"],
         "data_region": ["Data centre region"]}

# ---------------- layer 3: wider rules ----------------
WIDER_LABEL = {
    "issuer": ["Issuing organisation", "Issuing organization", "Issuing authority", "Issuer", "Certified by",
               "Testing laboratory", "Laboratory", "Lab name", "From"],
    "issued_for": ["Client", "Customer", "Prepared for", "Study sponsor", "Sponsor", "Organisation", "Organization",
                   "Regarding", "Subject", "Company name"],
    "date": ["Date of report", "Date of issue", "Issue date", "Issued on", "Dated", "Test date", "Report dated"],
    "lab_no": ["NABL accreditation number", "NABL accreditation no.", "NABL certificate no.", "Accreditation number",
               "Accreditation no.", "Accreditation certificate no.", "Lab accreditation number"],
    "model": ["Model number", "Model no.", "Device model"],
    "data_region": ["Hosting region", "Data center region", "Server region", "Data stored in", "Data location",
                    "Data residency"],
}
END = r"\s*\.?\s*$"
WIDER_SENTENCE = {
    "issuer": [r"\bissued by\s+(.+?)" + END],
    "issued_for": [r"\b(?:carried out|conducted|performed|prepared|tested|done)\s+for\s+(.+?)" + END,
                   r"\b(?:letter|report|certificate|document) is (?:about|regarding|for)\s+(.+?)" + END,
                   r"\bbelongs to\s+(.+?)" + END],
    "date": [r"\b(?:is )?dated\s+(.+?)" + END],
    "model": [r"\bmodel (?:offered |number )?is\s+(.+?)" + END],
    "data_region": [r"\bhosted in (?:the )?(.+?) region\b", r"\bdata is (?:stored|kept|hosted) in (?:the )?(.+?)" + END],
}
NUM = r"(\d[\d,]*(?:\.\d+)?)"
PCT = NUM + r"\s*%"
# A value never comes from across a ';' or '|': one line can list several facts.
WIDER_VALUE = {
    "accuracy_pct": [r"(?:\+/-|accura\w*|error|deviation)[^\d\n%;|]{0,30}?" + PCT],
    "water_saving_pct": [r"(?:fell|reduc\w*|less|sav\w*|cut|lower\w*|drop\w*|declin\w*|decreas\w*)[^\d\n%;|]{0,30}?" + PCT,
                         PCT + r"\s*(?:\w+\s+){0,2}(?:less|lower|reduction|saving|fewer|decrease)"],
    "improvement_pct": [r"(?:rose|increas\w*|improv\w*|grew|up by|higher)[^\d\n%;|]{0,30}?" + PCT,
                        PCT + r"\s*(?:\w+\s+){0,2}(?:improvement|increase|gain|higher|better)"],
    "sensitivity_pct": [r"sensitivity[^\d\n%;|]{0,20}?" + PCT],
    "specificity_pct": [r"specificity[^\d\n%;|]{0,20}?" + PCT],
    "uptime_pct": [PCT + r"\s*(?:uptime|availability)", r"(?:uptime|availability)[^\d\n%;|]{0,20}?" + PCT],
}
SECONDS = r"\s*(s|sec|secs|seconds?|min|mins|minutes?)\b"
TIME_UNITS = {"s", "sec", "secs", "second", "seconds", "min", "mins", "minute", "minutes"}
WIDER_TIME = {"update_s": r"(?:update|refresh|reporting)\w*[^\d\n;|]{0,30}?" + NUM + SECONDS,
              "alert_latency_s": r"(?:latency|delay)[^\d\n;|]{0,20}?" + NUM + SECONDS}
WIDER_RAM = r"\bram\b[^\d\n]{0,20}?" + NUM + r"\s*(gb|mb)\b"
LAB_NUMBER = r"\b([A-Z]{2,}[A-Z0-9]*(?:[-/][A-Z0-9]+)+)\b"
MONTHS = {m: i + 1 for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct",
                                          "nov", "dec"])}
METRICS = list(PATTERNS)
PROMPT = (Path(__file__).resolve().parents[1] / "prompts" / "reader.txt").read_text(encoding="utf-8")


# ---------------- helpers ----------------
def plain(line: str) -> str:
    """One line written the way the patterns expect: ± as +/-, "percent" as %, no thousands commas."""
    line = line.replace("±", "+/-").replace("\u2212", "-").replace("\u00a0", " ")
    line = re.sub(r"\s*\bper\s?cent\b", "%", line, flags=re.IGNORECASE)
    return re.sub(r"(?<=\d),(?=\d{3}\b)", "", line)


def to_number(text) -> float | None:
    try:
        return float(str(text).replace(",", ""))
    except (TypeError, ValueError):
        return None


def parse_date(text: str) -> date | None:
    """ISO, "10 April 2026", "April 10, 2026", or day-first "10/04/2026" (the Indian way)."""
    text = text.strip().rstrip(".")
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        pass
    found = re.search(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]{3,})\.?,?\s+(\d{4})\b", text)
    if found and found.group(2)[:3].lower() in MONTHS:
        day, month, year = int(found.group(1)), MONTHS[found.group(2)[:3].lower()], int(found.group(3))
    else:
        found = re.search(r"\b([A-Za-z]{3,})\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})\b", text)
        if found and found.group(1)[:3].lower() in MONTHS:
            day, month, year = int(found.group(2)), MONTHS[found.group(1)[:3].lower()], int(found.group(3))
        else:
            found = re.search(r"\b(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})\b", text)
            if not found:
                return None
            day, month, year = int(found.group(1)), int(found.group(2)), int(found.group(3))
    try:
        return date(year, month, day)
    except ValueError:
        return None


def mah(value: float, unit: str) -> float | None:
    unit = unit.lower()
    return value * 1000 if unit == "ah" else value if unit == "mah" else None


def ma(value: float, unit: str) -> float | None:
    unit = unit.replace("μ", "µ").lower()
    return {"a": value * 1000, "ma": value, "µa": value / 1000, "ua": value / 1000}.get(unit)


def seconds(value: float, unit: str) -> float:
    return value * 60 if unit.lower().startswith("min") else value


def has_number(line: str, value: float) -> bool:
    """True when the line states this number (as written: "19", "19.0", "19,000")."""
    return any(abs(float(n) - value) <= 1e-6 * max(1.0, abs(value))
               for n in re.findall(r"(?<![\d.])\d+(?:\.\d+)?", plain(line)))


def in_text(phrase: str, text: str) -> str:
    """The line containing the phrase (case and spacing ignored), or ""."""
    wanted = " ".join(str(phrase).lower().split())
    if not wanted:
        return ""
    return next((line.strip() for line in text.splitlines() if wanted in " ".join(line.lower().split())), "")


def by_label(lines: list[str], labels: list[str]) -> tuple[str, str]:
    """(value, line) of the first "Label: value" line, label case ignored, or ("", "")."""
    for label in labels:
        pattern = rf"^\s*{re.escape(label)}\s*[:\-–]\s*(.+?)\s*$"
        for line in lines:
            match = re.match(pattern, line, re.IGNORECASE)
            if match:
                return match.group(1), line.strip()
    return "", ""


def line_of(text: str, start: int, end: int) -> str:
    left = text.rfind("\n", 0, start) + 1
    right = text.find("\n", end)
    return text[left: right if right >= 0 else len(text)].strip()


# ---------------- the three layers ----------------
def _label_layer(text: str) -> dict:
    """Exactly what the checks read before the reader existed."""
    lines = text.splitlines()
    out = {}
    for key in ("issuer", "lab_no", "model", "data_region"):
        value, line = by_label_exact(lines, LABEL[key])
        if value:
            out[key] = (value, line)
    names = [(v, line) for label in LABEL["issued_for"] for v, line in [by_label_exact(lines, [label])] if v]
    if names:
        out["issued_for"] = names
    for label in LABEL["date"]:
        value, line = by_label_exact(lines, [label])
        if value:
            try:
                out["date"] = (date.fromisoformat(value), line)
            except ValueError:
                pass
            break
    for key, pattern in BATTERY_RE.items():
        match = re.search(pattern, text)
        if match:
            out[key] = (float(match.group(1).replace(",", "")), line_of(text, match.start(), match.end()))
    values = {}
    for metric, patterns in PATTERNS.items():
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                values[metric] = (float(match.group(1)), line_of(text, match.start(), match.end()))
                break
    out["values"] = values
    return out


def by_label_exact(lines: list[str], labels: list[str]) -> tuple[str, str]:
    """The old data_loader.field(): "Label: value" at the start of a line, label case kept."""
    for label in labels:
        for line in lines:
            match = re.match(rf"^{re.escape(label)}\s*:\s*(.+)$", line)
            if match:
                return match.group(1).strip(), line.strip()
    return "", ""


def _pattern_layer(text: str) -> dict:
    lines = text.splitlines()
    out = {}
    for key in ("issuer", "lab_no", "model", "data_region"):
        value, line = by_label(lines, WIDER_LABEL[key])
        if value:
            out[key] = (value, line)
    names = [(v, line) for label in WIDER_LABEL["issued_for"] for v, line in [by_label(lines, [label])] if v]
    value, line = by_label(lines, WIDER_LABEL["date"] + LABEL["date"])
    if value and parse_date(value):
        out["date"] = (parse_date(value), line)
    for line in lines:
        for key, patterns in WIDER_SENTENCE.items():
            for pattern in patterns:
                match = re.search(pattern, line, re.IGNORECASE)
                if not match:
                    continue
                found = match.group(1).strip()
                if key == "issued_for":
                    names.append((found, line.strip()))
                elif key == "date":
                    if "date" not in out and parse_date(found):
                        out["date"] = (parse_date(found), line.strip())
                else:
                    out.setdefault(key, (found, line.strip()))
        if "lab_no" not in out and re.search(r"accredit|nabl", line, re.IGNORECASE):
            match = re.search(LAB_NUMBER, line)
            if match:
                out["lab_no"] = (match.group(1), line.strip())
    if names:
        out["issued_for"] = names

    capacity = current = None
    for line in lines:
        flat = plain(line)
        if capacity is None:
            match = re.search(NUM + r"\s*(mAh|Ah)\b", flat, re.IGNORECASE)
            if match:
                capacity = (mah(to_number(match.group(1)), match.group(2)), line.strip())
        if current is None and re.search(r"current|draw|consumption", flat, re.IGNORECASE):
            match = re.search(NUM + r"\s*(mA|µA|μA|uA|A)\b(?!h)", flat)
            if match:
                current = (ma(to_number(match.group(1)), match.group(2)), line.strip())
    if capacity:
        out["capacity_mah"] = capacity
    if current:
        out["current_ma"] = current

    values = {}
    for line in lines:
        flat = plain(line)
        for metric, patterns in WIDER_VALUE.items():
            for pattern in patterns:
                match = re.search(pattern, flat, re.IGNORECASE)
                if match and metric not in values:
                    values[metric] = (to_number(match.group(1)), line.strip())
        for metric, pattern in WIDER_TIME.items():
            match = re.search(pattern, flat, re.IGNORECASE)
            if match and metric not in values:
                values[metric] = (seconds(to_number(match.group(1)), match.group(2)), line.strip())
        match = re.search(WIDER_RAM, flat, re.IGNORECASE)
        if match and "min_ram_gb" not in values:
            gb = to_number(match.group(1))
            values["min_ram_gb"] = (gb / 1024 if match.group(2).lower() == "mb" else gb, line.strip())
        # "from 100 to 76 kL": a fall is a saving, a rise is an improvement
        match = re.search(r"\bfrom\s+" + NUM + r"\s*\S*\s+to\s+" + NUM, flat, re.IGNORECASE)
        if match:
            before, after = to_number(match.group(1)), to_number(match.group(2))
            if before:
                change = round(abs(after - before) / before * 100, 1)
                metric = "water_saving_pct" if after < before and re.search(r"water|irrigation|consum", flat, re.I) \
                    else "improvement_pct" if after > before else ""
                if metric and metric not in values:
                    values[metric] = (change, line.strip())
    out["values"] = values
    return out


AMOUNT = llm.obj(value=llm.NUMBER_OR_NULL, unit=llm.TEXT, quote=llm.TEXT)
SCHEMA = llm.obj(
    issuer=llm.TEXT, issued_for=llm.arr(llm.TEXT), date_as_written=llm.TEXT, lab_accreditation_no=llm.TEXT,
    model=llm.TEXT, data_region=llm.TEXT, battery_capacity=AMOUNT, average_current=AMOUNT,
    values=llm.arr(llm.obj(metric=llm.one_of(*METRICS), value=llm.NUMBER_OR_NULL, unit=llm.TEXT, quote=llm.TEXT)),
)


def _ai_layer(text: str) -> tuple[dict, str]:
    """The AI model's reading, keeping only what code can confirm in the document."""
    reply, note = llm.structured(PROMPT % text, SCHEMA)
    if not reply:
        return {}, note
    return checked(reply, text), ""


def checked(reply: dict, text: str) -> dict:
    """Drops every AI answer the document does not back up. Code converts units and dates."""
    out = {}
    for key, field in (("issuer", "issuer"), ("lab_no", "lab_accreditation_no"), ("model", "model"),
                       ("data_region", "data_region")):
        line = in_text(reply.get(field, ""), text)
        if line:
            out[key] = (reply[field].strip(), line)
    names = [(n.strip(), line) for n in reply.get("issued_for", []) if (line := in_text(n, text))]
    if names:
        out["issued_for"] = names
    line = in_text(reply.get("date_as_written", ""), text)
    when = parse_date(reply.get("date_as_written", "")) if line else None
    if when:
        out["date"] = (when, line)

    def amount(item, convert):
        value, line = item.get("value"), in_text(item.get("quote", ""), text)
        if value is None or not line or not has_number(line, value):
            return None
        converted = convert(float(value), item.get("unit", "").strip())
        return (converted, line) if converted is not None else None

    for key, field, convert in (("capacity_mah", "battery_capacity", mah), ("current_ma", "average_current", ma)):
        found = amount(reply.get(field) or {}, convert)
        if found:
            out[key] = found
    values = {}
    for item in reply.get("values", []):
        metric = item.get("metric")
        if metric not in METRICS or metric in values:
            continue
        unit = item.get("unit", "").strip().lower()
        if metric.endswith("_pct"):
            convert = lambda v, u: v if u in ("%", "percent", "per cent", "") else None
        elif metric.endswith("_s"):
            convert = lambda v, u: seconds(v, u) if u in TIME_UNITS else None
        else:
            convert = lambda v, u: v if u == "gb" else v / 1024 if u == "mb" else None
        found = amount({**item, "unit": unit}, convert)
        if found:
            values[metric] = found
    out["values"] = values
    return out


# ---------------- the reader ----------------
def read(text: str, ai: bool = False) -> dict:
    """Facts of one document. ai=True lets the AI model read it too (when a key is set)."""
    return _read(text or "", bool(ai and config.llm_key()))


@lru_cache(maxsize=2048)
def _read(text: str, ai: bool) -> dict:
    layers = [("label", _label_layer(text))]
    note = ""
    if ai:
        found, note = _ai_layer(text)
        layers.append(("ai", found))
    layers.append(("pattern", _pattern_layer(text)))

    facts = {"issuer": "", "issued_for": [], "date": "", "lab_no": "", "model": "", "data_region": "",
             "capacity_mah": None, "current_ma": None, "values": {}, "quotes": {}, "sources": {}, "note": note}
    for source, layer in layers:
        for key in ("issuer", "lab_no", "model", "data_region", "capacity_mah", "current_ma", "date"):
            if key in layer and not facts["sources"].get(key):
                value, line = layer[key]
                facts[key] = value.isoformat() if isinstance(value, date) else value
                facts["quotes"][key], facts["sources"][key] = line, source
        if layer.get("issued_for") and not facts["issued_for"]:
            facts["issued_for"] = [name for name, _ in layer["issued_for"]]
            facts["quotes"]["issued_for"], facts["sources"]["issued_for"] = layer["issued_for"][0][1], source
        for metric, (value, line) in layer.get("values", {}).items():
            if metric not in facts["values"] and value is not None:
                facts["values"][metric] = {"value": value, "quote": line, "source": source}
    return facts
