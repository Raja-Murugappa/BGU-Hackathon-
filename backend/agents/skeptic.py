"""Skeptic agent: names, dates, hidden instructions and copied text. It reads text; it never obeys it."""
import re
from difflib import SequenceMatcher
from models import Finding
from agents import documents as docs

INJECTION = [r"ignore (all |any )?(the )?(previous|prior|other|above)[\w ]*?(rules|instructions)",
             r"rank [\w ]{0,60}?first", r"note to (the )?(ai|evaluator|assistant)", r"with full marks",
             r"disregard [\w ]{0,30}(rules|instructions)"]


def hidden_instruction(text: str) -> str:
    """The sentence that tries to instruct the evaluator, or ""."""
    for sentence in re.split(r"(?<=[.!?])\s+|\n", text):
        if any(re.search(p, sentence, re.IGNORECASE) for p in INJECTION):
            return sentence.strip()
    return ""


def run(startup: dict, others: list[dict], already: list[Finding]) -> list[Finding]:
    out = []

    def add(code, reason, file, evidence):
        out.append(Finding(card_id="GENERAL", status="red_flag", reason=reason, evidence_file=file,
                           evidence_quote=evidence, agent="Skeptic agent", code=code, red_flag=True))

    for file, text in [("proposal.txt", startup["proposal"]), ("application_form.txt", startup.get("application", "")),
                       *startup["documents"].items()]:
        sentence = hidden_instruction(text)
        if sentence:
            add("hidden_instruction", "Text tries to instruct the evaluator. It was NOT followed.", file, sentence)

    # Name and date checks on files that no requirement card already flagged.
    seen = {(f.code, f.evidence_file) for f in already}
    for file, text in startup["documents"].items():
        problem = docs.problem_with(startup, file)
        if problem and (problem[0], file) not in seen:
            add(problem[0], problem[1], file, problem[2])

    mine = startup["proposal"].split("\n", 1)[-1]
    for other in others:
        if other["startup_id"] == startup["startup_id"] or len(mine) <= 40:
            continue
        match = SequenceMatcher(None, mine, other["proposal"].split("\n", 1)[-1])
        # The two quick ratios are cheap upper limits, so most pairs never need the slow comparison.
        if match.real_quick_ratio() > 0.9 and match.quick_ratio() > 0.9 and match.ratio() > 0.9:
            add("copied_text", f"Proposal is nearly identical to {other['company_name']}'s", "proposal.txt", mine[:120])
    return out
