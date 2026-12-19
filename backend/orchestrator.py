"""Runs the agents in order for every startup, then scores and ranks them."""
import config
import scoring
from agents import collusion, intake, promise_vs_proof, record, spec_cost, patent, skeptic, report


def evaluate(problem: dict, cards: list[dict], startups: list[dict], use_llm: bool,
             include_promises: bool = False) -> dict:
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

        step("Intake agent", intake.run(startup, cards) + startup.get("extra_findings", []))
        step("Record agent", [f for f in record.run(startup) if f.card_id in by_id])
        step("Spec and cost agent", spec_cost.run(startup, problem, cards))
        step("Patent agent", patent.run(startup, problem, cards, use_llm))
        step("Skeptic agent", skeptic.run(startup, startups, findings) + collusion.run(startup, startups, problem))
        result = scoring.score(cards, findings)
        result.update(startup_id=sid, company_name=startup["company_name"],
                      label=startup.get("label", ""),
                      findings=[f.model_dump() for f in findings],
                      cost=spec_cost.cost_breakdown(startup, problem.get("budget_inr_3yr")),
                      documents=list(startup["documents"]), proposal=startup["proposal"])
        log.append({"agent": "Scoring", "startup_id": sid, "findings": len(findings),
                    "problems": len(result["gate_failures"]),
                    "message": f"Score {result['score']}" + (", fails a must-have gate" if result["rejected"] else "")})
        result["report"] = report.run(startup["company_name"], result, by_id, use_llm)
        log.append({"agent": "Report agent", "startup_id": sid, "findings": 1, "problems": 0, "message": "Reason written"})
        results.append(result)

    rank(results, problem)
    out = {"cards": cards, "results": results, "log": log, "as_of": str(config.AS_OF),
           "suggestion": suggest(results, cards, problem)}
    if include_promises:
        audits = promise_vs_proof.run_all(results, startups, use_llm=use_llm)
        out["promises"] = audits
        for sid, audit in audits.items():
            bad = sum(audit["counts"][k] for k in ("unproven", "unbudgeted", "contradicted"))
            log.append({"agent": "Promise vs. Proof", "startup_id": sid, "findings": audit["total"],
                        "problems": bad, "message": audit["summary"]})
    return out


# ---- Ranking: quality and cost based selection -------------------------------------------------------------------

GROUPS = {"recommended": "Recommended", "needs_check": "Needs a manual check", "integrity_hold": "Integrity hold",
          "not_eligible": "Not eligible"}


def settings(problem: dict) -> tuple[float, float]:
    """The problem's cost weight and quality bar, or the defaults."""
    weight = problem.get("cost_weight")
    bar = problem.get("quality_bar")
    return (config.COST_WEIGHT if weight is None else float(weight)), (config.QUALITY_BAR if bar is None else float(bar))


def final_score(quality: float, cost_score: float | None, cost_weight: float) -> float:
    """QCBS. Without any cost to compare, quality alone decides."""
    if cost_score is None:
        return round(quality, 1)
    return round((1 - cost_weight) * quality + cost_weight * cost_score, 1)


def group_of(result: dict) -> str:
    if result["rejected"]:
        return "not_eligible"
    if result["integrity_hold"]:
        return "integrity_hold"
    return "needs_check" if result["manual_checks"] else "recommended"


def rank(results: list[dict], problem: dict) -> list[dict]:
    """Adds cost_score, final, group and rank to every result and sorts them, in place.

    Order: eligible before not eligible; clean before integrity hold; then final score, then trust. A pending manual
    check no longer sends a strong startup below weaker ones: it is ranked by its score and marked "needs_check".
    Not eligible startups get no rank number, so a debarred company is never shown as "#2".
    """
    cost_weight, _ = settings(problem)
    costs = [r["cost"].get("tco_3yr") or 0 for r in results if not r["rejected"]]
    lowest = min((c for c in costs if c > 0), default=0)
    for r in results:
        tco = r["cost"].get("tco_3yr") or 0
        r["cost_score"] = (round(min(100 * lowest / tco, 100), 1) if tco > 0 else 0.0) if lowest else None
        r["final"] = final_score(r["quality"], r["cost_score"], cost_weight)
        r["group"] = group_of(r)
        r["group_label"] = GROUPS[r["group"]]
    results.sort(key=lambda r: (r["rejected"], r["integrity_hold"], -r["final"], -r["trust_score"]))
    position = 0
    for r in results:
        if r["rejected"]:
            r["rank"] = None
        else:
            position += 1
            r["rank"] = position
    return results


def stability(candidates: list[dict], cards: list[dict], cost_weight: float) -> dict:
    """Moves each requirement's weight up and down by STABILITY_CHANGE and checks whether the first startup changes.
    Same scoring code, run again. No AI."""
    from models import Finding
    found = {r["startup_id"]: [Finding(**f) for f in r["findings"]] for r in candidates}
    leader, changes, tried = candidates[0], [], 0
    for card in cards:
        if not card.get("weight") or scoring.is_budget(card):
            continue
        for factor, word in ((1 - config.STABILITY_CHANGE, "less"), (1 + config.STABILITY_CHANGE, "more")):
            tried += 1
            changed = [{**c, "weight": c["weight"] * factor} if c["id"] == card["id"] else c for c in cards]
            finals = [final_score(scoring.score(changed, found[r["startup_id"]])["quality"], r["cost_score"], cost_weight)
                      for r in candidates]
            best = candidates[finals.index(max(finals))]      # ties keep the current order
            if best is not leader:
                changes.append(f"If \"{card['text']}\" counted {round(config.STABILITY_CHANGE * 100)}% {word}, "
                               f"{best['company_name']} would come first")
    return {"stable": not changes, "variations": tried, "changes": changes}


def suggest(results: list[dict], cards: list[dict] | None = None, problem: dict | None = None) -> dict | None:
    """The top eligible startup not on integrity hold, how sure the suggestion is, and what the officer should watch."""
    cost_weight, bar = settings(problem or {})
    candidates = [r for r in results if not r["rejected"] and not r["integrity_hold"]]
    if not candidates:
        return None
    winner = candidates[0]
    name = winner["company_name"]
    watch = [f"{name}: {f['reason']}" for f in winner["red_flags"]]
    watch += [f"{name}: {c['reason']}" for c in winner["cells"].values() if c["status"] != "met"]
    watch += [f"{r['company_name']}: {r['red_flags'][0]['reason']}" for r in results if r is not winner and r["red_flags"]]
    watch += [f"{r['company_name']}: {f['reason']}" for r in results for f in r["findings"]
              if f["agent"] == "Collusion check" and f["status"] != "met"]

    runner = candidates[1] if len(candidates) > 1 else None
    gap = round(winner["final"] - runner["final"], 1) if runner else None
    fallback = next((r for r in candidates[1:] if not r["manual_checks"]), None) if winner["manual_checks"] else None
    on_hold = [{"startup_id": r["startup_id"], "company_name": r["company_name"], "final": r["final"],
                "reasons": [f["reason"] for f in r["integrity_flags"]]} for r in results if r["group"] == "integrity_hold"]
    notes = []
    if winner["quality"] < bar:
        notes.append(f"Weak candidate: quality {winner['quality']:g}% is below the {bar:g}% bar. "
                     "Consider asking for stronger proof or re-publishing the problem.")
    if gap is not None and gap < config.CLOSE_CALL_GAP:
        notes.append(f"Close call: {runner['company_name']} is only {gap:g} points behind. Read both evidence pages.")
    if winner["manual_checks"]:
        notes.append(f"Conditional: confirm {len(winner['manual_checks'])} item(s) before choosing {name}"
                     + (f"; if they fail, the next choice is {fallback['company_name']}." if fallback else "."))
    check = stability(candidates, cards or [], cost_weight) if cards and runner else \
        {"stable": True, "variations": 0, "changes": []}
    return {"startup_id": winner["startup_id"], "company_name": name, "score": winner["score"],
            "quality": winner["quality"], "cost_score": winner["cost_score"], "final": winner["final"],
            "cost_weight": cost_weight, "quality_bar": bar,
            "strength": "weak" if winner["quality"] < bar else "strong",
            "conditional": bool(winner["manual_checks"]), "confirm": winner["manual_checks"],
            "fallback": {"startup_id": fallback["startup_id"], "company_name": fallback["company_name"]} if fallback else None,
            "runner_up": {"startup_id": runner["startup_id"], "company_name": runner["company_name"],
                          "final": runner["final"]} if runner else None,
            "gap": gap, "close_call": gap is not None and gap < config.CLOSE_CALL_GAP,
            "stability": check, "on_hold": on_hold, "notes": notes,
            "reason": winner["report"], "watch_out": watch}
