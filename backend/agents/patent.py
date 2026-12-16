"""Patent agent: does the patent exist, is it in force, who owns it, and does it fit the problem?"""
import data_loader as data
import llm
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


def run(startup: dict, problem: dict, cards: list[dict], use_llm: bool = False) -> list[Finding]:
    out = []
    for card in (c for c in cards if "patent_agent" in c.get("check", [])):
        answer = startup["answers"].get(card["id"])
        if not answer:
            continue
        number = answer["claimed_values"].get("patent_no")
        row = data.find("patents", "number", number)
        file = next(iter(answer["evidence_files"]), "patents.csv")

        def add(status, reason, level=0, code="", flag=False, evidence=""):
            out.append(Finding(card_id=card["id"], status=status, evidence_level=level, reason=reason,
                               evidence_file=file, evidence_quote=evidence, agent="Patent agent", code=code, red_flag=flag))

        if not row and number and not startup.get("records_complete", True):
            add("manual", f"Not in our records: needs manual check (patent {number})", code="manual_check")
            continue
        if not row:
            add("red_flag", f"Patent {number} is not in the patent record", code="patent_missing", flag=True)
            continue
        owner = f"Applicant: {row['applicant']}; Status: {row['status']}"
        if row["applicant"] != startup["company_name"]:
            add("red_flag", f"Patent {number} belongs to {row['applicant']}, not {startup['company_name']}",
                code="patent_owner", flag=True, evidence=owner)
        elif not row["in_force"].startswith("Yes"):
            add("not_met", f"Patent {number} is not in force: {row['in_force']}", code="patent_expired", evidence=owner)
        elif not fits_problem(row["abstract"], problem, use_llm):
            add("red_flag", f"Patent {number} is about something else: {row['title']}", code="patent_off_topic",
                flag=True, evidence=row["abstract"])
        else:
            level = 2 if row["status"] in ("Granted", "Published") else 1
            add("met", f"Patent {number} is {row['status'].lower()}, in force, owned by the startup and fits the problem",
                level, evidence=owner)
    return out
