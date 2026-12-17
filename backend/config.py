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

# ---- Workflow ----
# USE_LANGGRAPH=0 in .env goes back to the old step-by-step orchestrator (orchestrator.py). Both give the same results.
USE_LANGGRAPH = os.getenv("USE_LANGGRAPH", "1").strip() != "0"
# How many graph steps may run at the same time. Lower it if the AI service hits its per-minute limit.
GRAPH_CONCURRENCY = int(os.getenv("GRAPH_CONCURRENCY") or 4)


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

# ---- Check thresholds ----
OVERPRICE_FACTOR = 2.0       # unit price >= 2x the reference price is flagged
TOLERANCE_HIGHER = 0.01      # "higher is better" claims may exceed the document by 1%
TOLERANCE_LOWER = 0.10       # "lower is better" claims (e.g. +/-% error) may differ by 10%
BATTERY_TOLERANCE = 0.10     # a battery claim may be 10% above the physics result
