"""Scoring is plain code. No AI here."""
import config

WORST = {"red_flag": 4, "not_met": 3, "unanswered": 2, "manual": 1, "met": 0}


def cell(findings: list) -> dict:
    """Merge all findings about one card: the worst status wins."""
    worst = max(findings, key=lambda f: WORST[f.status])
    return {"status": worst.status, "evidence_level": worst.evidence_level,
            "reason": " | ".join(f.reason for f in findings), "evidence_file": worst.evidence_file,
            "evidence_quote": worst.evidence_quote, "findings": [f.model_dump() for f in findings]}


def score(cards: list[dict], findings: list) -> dict:
    cells, points, maximum, gates, claims, verified = {}, 0.0, 0.0, [], 0, 0
    for card in cards:
        mine = [f for f in findings if f.card_id == card["id"]]
        if not mine:
            continue
        result = cells[card["id"]] = cell(mine)
        met = result["status"] == "met"
        maximum += card.get("weight") or 0
        if met:
            points += (card.get("weight") or 0) * config.EVIDENCE_SHARE[result["evidence_level"]]
        # Must cards are gates: not met, or met with no proof at all, rejects the startup.
        if card["priority"] == "must" and result["status"] != "manual" and (not met or result["evidence_level"] == 0):
            gates.append({"card_id": card["id"], "requirement": card["text"], "reason": result["reason"]})
        if result["status"] != "unanswered":
            claims += 1
            verified += met and result["evidence_level"] >= 2
    flags = {(f.code, f.card_id, f.evidence_file, f.reason) for f in findings if f.red_flag and not f.mismatch}
    mismatches = {(f.card_id, f.reason) for f in findings if f.mismatch}
    total = points - config.RED_FLAG_PENALTY * len(flags) - config.MISMATCH_PENALTY * len(mismatches)
    return {"cells": cells, "score": round(max(total, 0), 1), "points": round(points, 1), "max_points": round(maximum, 1),
            "trust_score": round(verified / claims, 2) if claims else 0.0, "verified_claims": verified, "claims": claims,
            "gate_failures": gates, "rejected": bool(gates),
            "red_flags": [f.model_dump() for f in findings if f.red_flag],
            "manual_checks": list(dict.fromkeys(f.reason for f in findings if f.status == "manual"))}
