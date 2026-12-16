"""Runs the agents in order for every startup, then scores and ranks them."""
from functools import lru_cache
import config
import data_loader as data
import scoring
from agents import intake, record, spec_cost, patent, skeptic, report


def evaluate(problem: dict, cards: list[dict], startups: list[dict], use_llm: bool) -> dict:
    """problem has posted_text, budget_inr_3yr and cards; use_llm allows Claude for wording and patent fit."""
    by_id = {c["id"]: c for c in cards}
    log, results = [], []

    for startup in startups:
        sid = startup["startup_id"]
        findings = []

        def step(agent, new):
            findings.extend(new)
            bad = [f for f in new if f.status != "met"]
            log.append({"agent": agent, "startup_id": sid, "findings": len(new), "problems": len(bad),
                        "message": bad[0].reason if bad else (f"{len(new)} checks passed" if new else "Nothing to flag")})

        step("Intake agent", intake.run(startup, cards))
        step("Record agent", [f for f in record.run(startup) if f.card_id in by_id])
        step("Spec and cost agent", spec_cost.run(startup, problem, cards))
        step("Patent agent", patent.run(startup, problem, cards, use_llm))
        step("Skeptic agent", skeptic.run(startup, startups, findings))
        result = scoring.score(cards, findings)
        result.update(startup_id=sid, company_name=startup["company_name"],
                      findings=[f.model_dump() for f in findings],
                      cost=spec_cost.cost_breakdown(startup, problem.get("budget_inr_3yr")),
                      documents=list(startup["documents"]), proposal=startup["proposal"])
        log.append({"agent": "Scoring", "startup_id": sid, "findings": len(findings),
                    "problems": len(result["gate_failures"]),
                    "message": f"Score {result['score']}" + (", fails a must-have gate" if result["rejected"] else "")})
        result["report"] = report.run(startup["company_name"], result, by_id, use_llm)
        log.append({"agent": "Report agent", "startup_id": sid, "findings": 1, "problems": 0, "message": "Reason written"})
        results.append(result)

    # Startups that pass every gate come first; then by score, then trust.
    results.sort(key=lambda r: (r["rejected"], -r["score"], -r["trust_score"]))
    for rank, result in enumerate(results, 1):
        result["rank"] = rank
    return {"cards": cards, "results": results, "log": log, "as_of": str(config.AS_OF), "suggestion": suggest(results)}


@lru_cache(maxsize=8)
def run_problem(domain: str) -> dict:
    """One sample problem with its sample startups (used by the answer key and tests). No LLM."""
    problem = data.load_problem(domain)
    startups = [data.load_startup(i) for i in data.startup_ids(problem["problem_id"])]
    return evaluate(problem, problem["cards"], startups, use_llm=False)


def suggest(results: list[dict]) -> dict | None:
    """The top startup that passes every gate, plus things the officer should watch."""
    winner = next((r for r in results if not r["rejected"]), None)
    if not winner:
        return None
    watch = [f"{winner['company_name']}: {f['reason']}" for f in winner["red_flags"]]
    weak = [i for i, c in winner["cells"].items() if c["status"] != "met"]
    if weak:
        watch.append(f"{winner['company_name']} does not fully meet: {', '.join(weak)}")
    watch += [f"{r['company_name']}: {r['red_flags'][0]['reason']}" for r in results if r is not winner and r["red_flags"]]
    return {"startup_id": winner["startup_id"], "company_name": winner["company_name"], "score": winner["score"],
            "reason": winner["report"], "watch_out": watch}
