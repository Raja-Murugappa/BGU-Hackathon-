r"""Problem posting as a LangGraph graph. Same result as agents.requirement.analyse().

    START --> draft --(AI gave usable cards)--> accept --> finalize --> END
                   \--(no key / AI failed)----> rules  --/

draft asks the AI (Groq or Claude) for cards; code then checks every card it returns.
rules uses the built-in text patterns and the domain pack. finalize adds the budget and,
for the rules path, the clarifier's questions.
"""
import re
from typing import TypedDict
from langgraph.graph import END, START, StateGraph
import config
import llm
from agents import clarifier, domain
from agents.requirement import PROMPT, SCHEMA, _from_claude, _rules, _with_pack, parse_budget
from cards import budget_of


class PostingState(TypedDict, total=False):
    text: str
    domain_name: str
    reply: dict | None           # the AI's raw answer, or None
    engine_note: str             # why the AI was not used, for the screen
    cards: list[dict]
    engine: str                  # "groq", "claude" or "rules"
    title: str
    domain: str
    scale: str
    questions: list[str]
    output: dict


def draft(s: PostingState) -> dict:
    reply, note = llm.structured(PROMPT % s["text"], SCHEMA)
    return {"reply": reply, "engine_note": note,
            "cards": _from_claude(reply["requirements"], s["text"]) if reply else []}


def route(s: PostingState) -> str:
    return "accept" if s["cards"] else "rules"


def accept(s: PostingState) -> dict:
    reply = s["reply"]
    return {"engine": config.llm_provider(), "domain": s["domain_name"] or reply["domain"],
            "title": reply["title"][:80], "scale": reply["scale"][:60], "questions": reply["questions"][:6]}


def rules(s: PostingState) -> dict:
    text, reply = s["text"], s.get("reply")
    name = s["domain_name"] or (reply["domain"] if reply else domain.detect(text))
    match = re.search(r"\b\d[\d,]*\s+(?:\w+\s)?(farms|villages|schools|buses|cameras|PHCs|stands|wards|homes|users)\b", text)
    sentence = re.split(r"(?<=[.!?])\s", text.strip())[0].rstrip(".")
    if len(sentence) > 80:                   # cut a long title between words, not in the middle of one
        sentence = sentence[:80].rsplit(" ", 1)[0].rstrip(",;:") + "…"
    return {"engine": "rules", "domain": name, "cards": _with_pack(_rules(text), name),
            "title": sentence, "scale": match.group(0) if match else ""}


def finalize(s: PostingState) -> dict:
    found = s["cards"]
    budget = budget_of(found) or parse_budget(s["text"])
    questions = s.get("questions", [])
    if s["engine"] == "rules":
        problem = {"posted_text": s["text"], "budget_inr_3yr": budget, "scale": s["scale"],
                   "cards": [{"type": "patent" if c["kind"] == "patent" else c["type"]} for c in found]}
        questions = clarifier.run(problem)
    return {"output": {"cards": found, "title": s["title"], "domain": s["domain"], "scale": s["scale"],
                       "questions": questions, "budget_inr_3yr": int(budget) if budget else None,
                       "engine": s["engine"], "engine_note": s["engine_note"]}}


def build_graph():
    g = StateGraph(PostingState)
    g.add_node("draft", draft)
    g.add_node("accept", accept)
    g.add_node("rules", rules)
    g.add_node("finalize", finalize)
    g.add_edge(START, "draft")
    g.add_conditional_edges("draft", route, ["accept", "rules"])
    g.add_edge("accept", "finalize")
    g.add_edge("rules", "finalize")
    g.add_edge("finalize", END)
    return g.compile()


GRAPH = build_graph()


def analyse(text: str, domain_name: str = "") -> dict:
    """Drop-in for agents.requirement.analyse()."""
    return GRAPH.invoke({"text": text, "domain_name": domain_name})["output"]
