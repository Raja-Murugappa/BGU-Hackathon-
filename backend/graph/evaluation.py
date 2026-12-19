"""The evaluation workflow as a LangGraph graph. Same agents, same scoring, same output as orchestrator.evaluate().

    START --Send (one per startup)--> startup subgraph --> rank --> END

    startup subgraph:
        START --> intake, record, spec_cost, patent   (in parallel)
              --> skeptic --> score --> report --> END

Every check is still plain Python in agents/ and scoring.py. The graph only decides what runs when.
"""
import operator
from typing import Annotated, TypedDict
from langgraph.graph import END, START, StateGraph
from langgraph.types import Send
import config
import scoring
from agents import collusion, intake, patent, promise_vs_proof, record, report, skeptic, spec_cost
from models import Finding
from orchestrator import rank as rank_results, suggest

CHECKERS = ("intake", "record", "spec_cost", "patent")          # run side by side; skeptic waits for all four
NAMES = {"intake": "Intake agent", "record": "Record agent", "spec_cost": "Spec and cost agent",
         "patent": "Patent agent", "skeptic": "Skeptic agent"}


class StartupState(TypedDict, total=False):
    """One startup's run. Each checker writes its own key, so parallel branches never overwrite each other."""
    index: int                   # position in the submitted list, so ties rank as before
    problem: dict
    cards: list[dict]
    startup: dict
    startups: list[dict]         # every applicant, for the copied-proposal check
    use_llm: bool
    intake: list[Finding]
    record: list[Finding]
    spec_cost: list[Finding]
    patent: list[Finding]
    skeptic: list[Finding]
    result: dict
    results: Annotated[list[dict], operator.add]


class StartupOutput(TypedDict):
    results: Annotated[list[dict], operator.add]


class EvalState(TypedDict, total=False):
    problem: dict
    cards: list[dict]
    startups: list[dict]
    use_llm: bool
    include_promises: bool
    results: Annotated[list[dict], operator.add]
    output: dict


# ---- startup subgraph ---------------------------------------------------------------------------------------------

def run_intake(s: StartupState) -> dict:
    return {"intake": intake.run(s["startup"], s["cards"]) + s["startup"].get("extra_findings", [])}


def run_record(s: StartupState) -> dict:
    ids = {c["id"] for c in s["cards"]}
    return {"record": [f for f in record.run(s["startup"]) if f.card_id in ids]}


def run_spec_cost(s: StartupState) -> dict:
    return {"spec_cost": spec_cost.run(s["startup"], s["problem"], s["cards"])}


def run_patent(s: StartupState) -> dict:
    return {"patent": patent.run(s["startup"], s["problem"], s["cards"], s["use_llm"])}


def earlier(s: StartupState) -> list[Finding]:
    """The checkers' findings in the fixed order the scoring and the evidence page expect."""
    return [f for key in CHECKERS for f in s.get(key, [])]


def run_skeptic(s: StartupState) -> dict:
    return {"skeptic": skeptic.run(s["startup"], s["startups"], earlier(s))
            + collusion.run(s["startup"], s["startups"], s["problem"])}


def run_score(s: StartupState) -> dict:
    startup, problem = s["startup"], s["problem"]
    findings = earlier(s) + s["skeptic"]
    result = scoring.score(s["cards"], findings)
    result.update(startup_id=startup["startup_id"], company_name=startup["company_name"],
                  label=startup.get("label", ""),
                  findings=[f.model_dump() for f in findings],
                  cost=spec_cost.cost_breakdown(startup, problem.get("budget_inr_3yr")),
                  documents=list(startup["documents"]), proposal=startup["proposal"])
    return {"result": result}


def log_line(agent: str, sid: str, new: list[Finding]) -> dict:
    bad = [f for f in new if f.status != "met"]
    return {"agent": agent, "startup_id": sid, "findings": len(new), "problems": len(bad),
            "message": bad[0].reason if bad else (f"{len(new)} checks passed" if new else "Nothing to flag")}


def run_report(s: StartupState) -> dict:
    result, sid = dict(s["result"]), s["startup"]["startup_id"]
    by_id = {c["id"]: c for c in s["cards"]}
    result["report"] = report.run(s["startup"]["company_name"], result, by_id, s["use_llm"])
    log = [log_line(NAMES[key], sid, s.get(key, [])) for key in (*CHECKERS, "skeptic")]
    log.append({"agent": "Scoring", "startup_id": sid, "findings": len(result["findings"]),
                "problems": len(result["gate_failures"]),
                "message": f"Score {result['score']}" + (", fails a must-have gate" if result["rejected"] else "")})
    log.append({"agent": "Report agent", "startup_id": sid, "findings": 1, "problems": 0, "message": "Reason written"})
    return {"results": [{**result, "_index": s["index"], "_log": log}]}


def build_startup_graph():
    g = StateGraph(StartupState, output_schema=StartupOutput)
    for key, fn in (("intake", run_intake), ("record", run_record), ("spec_cost", run_spec_cost),
                    ("patent", run_patent), ("skeptic", run_skeptic), ("score", run_score), ("report", run_report)):
        g.add_node(key, fn)
    for key in CHECKERS:
        g.add_edge(START, key)
    g.add_edge(list(CHECKERS), "skeptic")
    g.add_edge("skeptic", "score")
    g.add_edge("score", "report")
    g.add_edge("report", END)
    return g.compile()


# ---- main graph ---------------------------------------------------------------------------------------------------

def fan_out(s: EvalState):
    """One Send per startup: LangGraph runs them in parallel, up to max_concurrency at a time."""
    if not s["startups"]:
        return "rank"
    shared = {"problem": s["problem"], "cards": s["cards"], "startups": s["startups"], "use_llm": s["use_llm"]}
    return [Send("startup", {**shared, "startup": st, "index": i}) for i, st in enumerate(s["startups"])]


def rank(s: EvalState) -> dict:
    # Branches finish in any order: put them back in submitted order, then sort (a stable sort keeps ties as before).
    results = sorted(s.get("results", []), key=lambda r: r["_index"])
    log = [line for r in results for line in r["_log"]]
    results = [{k: v for k, v in r.items() if k not in ("_index", "_log")} for r in results]
    rank_results(results, s["problem"])                    # the same ranking code as orchestrator.evaluate()
    return {"output": {"cards": s["cards"], "results": results, "log": log, "as_of": str(config.AS_OF),
                       "suggestion": suggest(results, s["cards"], s["problem"])}}


def route_promises(s: EvalState) -> str:
    return "promises" if s.get("include_promises") else END


def run_promises(s: EvalState) -> dict:
    output = dict(s["output"])
    audits = promise_vs_proof.run_all(output["results"], s["startups"], use_llm=s["use_llm"])
    output["promises"] = audits
    if audits:
        log = list(output["log"])
        for sid, audit in audits.items():
            bad = sum(audit["counts"][k] for k in ("unproven", "unbudgeted", "contradicted"))
            log.append({"agent": "Promise vs. Proof", "startup_id": sid, "findings": audit["total"],
                        "problems": bad, "message": audit["summary"]})
        output["log"] = log
    return {"output": output}


def build_graph():
    g = StateGraph(EvalState)
    g.add_node("startup", build_startup_graph())
    g.add_node("rank", rank)
    g.add_node("promises", run_promises)
    g.add_conditional_edges(START, fan_out, ["startup", "rank"])
    g.add_edge("startup", "rank")
    g.add_conditional_edges("rank", route_promises, ["promises", END])
    g.add_edge("promises", END)
    return g.compile()


GRAPH = build_graph()


def evaluate(problem: dict, cards: list[dict], startups: list[dict], use_llm: bool,
             include_promises: bool = False) -> dict:
    """Drop-in for orchestrator.evaluate()."""
    state = GRAPH.invoke({"problem": problem, "cards": cards, "startups": startups,
                          "use_llm": use_llm, "include_promises": include_promises},
                         {"max_concurrency": config.GRAPH_CONCURRENCY})
    return state["output"]
