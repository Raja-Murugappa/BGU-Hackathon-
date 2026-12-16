"""Domain agent: finds the domain of a problem and adds the rules officers often forget."""
import re
import cards as card_tools
import data_loader as data

KEYWORDS = {
    "agriculture": r"farm|irrigat|crop|soil|harvest|agricultur",
    "education": r"school|student|child|classes|teach|learn|reading",
    "public_safety": r"police|cctv|camera|crowd|abandoned|safety|bus stand|surveillance",
    "transport": r"\bbuses\b|\bgps\b|vehicle|fleet|panic|tracking|transport",
    "health_care": r"health|\btb\b|x-ray|patient|hospital|phc|doctor|clinic",
}
LABELS = {"agriculture": "Agriculture", "education": "Education", "public_safety": "Public safety",
          "transport": "Transport", "health_care": "Health care", "other": "Other"}


def detect(text: str) -> str:
    scores = {d: len(re.findall(p, text, re.IGNORECASE)) for d, p in KEYWORDS.items()}
    best = max(scores, key=scores.get)
    return best if scores[best] else "other"


def pack(domain: str) -> list[dict]:
    """Hidden-rule cards for a domain (editor format)."""
    if domain not in KEYWORDS:
        return []
    return [card_tools.from_problem_card(c) for c in data.load_problem(domain)["cards"]
            if c["source"] == "domain_pack" and c["type"] != "eligibility"]
