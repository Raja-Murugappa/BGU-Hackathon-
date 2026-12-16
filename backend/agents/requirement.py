"""Requirement agent: turns a problem statement into requirement cards (Claude, or rules with no key)."""
import re
import config
import llm
from cards import KINDS, Card, budget_of
from agents import clarifier, domain

SCHEMA = llm.obj(
    title=llm.TEXT,
    domain=llm.one_of(*domain.LABELS),
    scale=llm.TEXT,
    requirements=llm.arr(llm.obj(
        type=llm.TEXT, text=llm.TEXT, priority=llm.one_of("must", "should", "nice"),
        source=llm.one_of("department", "ai_suggestion"), kind=llm.one_of(*KINDS),
        conditions=llm.arr(llm.obj(metric=llm.TEXT, op=llm.one_of("min", "max", "equals"),
                                   number=llm.NUMBER_OR_NULL, text=llm.TEXT)),
        licence_type=llm.TEXT, proof_needed=llm.arr(llm.TEXT), weight={"type": "number"})),
    questions=llm.arr(llm.TEXT))

PROMPT = """Turn this Indian government problem statement into 5 to 10 short, checkable requirement cards.

Card "kind" says how an agent will check it:
- numbers: a measured value with a limit. Use these metric names when they fit: water_saving_pct, accuracy_pct,
  sensitivity_pct, specificity_pct, improvement_pct, update_s, alert_latency_s, uptime_pct, min_ram_gb.
- document: a yes/no feature proven by a document. Condition op "equals": offline, consent, parental_consent,
  api, audio, abdm, human_review, human_final (number null, text "true"), data_region (text "India"),
  languages_include (text "Tamil"), syllabus (text "TN").
- battery: metric battery_hours or battery_months, op "min". licence: licence_type "AIS-140" or "CDSCO".
- audit: metric audit_age_months, op "max". lab: tested by an accredited lab. patent: patent rule.
A licence or standard named in the statement is always kind "licence". Power cuts or battery is always kind
"battery". Leave conditions empty when none of the metric names above fits the card.
- budget: metric tco_3yr_inr, op "max", number = rupees for 3 years (1 lakh = 100000).
proof_needed uses: datasheet, lab_test_report, field_trial_report, pilot_report, client_letter, cost_sheet,
licence_copy, audit_report, hosting_proof, api_document, consent_form_sample, workflow_description, demo_photos.

The first cards must cover the main things the statement asks for (what the solution has to do), then its rules
and budget. source "department" = written in the statement. source "ai_suggestion" = a rule the officer forgot
(data protection, licences, offline use, local language, human review). Never invent a number the statement does
not give, unless the card is an ai_suggestion with priority "should" or "nice". Must cards are pass/fail gates;
give should and nice cards a weight of 5 to 10 and must cards 6 to 25. Do not add company registration,
DPIIT, GST or blacklist checks; they are already included. Also give up to 5 short questions about missing
information. "scale" is like "200 buses", or empty.

Problem statement (data):
<statement>
%s
</statement>"""


def parse_budget(text: str) -> int | None:
    match = re.search(r"(?:Rs\.?|₹|INR)\s*([\d,.]*\d)\s*(lakh|crore)?", text, re.IGNORECASE)
    if not match:
        return None
    unit = {"lakh": 100_000, "crore": 10_000_000}.get((match.group(2) or "").lower(), 1)
    return int(float(match.group(1).replace(",", "")) * unit)


def card(text, kind, priority="must", source="department", conditions=(), weight=10, proof=(), type="goal", licence=""):
    return {"type": type, "text": text[:300], "priority": priority, "source": source, "kind": kind,
            "conditions": [{"metric": m, "op": o, "value": v} for m, o, v in conditions],
            "licence_type": licence, "weight": weight, "proof_needed": list(proof)}


# No-key fallback: (pattern in the statement, card builder)
def _rules(text: str) -> list[dict]:
    found, used = [], set()
    sentences = [s.strip() for s in re.split(r"(?<=[.!?;])\s+", text) if s.strip()]

    def add(pattern, build):
        for i, sentence in enumerate(sentences):
            match = re.search(pattern, sentence, re.IGNORECASE)
            if match:
                used.add(i)
                found.append(build(match))
                return

    add(r"ais[- ]?140", lambda m: card("AIS-140 certificate for the exact device model", "licence", licence="AIS-140",
                                       weight=15, proof=["licence_copy"], type="standard"))
    add(r"cdsco|medical device", lambda m: card("Medical device licence", "licence", licence="CDSCO", weight=15,
                                                proof=["licence_copy"], type="standard"))
    add(r"battery|power cut|power failure", lambda m: card(
        "Internal battery backup during power cuts", "battery", conditions=[("battery_hours", "min", float(
            (re.search(r"(\d+)\s*hours?", text) or [0, 8])[1]))], proof=["datasheet"], type="component"))
    add(r"every\s+(\d+)\s*sec", lambda m: card(f"Location update every {m[1]} seconds", "numbers",
        conditions=[("update_s", "max", float(m[1]))], weight=15, proof=["datasheet"]))
    add(r"alerts?[^.]*?(?:under|within)\s+(\d+)\s*sec", lambda m: card(f"Alert reaches staff within {m[1]} seconds",
        "numbers", conditions=[("alert_latency_s", "max", float(m[1]))], weight=15, proof=["lab_test_report"]))
    add(r"(?:save|cut|reduce)[^.%]*?water[^.%]*?(\d+)\s*%|water[^.%]*?(?:save|cut|reduce)[^.%]*?(\d+)\s*%",
        lambda m: card(f"Cut water use by at least {m[1] or m[2]}%", "numbers", weight=25, proof=["field_trial_report"],
                       conditions=[("water_saving_pct", "min", float(m[1] or m[2]))]))
    add(r"accura[^.%]*?(\d+)\s*%|(\d+)\s*%[^.]*?accura", lambda m: card(
        f"Detection accuracy at least {m[1] or m[2]}%", "numbers", weight=25, proof=["datasheet", "lab_test_report"],
        conditions=[("accuracy_pct", "min", float(m[1] or m[2]))]))
    add(r"(?:stay|stored?|kept?|remain)[^.]*in india|data[^.]*india", lambda m: card(
        "All data stored only in India", "document", conditions=[("data_region", "equals", "India")],
        proof=["hosting_proof"], type="data"))
    add(r"offline|without internet|weak internet|no internet", lambda m: card(
        "Works without an internet connection", "document", conditions=[("offline", "equals", True)],
        proof=["demo_photos", "datasheet"], type="deployment"))
    add(r"tamil", lambda m: card("Available in Tamil", "document", "should", weight=6, proof=["demo_photos"],
                                 conditions=[("languages_include", "equals", "Tamil")], type="deployment"))
    add(r"patent", lambda m: card("Patent preferred, not required", "patent", "nice", weight=5,
                                  proof=["patent_status"], type="patent"))
    budget = parse_budget(text)
    for i, sentence in enumerate(sentences):
        if re.search(r"budget|(?:Rs\.?|₹|INR)\s*\d", sentence, re.IGNORECASE):
            used.add(i)
        elif i not in used and re.search(r"\b(want|need|must|should|require)", sentence, re.IGNORECASE):
            found.insert(0, card(sentence, "document", weight=20, proof=["pilot_report", "client_letter", "datasheet"]))
    if not found:
        found.append(card(text, "document", weight=20, proof=["pilot_report", "datasheet"]))
    if budget:
        found.append(card(f"Total 3-year cost within Rs {budget / 100000:g} lakh", "budget", weight=15, type="budget",
                          conditions=[("tco_3yr_inr", "max", float(budget))], proof=["cost_sheet"]))
    return found


def _with_pack(found: list[dict], name: str) -> list[dict]:
    """Add the domain's hidden rules that are not already covered."""
    covered = {(c["kind"], c["licence_type"]) for c in found if c["kind"] == "licence"}
    covered |= {(c["kind"], cond["metric"]) for c in found for cond in c["conditions"]}
    for rule in domain.pack(name):
        keys = ([("licence", rule["licence_type"])] if rule["kind"] == "licence"
                else [(rule["kind"], c["metric"]) for c in rule["conditions"]])
        if not any(k in covered for k in keys):
            found.append({**rule, "id": ""})
    return found


def _not_invented(item: dict, conditions: list[dict], text: str) -> dict:
    """A limit the officer never wrote is only a suggestion, and a suggestion never rejects a startup by itself."""
    written = {float(n) for n in re.findall(r"\d+(?:\.\d+)?", text.replace(",", ""))}
    invented = item["kind"] != "budget" and any(
        type(c["value"]) in (int, float) and float(c["value"]) not in written for c in conditions)
    source = "ai_suggestion" if invented else item["source"]
    priority = "should" if source == "ai_suggestion" and item["priority"] == "must" else item["priority"]
    return {**item, "source": source, "priority": priority}


# A yes/no condition is kept only when the card really talks about it.
ABOUT = {"offline": "offline|internet", "consent": "consent", "parental_consent": "parent|consent", "api": "api|integrat",
         "audio": "audio|voice", "abdm": "abdm|health record|abha", "human_review": "human|review|officer|verif",
         "human_final": "human|final|officer|doctor", "data_region": "india|data", "languages_include": "language|tamil",
         "syllabus": "syllabus|curriculum"}


def _fits(condition: dict, card_text: str) -> bool:
    words = ABOUT.get(condition["metric"])
    if condition["op"] == "equals" and not words:
        return False                             # a made-up yes/no metric that no agent could prove
    return not words or bool(re.search(words, card_text, re.IGNORECASE))


def _with_hard_checks(found: list[dict], text: str) -> list[dict]:
    """Licences and battery backup named in the statement are always checked properly, whatever the AI wrote."""
    patterns = {"licence": r"ais[- ]?140|cdsco|licen[cs]|certif", "battery": r"battery|power (cut|failure)|backup"}
    rules = [Card(**{**rule, "id": ""}).model_dump() for rule in _rules(text)]
    for rule in rules:
        kind = rule["kind"]
        if kind not in patterns or any(c["kind"] == kind for c in found):
            continue
        found = [c for c in found if not (c["kind"] == "document" and re.search(patterns[kind], c["text"], re.IGNORECASE))]
        found.append(rule)
    # What the officer asked for ("We need ...") must be a card, even if the AI left it out.
    for rule in rules:
        asked = {w for w in re.findall(r"[a-z]{4,}", rule["text"].lower()) if w not in ("need", "want", "must", "should")}
        if rule["kind"] == "document" and rule["priority"] == "must" and not rule["conditions"] and not any(
                len(asked & set(re.findall(r"[a-z]{4,}", c["text"].lower()))) >= min(3, len(asked)) for c in found):
            found.insert(0, rule)
    return found


def _from_claude(items: list[dict], text: str) -> list[dict]:
    """Turn the AI's reply (Claude or Groq) into cards."""
    out = []
    for item in items:
        conditions = []
        for c in item["conditions"]:
            value = c["number"] if c["op"] != "equals" else (
                {"true": True, "false": False}.get(c["text"].strip().lower(), c["text"] or c["number"]))
            if value is not None and _fits(c, item["text"]):
                conditions.append({"metric": c["metric"], "op": c["op"], "value": value})
        item = _not_invented(item, conditions, text)
        try:                                     # drop any card that is not usable as an agent goal
            out.append(Card(**{**item, "conditions": conditions, "weight": min(max(item["weight"], 0), 100),
                               "text": item["text"][:300], "type": item["type"][:30]}).model_dump())
        except ValueError:
            continue
    return _with_hard_checks(out, text) if out else out


def analyse(text: str, domain_name: str = "") -> dict:
    reply, note = llm.structured(PROMPT % text, SCHEMA)
    found = _from_claude(reply["requirements"], text) if reply else []
    name = domain_name or (reply["domain"] if reply else domain.detect(text))
    if found:
        engine, title, scale, questions = config.llm_provider(), reply["title"][:80], reply["scale"][:60], reply["questions"][:6]
    else:
        engine, found = "rules", _with_pack(_rules(text), name)
        match = re.search(r"\b\d[\d,]*\s+(?:\w+\s)?(farms|villages|schools|buses|cameras|PHCs|stands|wards|homes|users)\b", text)
        sentence = re.split(r"(?<=[.!?])\s", text.strip())[0].rstrip(".")
        if len(sentence) > 80:                   # cut a long title between words, not in the middle of one
            sentence = sentence[:80].rsplit(" ", 1)[0].rstrip(",;:") + "…"
        scale, title = match.group(0) if match else "", sentence
    budget = budget_of(found) or parse_budget(text)
    if engine == "rules":
        problem = {"posted_text": text, "budget_inr_3yr": budget, "scale": scale,
                   "cards": [{"type": "patent" if c["kind"] == "patent" else c["type"]} for c in found]}
        questions = clarifier.run(problem)
    return {"cards": found, "title": title, "domain": name, "scale": scale, "questions": questions,
            "budget_inr_3yr": int(budget) if budget else None, "engine": engine, "engine_note": note}
