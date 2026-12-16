"""Report agent: a 2-line reason per startup, written ONLY from verified findings."""
import llm


def facts(result: dict, cards: dict) -> str:
    strong = [cards[i]["text"] for i, c in result["cells"].items()
              if c["status"] == "met" and c["evidence_level"] >= 2 and cards[i]["type"] != "eligibility"]
    if result["rejected"]:
        first = (f"Rejected: fails {', '.join(g['card_id'] for g in result['gate_failures'])}. "
                 f"{result['gate_failures'][0]['reason'].split(' | ')[0]}")
    else:
        first = (f"Meets all must-have cards; {result['verified_claims']} of {result['claims']} claims verified"
                 + (f", including: {'; '.join(t.rstrip('. ') for t in strong[:2])}." if strong else "."))
    flags = result["red_flags"]
    return f"{first}\n" + (f"Watch out: {flags[0]['reason']}" if flags else "No red flags found.")


def run(name: str, result: dict, cards: dict, use_llm: bool = False) -> str:
    verified = facts(result, cards)
    return (use_llm and llm.ask("Write a 2-line plain summary of this startup for an officer, using only these verified facts. "
                   f"Add nothing.\nStartup: {name}\n{verified}")) or verified
