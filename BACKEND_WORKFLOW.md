# StartupBridge Backend: Tech Stack, Agents & Workflow

This document explains how the StartupBridge backend runs, the exact tech stack it uses, how each of the 9 agents works, and the end-to-end workflow with diagrams.

---

## 1. How the Backend Runs

- **Entry point:** `backend/main.py` (served by **Uvicorn** on `http://127.0.0.1:8000`, configurable in `ports.bat`).
- **Startup script:** `run_backend.bat` (or `run_all.bat` at the project root) activates `backend/.venv`, copies `.env.example` to `.env` if missing, and runs:
  ```bat
  .venv\Scripts\python -m uvicorn main:app --reload --port %BACKEND_PORT%
  ```
- **API Docs:** Interactive Swagger UI is available at `http://127.0.0.1:8000/docs` while running.
- **Database & Files:**
  - **SQLite** database at `app_data/startupbridge.db` (`backend/db.py`).
  - Uploaded startup/catalogue files stored under `app_data/uploads/`.
  - On startup, `import_demo.py` loads 5 sample problems, 20 sample startups, and mock government registry CSVs (`demo_data/registries/`).

---

## 2. Tech Stack (LangGraph workflow)

**Does it use LangGraph?**  
**Yes, for orchestration only.** `backend/graph/evaluation.py` runs the checks and `backend/graph/posting.py` drafts the requirement cards. Each agent is still a plain Python module in `backend/agents/`, and optional LLM calls are still made directly via `httpx` or the `anthropic` SDK (`backend/llm.py`), not through LangChain models. The old step-by-step runner (`backend/orchestrator.py`) is kept as a fallback: set `USE_LANGGRAPH=0` in `backend/.env`. Both give identical results (`tests/test_graph_parity.py`).

```
Evaluation graph
  START --Send, one per startup--> [ startup subgraph ] --> rank --> END
  startup subgraph:
    START --> intake | record | spec_cost | patent   (in parallel)
          --> skeptic --> score --> report --> END

Posting graph
  START --> draft (AI) --cards?--> accept --> finalize --> END
                       \--none--> rules  --/
```

| Layer | Technology / Library | Purpose |
| --- | --- | --- |
| **Web Framework** | `FastAPI` (`0.168.1`) + `Starlette` (`1.10.0`) | REST API endpoints (`main.py`) |
| **ASGI Server** | `Uvicorn` (`0.57.0`) | Serves the FastAPI app |
| **Data Validation** | `Pydantic` (`2.14.4`) | Typed finding & API models (`models.py`) |
| **Database** | `SQLite` (built-in `sqlite3`) | Stores problems, cards, slots, applications, results, registries (`db.py`) |
| **Agent Orchestration** | `LangGraph` (`1.3.4`, `graph/`) | Runs startups in parallel, and 4 agents per startup in parallel; `orchestrator.py` is the fallback |
| **PDF & Data Processing** | `pypdf` (`7.4.0`), `pandas` (`3.1.2`), `numpy` (`2.4.6`) | Extracts text from uploaded PDFs and loads registry/demo data |
| **LLM Integration (Optional)** | `httpx` (`0.29.0`) for **Groq** / `anthropic` (`2.21.0`) for **Claude** | Direct API calls in `llm.py` with structured JSON schema output |
| **Testing** | `pytest` (`9.2.0`) | 29 automated backend tests (`backend/tests/`) |

### How AI (`llm.py`) Is Used
- Configured via `LLM_API_KEY` in `backend/.env`:
  - Keys starting with `gsk_` use **Groq** (`https://api.groq.com/openai/v1/chat/completions`, with `openai/gpt-oss-20b` as a rate-limit backup).
  - Other keys use **Anthropic Claude** via `anthropic.Anthropic`.
- **AI is only used in 3 places:**
  1. Drafting requirement cards from a problem statement (`requirement.py`).
  2. Checking whether a patent's description fits the problem (`patent.py`).
  3. Rewording the final two-line summary from already-verified facts (`report.py`).
- **Deterministic fallback:** If `LLM_API_KEY` is missing, rate-limited, or fails, `llm.py` returns `None` and the agents automatically fall back to built-in rule-based logic.
- **Strict boundary:** AI never calculates totals, checks math/physics, decides pass/fail, or assigns scores—all math, gates, and scoring are pure Python.

---

## 3. System Architecture Diagram

```mermaid
flowchart TD
    UI["Frontend (React + Vite :5173)"] -->|HTTP / JSON| API["FastAPI Server (main.py :8000)"]

    subgraph Posting["Phase 1: Problem Posting"]
        API --> Prob["problems.py"]
        Prob --> ReqA["Requirement Agent"]
        Prob --> DomA["Domain Agent"]
        Prob --> ClarA["Clarifier Agent"]
        Prob --> Slots["slots.py + document_slots.json"]
    end

    subgraph Apply["Phase 2: Startup Application"]
        API --> Portal["portal.py + storage.py"]
        Portal --> DB[("SQLite: startupbridge.db")]
        Portal --> Uploads[("app_data/uploads/")]
    end

    subgraph Eval["Phase 3: Verification & Scoring"]
        API --> Verify["verify.py (PDF text & claim prep)"]
        Verify --> Orch["orchestrator.py"]
        Orch --> Agents["6 Evaluation Agents"]
        Agents --> Score["scoring.py (Pure Python Math & Gates)"]
        Score --> Rep["Report Agent"]
    end

    ReqA -.->|Optional LLM| LLM["llm.py (Groq / Claude)"]
    Agents -.->|Patent fit only| LLM
    Rep -.->|Optional rewording| LLM
    Agents --> DB
    Score --> DB
```

---

## 4. How the 9 Agents Work

The agents live in `backend/agents/` (`documents.py` is a shared PDF/document helper, not an agent).

### A. Problem-Posting Agents (3 Agents)
Run when an officer posts a new problem:

1. **Requirement Agent (`agents/requirement.py`)**
   - Converts the officer's plain-text problem description into 5–10 structured requirement cards.
   - **With LLM:** Requests a strict JSON schema from Groq/Claude, then validates every card in Python (e.g., numbers not in the original text are downgraded so they cannot auto-reject startups, and mandatory licence/battery mentions are preserved).
   - **Without LLM:** Uses regex/text patterns (e.g., `"every 30 seconds"` -> location update card, `"AIS-140"` -> licence card, `"Rs 20 lakh"` -> budget card).
2. **Domain Agent (`agents/domain.py`)**
   - Detects the problem category (`Transport`, `Agriculture`, `Education`, `Public safety`, `Health care`) by counting domain keywords.
   - Injects domain-specific hidden/standard rules (e.g., `AIS-140` + open API for Transport; `ABDM` + medical device licence for Health care; security audit < 12 months for Public safety).
3. **Clarifier Agent (`agents/clarifier.py`)**
   - Identifies missing details in the problem statement and generates clarifying questions for the officer (e.g., missing device scale or user smartphone availability).

### B. Evaluation Agents (6 Agents)
Run sequentially by `orchestrator.py` for **every** submitted startup (even if a startup already failed an earlier check, so the officer gets the complete picture):

4. **Intake Agent (`agents/intake.py`)**
   - Checks which requirement cards have no answer from the startup and marks them `unanswered` (skips eligibility and budget cards, which are handled by Record and Spec/Cost).
5. **Record Agent (`agents/record.py`)**
   - Verifies the startup against mock government registries in SQLite:
     - **CIN** (active + name match)
     - **DPIIT** (valid + not expired + belongs to company)
     - **GSTIN** (format + check-digit math + active + name match)
     - **Blacklist** (not debarred as of `config.AS_OF`)
     - **Office location** (registered in Tamil Nadu)
   - Missing records on new problems become `manual` (needs manual check) rather than an automatic fail.
6. **Spec & Cost Agent (`agents/spec_cost.py`)**
   - Performs all technical, document, and math checks:
     - **Budget:** `3-year cost = one-time + (yearly × 3)`. Flags over-budget (`not_met`), prices >= 2x fair price (`red_flag`), or cost-sheet PDF mismatches (`red_flag`).
     - **Battery physics:** `hours = capacity (mAh) / current (mA)`. Claims > 10% above physics math are flagged as impossible (`red_flag`).
     - **Licences, security audits & lab reports:** Checks existence, company ownership, exact model match, expiry, and lab accreditation.
     - **Document trust & claim matching:** Ensures files mention the company and aren't dated before incorporation or in the future; compares typed claims against extracted PDF values.
7. **Patent Agent (`agents/patent.py`)**
   - Checks if the patent number exists in the patent registry, belongs to the startup, is still in force, and actually relates to the problem (using LLM text comparison when enabled, or keyword overlap without a key).
8. **Skeptic Agent (`agents/skeptic.py`)**
   - Looks for adversarial or suspicious signals:
     - Prompt-injection strings in documents (e.g., `"ignore previous instructions"`, `"rank us first"`), which are flagged and never obeyed.
     - Uncaught company name or date mismatches across files.
     - Cross-startup plagiarism (proposals > 90% similar to another applicant).
9. **Report Agent (`agents/report.py`)**
   - Writes a concise two-line summary per startup using **only** verified findings and scores (optionally reworded by Groq/Claude, never altering facts or numbers).

---

## 5. End-to-End Evaluation Workflow

```mermaid
flowchart LR
    Start(["Officer clicks Run Checks"]) --> Prep["verify.py<br/>Extract PDF text &<br/>match typed claims"]
    Prep --> Loop{"For each submitted<br/>startup"}

    Loop --> A1["1. Intake Agent<br/>(unanswered cards)"]
    A1 --> A2["2. Record Agent<br/>(CIN, DPIIT, GST, Blacklist, TN)"]
    A2 --> A3["3. Spec & Cost Agent<br/>(budget, physics, licences, docs)"]
    A3 --> A4["4. Patent Agent<br/>(registry + relevance)"]
    A4 --> A5["5. Skeptic Agent<br/>(prompt injection, plagiarism)"]
    A5 --> Score["6. scoring.py<br/>Worst-status merge,<br/>proof levels 0-3, must gates"]
    Score --> A6["7. Report Agent<br/>(2-line verified summary)"]
    A6 --> Loop

    Loop -->|All startups done| Rank["Rank startups &<br/>generate suggestion"]
    Rank --> Save[("Save results to SQLite")]
```

### How `scoring.py` Merges Findings
- **Worst status wins per card:** `red_flag` > `not_met` > `unanswered` > `manual` > `met`.
- **Proof levels (for `met` cards):**
  - Level `0` (claimed only): `0%` weight (also fails `must` gates).
  - Level `1` (startup's own document): `40%` weight.
  - Level `2` (cross-checked with records/prices): `70%` weight.
  - Level `3` (independent accredited lab or client letter): `100%` weight.
- **Penalties & Ranking:** `-5` per red flag, `-10` per mismatch (floored at `0`). Startups are ranked by: passing all `must` gates -> no manual checks -> highest score -> highest trust score.
