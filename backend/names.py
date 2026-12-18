"""One way to compare owner and company names."""
import re


def clean(name: str) -> str:
    """Lowercase, no punctuation, "Pvt" = "Private", "Ltd" = "Limited"."""
    text = re.sub(r"[.']", "", str(name).lower())
    words = re.sub(r"[^a-z0-9]+", " ", text).split()
    return " ".join({"pvt": "private", "ltd": "limited"}.get(w, w) for w in words)


def same(a: str, b: str) -> bool:
    return clean(a) == clean(b)


def owners(text: str) -> set[str]:
    """Several owners, in any order: "A, B" or "1.A 2.B"."""
    parts = re.split(r"[,;]|(?:^|(?<=\s))\d+\s*\.", str(text))
    return {clean(p) for p in parts if clean(p)}


def owns(claimant: str, applicants: str) -> bool:
    return same(claimant, applicants) or clean(claimant) in owners(applicants)
