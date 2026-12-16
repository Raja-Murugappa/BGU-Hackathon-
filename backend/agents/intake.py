"""Intake agent: links each answer to its card and marks the unanswered ones."""
from models import Finding


def run(startup: dict, cards: list[dict]) -> list[Finding]:
    # Eligibility is checked from registries and the budget from the cost sheet, so neither needs an answer.
    return [Finding(card_id=c["id"], status="unanswered", agent="Intake agent", code="unanswered",
                    reason="The startup did not answer this card")
            for c in cards if c["type"] not in ("eligibility", "budget") and c["id"] not in startup["answers"]]
