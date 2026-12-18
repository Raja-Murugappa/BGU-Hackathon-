"""Scoring is plain code. No AI here."""
import config

WORST = {"red_flag": 4, "not_met": 3, "unanswered": 2, "manual": 1, "met": 0}


def cell(findings: list) -> dict:
    """Merge all findings about one card: the worst status wins."""
    worst = max(findings, key=lambda f: WORST[f.status])
    return {"status": worst.status, "evidence_level": worst.evidence_level,
            "reason": " | ".join(f.reason for f in findings), "evidence_file": worst.evidence_file,
            "evidence_quote": worst.evidence_quote, "findings": [f.model_dump() for f in findings]}


def is_budget(card: dict) -> bool:
    return card.get("type") == "budget" or card.get("kind") == "budget"


def score(cards: list[dict], findings: list) -> dict:
    """Quality of one startup: met requirements x strength of proof, minus warnings.

    The budget card is a gate only. Its points are left out, because cost is ranked separately (see orchestrator.rank).
    """
    cells, points, maximum, gates, claims, verified = {}, 0.0, 0.0, [], 0, 0
    trust_weight, trust_verified = 0.0, 0.0
    for card in cards:
        mine = [f for f in findings if f.card_id == card["id"]]
        if not mine:
            continue
        result = cells[card["id"]] = cell(mine)
        met = result["status"] == "met"
        weight = 0 if is_budget(card) else (card.get("weight") or 0)
        maximum += weight
        if met:
            points += weight * config.EVIDENCE_SHARE[result["evidence_level"]]
        # Must cards are gates: not met, or met with no proof at all, rejects the startup.
        if card["priority"] == "must" and result["status"] != "manual" and (not met or result["evidence_level"] == 0):
            gates.append({"card_id": card["id"], "requirement": card["text"], "reason": result["reason"]})
        if result["status"] != "unanswered":
            claims += 1
            verified += met and result["evidence_level"] >= 2
            trust_weight += weight
            trust_verified += weight if met and result["evidence_level"] >= 2 else 0

    # One penalty per issue, however many files or requirements show it: a lab report issued to another company and
    # used as proof for three requirements is one issue. A claim contradicted by its proof is counted per requirement.
    flags = {(f.code, f.reason) for f in findings if f.red_flag and not f.mismatch}
    mismatches = {(f.code, f.card_id) for f in findings if f.mismatch}
    penalty = min(config.RED_FLAG_PENALTY * len(flags) + config.MISMATCH_PENALTY * len(mismatches), config.PENALTY_CAP)
    total = max(points - penalty, 0)

    integrity = [f.model_dump() for f in findings if f.code in config.INTEGRITY_CODES and f.status != "met"]
    trust = (trust_verified / trust_weight if trust_weight else 0.0) - config.TRUST_FLAG_COST * len(flags | mismatches)
    return {"cells": cells, "score": round(total, 1), "points": round(points, 1), "max_points": round(maximum, 1),
            "penalty": round(penalty, 1), "quality": round(100 * total / maximum, 1) if maximum else 0.0,
            "trust_score": round(max(trust, 0.0), 2), "verified_claims": verified, "claims": claims,
            "gate_failures": gates, "rejected": bool(gates),
            "integrity_flags": list({f["reason"]: f for f in integrity}.values()), "integrity_hold": bool(integrity),
            "red_flags": [f.model_dump() for f in findings if f.red_flag],
            "manual_checks": list(dict.fromkeys(f.reason for f in findings if f.status == "manual"))}
