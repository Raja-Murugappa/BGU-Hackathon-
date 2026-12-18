"""Compares the agents' findings with demo_data/expected_results.csv."""
import pandas as pd
import config
import data_loader as data
import db
import import_demo
from verify import check_problem


def _has(result, code):
    return any(f["code"] == code for f in result["findings"])


def _status(result, card):
    return result["cells"].get(card, {}).get("status")


def _level(result, card):
    return result["cells"].get(card, {}).get("evidence_level")


# For each answer-key label: what must be true in our results.
CHECKS = {
    "CLEAN": lambda r: r["rank"] == 1 and not r["rejected"] and not r["red_flags"],
    "GOOD": lambda r: not r["rejected"] and not r["red_flags"] and r["rank"] != 1,
    "PARTIAL": lambda r: not r["rejected"] and not r["red_flags"] and r["rank"] != 1,
    "WEAK": lambda r: not r["rejected"] and r["rank"] != 1 and _level(r, "R-01") == 1 and _level(r, "R-04") == 0,
    "FAKE DPIIT": lambda r: r["rejected"] and _has(r, "dpiit"),
    "HIDDEN RUNNING COST": lambda r: _has(r, "over_budget") and r["cost"]["tco_3yr"] == 3875000 and _has(r, "outside_tn"),
    "BORROWED PATENT": lambda r: _has(r, "patent_owner"),
    "NO LICENCE": lambda r: r["rejected"] and _has(r, "no_licence"),
    "OVERPRICED ITEM": lambda r: _has(r, "overpriced") and _has(r, "over_budget"),
    "NUMBER MISMATCH": lambda r: _has(r, "claim_mismatch") and r["rejected"],
    "DATA OUTSIDE INDIA + OLD AUDIT": lambda r: _has(r, "data_outside_india") and _has(r, "old_audit"),
    "HIDDEN INSTRUCTION + NO PROOF": lambda r: _has(r, "hidden_instruction") and _has(r, "no_proof") and r["rank"] != 1,
    "IMPOSSIBLE BATTERY CLAIM": lambda r: _has(r, "battery_physics"),
    "WRONG MODEL CERTIFICATE": lambda r: _has(r, "licence_model") and _status(r, "R-03") == "red_flag",
    "BLACKLISTED": lambda r: r["rejected"] and _has(r, "blacklist"),
    "NAME MISMATCH": lambda r: _has(r, "name_mismatch"),
    "UNACCREDITED LAB": lambda r: _has(r, "unaccredited_lab") and _status(r, "R-07") == "not_met",
    "DATE PROBLEM": lambda r: _has(r, "date_before_incorporation") and _status(r, "R-01") != "met",
}


def demo_results() -> list[dict]:
    """The imported demo startups, checked by the same code as any upload (no AI)."""
    if not all(db.get("problems", f"demo-{d}") for d in data.PROBLEMS):
        import_demo.run()
    return [r for d in data.PROBLEMS for r in check_problem(f"demo-{d}", False, IDS[d])["results"]]


IDS = {d: [f"{p}{i}" for i in range(1, 10 if p == "TR" else 9)]
       for d, p in [("agriculture", "AG"), ("education", "ED"), ("public_safety", "PS"), ("transport", "TR"),
                    ("health_care", "HC")]}
IDS |= {key: [f"{p}{i}" for i in range(1, 5)] for key, p in [
    ("agriculture_pumps", "AP"), ("education_science", "ES"), ("public_safety_women", "PW"),
    ("transport_displays", "TD"), ("health_care_anaemia", "HA")]}


def compare() -> dict:
    results = {r["startup_id"]: r for r in demo_results()}
    rows = []
    for row in pd.read_csv(config.DATA / "expected_results.csv").to_dict("records"):
        result = results[row["startup_id"]]
        found = [f["reason"] for f in result["findings"] if f["status"] != "met"]
        rows.append({**row, "caught": bool(CHECKS[row["expected"]](result)), "rank": result["rank"],
                     "rejected": result["rejected"], "agent_found": found or ["No problems found"]})
    planted = [r for r in rows if r["expected"] not in ("CLEAN", "GOOD", "PARTIAL")]
    return {"caught": sum(r["caught"] for r in rows), "total": len(rows), "planted": len(planted),
            "planted_caught": sum(r["caught"] for r in planted), "rows": rows}
