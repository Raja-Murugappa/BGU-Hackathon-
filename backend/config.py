"""All settings in one place, so a department can change them without touching the agents."""
import os
from datetime import date
from pathlib import Path
from dotenv import dotenv_values, load_dotenv

BACKEND = Path(__file__).resolve().parent
ROOT = BACKEND.parent
load_dotenv(BACKEND / ".env")

DATA = ROOT / "demo_data"          # read only
APP_DATA = ROOT / "app_data"       # everything the app writes

# "Today" for expiry and age checks. Fixed so the demo gives the same result every time.
AS_OF = date.fromisoformat(os.getenv("AS_OF_DATE") or "2026-12-16")

LLM_DISABLED = False          # tests set this to True
# The sample officer and the sample company logins. Set SAMPLE_LOGINS=0 in backend/.env before anyone real uses the site.
SAMPLE_LOGINS = os.getenv("SAMPLE_LOGINS", "1") != "0"

# ---- Workflow ----
# USE_LANGGRAPH=0 in .env goes back to the old step-by-step orchestrator (orchestrator.py). Both give the same results.
USE_LANGGRAPH = os.getenv("USE_LANGGRAPH", "1").strip() != "0"
# How many graph steps may run at the same time. Lower it if the AI service hits its per-minute limit.
GRAPH_CONCURRENCY = int(os.getenv("GRAPH_CONCURRENCY") or 4)
# USE_INVESTIGATOR=1 lets an AI agent look into manual checks and weak proof after the checks run (needs an AI key).
# It only writes notes for the officer; scores and ranks never change.
USE_INVESTIGATOR = os.getenv("USE_INVESTIGATOR", "0").strip() == "1"


def llm_key() -> str:
    """Read on every call, so a key added to .env works without a restart."""
    if LLM_DISABLED:
        return ""
    return (dotenv_values(BACKEND / ".env").get("LLM_API_KEY") or os.getenv("LLM_API_KEY", "")).strip()

# The key decides the AI service: Groq keys start with "gsk_", anything else is treated as an Anthropic (Claude) key.
DEFAULT_MODELS = {"claude": "claude-opus-5-5", "groq": "openai/gpt-oss-120b"}


def llm_provider() -> str:
    return "groq" if llm_key().startswith("gsk_") else "claude"


def llm_name() -> str:
    return {"claude": "Claude", "groq": "Groq"}[llm_provider()]


def llm_model() -> str:
    return os.getenv("LLM_MODEL") or DEFAULT_MODELS[llm_provider()]

# ---- Scoring ----
EVIDENCE_SHARE = {0: 0.0, 1: 0.4, 2: 0.7, 3: 1.0}
RED_FLAG_PENALTY = 5
MISMATCH_PENALTY = 10
PENALTY_CAP = 30             # warnings never take away more than this many points in total
# Warnings that mean the startup misrepresented something: someone else's patent, licence or document, a claim its
# own proof contradicts, a backdated document, or text that tries to steer the evaluator. Such a startup is put on
# "integrity hold": it can still be chosen by the officer, but it is never suggested and ranks below clean startups.
INTEGRITY_CODES = {"patent_owner", "patent_missing", "licence_holder", "name_mismatch", "date_before_incorporation",
                   "future_date", "hidden_instruction", "copied_text", "claim_mismatch", "cost_sheet_mismatch",
                   "battery_physics"}
TRUST_FLAG_COST = 0.1        # each distinct warning lowers the trust score by this much

# ---- Recommendation ----
# Quality and cost based selection (QCBS): final = (1 - COST_WEIGHT) x quality % + COST_WEIGHT x cost score.
# Cost score = lowest 3-year cost among eligible startups / this startup's 3-year cost x 100. A problem may override.
COST_WEIGHT = 0.3
QUALITY_BAR = 50             # quality % below which the suggestion is marked weak
CLOSE_CALL_GAP = 10          # final-score gap (points out of 100) below which the suggestion is a close call
STABILITY_CHANGE = 0.2       # the stability check moves each weight up and down by this share

# ---- Check thresholds ----
OVERPRICE_FACTOR = 2.0       # unit price >= 2x the reference price is flagged
TOLERANCE_HIGHER = 0.01      # "higher is better" claims may exceed the document by 1%
TOLERANCE_LOWER = 0.10       # "lower is better" claims (e.g. +/-% error) may differ by 10%
BATTERY_TOLERANCE = 0.10     # a battery claim may be 10% above the physics result
