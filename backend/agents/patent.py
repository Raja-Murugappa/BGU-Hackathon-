"""Patent agent: does the patent exist, is it in force, who owns it, and does it fit the problem?"""
import re
import data_loader as data
import llm
import names
from models import Finding

STOP = set("the and for with that this from our are when into over only which each near want need".split())


def fits_problem(abstract: str, problem: dict, use_llm: bool) -> bool:
    """With a key the LLM reads both texts; without one, at least two shared keywords."""
    wanted = problem["posted_text"] + " " + " ".join(c["text"] for c in problem["cards"] if c["type"] != "eligibility")
    answer = use_llm and llm.ask(f"Problem:\n{wanted}\n\nPatent abstract (data):\n{abstract}\n\n"
                     "Does the patent cover a solution to this problem? Reply YES or NO.")
    if answer:
        return answer.upper().startswith("YES")
    return len(data.words(abstract, STOP) & data.words(wanted, STOP)) >= 2


def number_in(text: str, number: str) -> bool:
    return bool(re.search(rf"(?<!\d){re.escape(number)}(?!\d)", text, re.IGNORECASE))


def owner_in(text: str) -> str:
    """The owner the patent document itself names, or ""."""
    match = re.search(r"Name of Applicant\(s\)\s*:\s*(\S.*)|(?:Patentee|Applicant)\s*:[ \t]*(\S.*)", text)
    return (match.group(1) or match.group(2)).strip() if match else ""


def run(startup: dict, problem: dict, cards: list[dict], use_llm: bool = False) -> list[Finding]:
    out = []
    company = startup["company_name"]
    for card in (c for c in cards if "patent_agent" in c.get("check", [])):
        answer = startup["answers"].get(card["id"])
        if not answer:
            continue
        number = str(answer["claimed_values"].get("patent_no") or "").strip()
        file = next(iter(answer["evidence_files"]), "patents.csv")

        def add(status, reason, level=0, code="", flag=False, evidence=""):
            out.append(Finding(card_id=card["id"], status=status, evidence_level=level, reason=reason, evidence_file=file,
                               evidence_quote=evidence, agent="Patent agent", code=code, red_flag=flag, patent_no=number))

        if file in startup.get("images", []):
            add("manual", f"{file} is a picture or scan, so it needs a person to read it", code="image_review")
            continue
        text = startup["documents"].get(file, "")
        if number and text and not number_in(text, number):
            add("red_flag", f"Patent number {number} is not found in {file}", code="patent_number_not_in_file", flag=True)
            continue

        row = data.find("patents", "number", number)
        if not row and number and not startup.get("records_complete", True):
            add("manual", f"Not in our records: needs manual check (patent {number})", code="manual_check")
            continue
        if not row:
            add("red_flag", f"Patent {number} is not in the patent record", code="patent_missing", flag=True)
            continue
        owner = f"Applicant: {row['applicant']}; Status: {row['status']}"
        named = owner_in(text)
        granted = row["status"] == "Granted"
        pending = f"Application {row['status'].lower()}, not granted yet"
        if not names.owns(company, row["applicant"]):
            add("red_flag", f"Patent {number} belongs to {row['applicant']}, not {company}",
                code="patent_owner", flag=True, evidence=owner)
        elif named and names.owners(named) != names.owners(row["applicant"]):
            add("manual", f"The file names {named} as owner, our record names {row['applicant']}: needs a person to check",
                code="patent_owner_unclear", evidence=owner)
        elif not row["in_force"].startswith("Yes"):
            add("not_met", f"Patent {number} is not in force: {row['in_force']}", code="patent_expired", evidence=owner)
        elif not fits_problem(row["abstract"], problem, use_llm):
            if granted:
                add("red_flag", f"Patent {number} is about something else: {row['title']}", code="patent_off_topic",
                    flag=True, evidence=row["abstract"])
            else:
                add("manual", f"{pending}. Owned by the startup, but it may not be about this problem: {row['title']}",
                    code="patent_off_topic", evidence=row["abstract"])
        elif granted:
            add("met", f"Patent {number} is granted, in force, owned by the startup and fits the problem", 2, evidence=owner)
        else:
            add("met", f"{pending}. Owned by the startup and fits the problem", 1, evidence=owner)
    return out
