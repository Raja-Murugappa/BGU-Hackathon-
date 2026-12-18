# AI upgrade plan: GEPA alone, or Agents + GEPA

This file records what StartupBridge's checking and recommendation system does today and plans two upgrades:

- **GEPA alone**: about 8 hours.
- **Agents + GEPA**: about 37 hours, in two stages.

Both keep the project's main rule: **the AI reads and proposes; code checks, scores and ranks; the officer decides.**

Related documents (Claude Docs):
- [Agents, JEV or GEPA: choosing the path](https://claude.ai/artifact/QgcRKQFjBhdCEfzQAfuJwX): scored comparison of six options
- [JEV decision layer: detailed plan](https://claude.ai/artifact/JeAzvG5RxQrvPXBrYFdhSs): an optional later stage

---

## 1. What we have today

### 1.1 The two workflows

Both run as LangGraph graphs. Setting `USE_LANGGRAPH=0` switches back to the old step-by-step code, which gives the same results.

**Posting a problem** (`backend/graph/posting.py`)

```
problem text --> draft (AI, if a key is set) --(usable cards)--> accept --> finalize
                     \--(no key or AI failed)--> rules ------------/
```

**Checking startups** (`backend/graph/evaluation.py`)

```
for each startup, in parallel:
    intake, record, spec_cost, patent  (side by side)  --> skeptic --> score --> report
then: rank --> suggestion
```

### 1.2 Components

| Part | File | How it works today |
|---|---|---|
| Requirement extraction | `agents/requirement.py` (`PROMPT`, `SCHEMA`, `_from_claude`), `graph/posting.py` | **LLM** (Groq or Claude) returns structured cards; code drops invented conditions (`_not_invented`) and adds hard checks. Without a key: regex rules plus the domain pack. |
| Clarifier | `agents/clarifier.py` | Rules: lists missing budget, scale, etc. as questions |
| Intake | `agents/intake.py` | Rules: marks unanswered requirements |
| Company records | `agents/record.py` | Lookups in the mock registries (companies, DPIIT, GST, debarment list) |
| Reading documents | `agents/documents.py`, `verify.py` | **Regex** patterns plus "is the typed value in the document" lookup |
| Proof level | `agents/documents.py` `level_of` | Rules. Level 3 when the text has a lab accreditation number and a known lab, **or when the file name starts with `client_letter`** |
| Spec and cost | `agents/spec_cost.py` | Code: battery maths, 3-year cost, reference prices, licence model, audit age, data region |
| Patent | `agents/patent.py` | Records check; "does it fit the problem" is a **free-text LLM YES/NO**, else keyword overlap |
| Skeptic | `agents/skeptic.py` | **Regex** for hidden instructions; name and date checks; copied-proposal similarity |
| Scoring | `scoring.py` | Code: weight × proof share, one penalty per issue (capped at 30), integrity hold, weighted trust, quality % |
| Ranking and suggestion | `orchestrator.py` (`rank`, `suggest`, `stability`) | Code: QCBS (70% quality, 30% cost), groups, runner-up, close call, weight-stability check, weak-winner note |
| Report | `agents/report.py` | Built from verified facts; the **LLM** only rewords it |
| Catalogue | `products.py`, `sellers.py` | Products listed by category. **Not matched to problems** |

### 1.3 Where an LLM is used today

| Call | File | Measured? |
|---|---|---|
| Requirement extraction | `agents/requirement.py:193`, `graph/posting.py:35` (same `PROMPT`) | No |
| Patent fit YES/NO | `agents/patent.py:12` | No |
| Report wording | `agents/report.py:23` | No |

Everything works without a key: each call has a rule-based fallback (`llm._safe`).

### 1.4 Test status

- 63 tests pass (`cd backend && .venv\Scripts\python -m pytest -q`).
- Answer key: 20 of 20 planted issues caught (`demo_data/expected_results.csv`).
- `tests/test_recommendation.py` covers the scoring and ranking rules.

### 1.5 Known weaknesses

| # | Weakness | Where | Effect |
|---|---|---|---|
| W1 | Reading only works on the demo's wording ("Battery ... mAh", "Lab accreditation no.") | `agents/documents.py`, `agents/spec_cost.py`, `verify.py` | Real documents with different wording slip past checks, sometimes with no warning |
| W2 | Proof level can come from the upload slot's name | `agents/documents.py:84-87` | Anything uploaded as a "client letter" counts as the strongest proof |
| W3 | Hidden instructions found only by regex | `agents/skeptic.py:7-9` | A reworded instruction gets past |
| W4 | No search for suppliers | none | The catalogue is never matched to a published problem |
| W5 | No follow-up with startups | none | Weak proof is marked and the process stops |
| W6 | Prompts are hand-written and never measured | `agents/requirement.py` `PROMPT` | No evidence the AI part is accurate; a judge must take it on trust |
| W7 | 20/20 is on data the team wrote | `demo_data/` | Shows fit to the demo, not accuracy on new problems |

---

## 2. Option A: GEPA alone (about 8 hours)

### 2.1 Goal

Measure and improve the requirement-extraction prompt with GEPA, and report the accuracy **before and after on problems the prompt never saw**. This fixes W6 and partly W7. It adds no new ability.

### 2.2 What GEPA is

GEPA (Genetic-Pareto) is an open-source prompt optimizer, available in DSPy as `dspy.GEPA`:
1. It runs the current prompt on labelled examples.
2. A stronger "reflection" model reads written feedback on the mistakes.
3. It proposes better prompts and keeps the best ones (a Pareto set).
4. It repeats this a set number of times.

No model weights are trained. The output is a prompt that a person reviews and saves in the code. Check the current DSPy docs for the exact `dspy.GEPA` arguments before building.

### 2.3 Tasks

- [ ] **Example set (3 h).** Write 15–20 new problem statements, one or more per domain, each with its expected cards. Store them in `demo_data/gepa/problems/*.json`, using the same card shape as `demo_data/problems/*.json`.
  - Ask someone outside the team to write at least 5 of them.
  - Add the 5 existing demo problems.
  - Split them: about two thirds for training and validation, one third **held out**. The held-out set is never shown to GEPA.
- [ ] **Scoring function (2 h).** Create `backend/gepa/metric.py`, which compares extracted cards with the expected ones:
  - recall: expected cards found, matched by kind and metric;
  - precision: no invented cards;
  - correct limit (number and direction) and correct priority (must, should or nice).
  - It returns a score from 0 to 1 plus **feedback text** listing each mistake, for example: `Missed "battery at least 8 hours" (component, battery_hours >= 8)`, `Invented a "patent required" card`, `"accuracy >= 95" marked should, expected must`.
- [ ] **DSPy program (1 h).** Create `backend/gepa/requirement_program.py`: a DSPy module with the same inputs and outputs as `PROMPT` and `SCHEMA`.
- [ ] **Optimization run (1 h of setup, then unattended).** Create `backend/gepa/optimize_requirements.py`:
  - Task model: the app's model (`config.llm_model()`).
  - Reflection model: a stronger one.
  - Budget: a fixed number of metric calls.
  - It saves the best prompt to `backend/prompts/requirement.txt` along with the model name and date.
- [ ] **Load the prompt (0.5 h).** In `agents/requirement.py`, read `PROMPT` from `backend/prompts/requirement.txt` if the file exists, otherwise keep the current text. `graph/posting.py` imports `PROMPT`, so it follows automatically.
- [ ] **Report (0.5 h).** Create `backend/gepa/evaluate.py`. It runs the old and the new prompt on the held-out set, prints a table and saves it to `app_data/eval/requirements-<date>.json`.

### 2.4 Files

| File | Action |
|---|---|
| `demo_data/gepa/problems/*.json` | Create: example problems with expected cards |
| `backend/gepa/metric.py` | Create: score plus feedback text |
| `backend/gepa/requirement_program.py` | Create: DSPy module |
| `backend/gepa/optimize_requirements.py` | Create: GEPA run |
| `backend/gepa/evaluate.py` | Create: before-and-after report |
| `backend/prompts/requirement.txt` | Create: reviewed, optimized prompt |
| `backend/agents/requirement.py` | Update: load `PROMPT` from the file, keep the current text as the fallback |
| `backend/requirements.txt` | Update: add `dspy` (development only; the app does not need it to run) |
| `backend/tests/test_gepa_metric.py` | Create: metric tests |

### 2.5 Acceptance

- [ ] The held-out score with the new prompt is higher than with the old one, and both numbers are recorded.
- [ ] A person has read and approved `prompts/requirement.txt`.
- [ ] All existing tests pass and the answer key stays at 20/20.
- [ ] The app runs with no key, using the rules exactly as today.
- [ ] `test_gepa_metric.py`:
  - a perfect extraction scores 1;
  - a missing card lowers recall and is named in the feedback;
  - an invented card lowers precision and is named;
  - a wrong limit is named.

### 2.6 Risks

| Risk | Mitigation |
|---|---|
| The prompt overfits to the team's own writing | Judge only on the held-out set; include outside-written problems |
| Groq's free plan slows the run | Run overnight; cache answers; or use a paid key for the run only |
| A prompt tuned for one model is used with another | Store the model name with the prompt; re-run GEPA after switching |
| `dspy` adds weight to the app | Keep it to the `backend/gepa/` scripts; the app imports nothing from DSPy |

---

## 3. Option B: Agents + GEPA (about 37 hours)

### 3.1 Goal

Add the missing abilities (W1–W5) as LLM agents on the existing Groq or Claude key, and use GEPA to measure and tune their prompts (W6, W7). Every agent's output is checked by code before it counts. Every agent falls back to today's rules when there is no key or a call fails.

### 3.2 Stage 1: Measure and tune (about 15 hours)

**S1.1 Close the upload-slot loophole with rules (1 h), fixing W2.** In `agents/documents.py` `level_of`, drop the `filename.startswith("client_letter")` rule:
- level 3 only when the lab is in the accredited-lab list, or the issuer is a known client or department in the registries;
- otherwise level 1.

Test: a marketing sheet uploaded as `client_letter.pdf` gets level 1.

**S1.2 GEPA on requirement extraction (8 h).** All of section 2.

**S1.3 Grounded extractor agent (6 h), fixing W1.** New file `agents/extractor.py`.
- **Input:** a document's text and the values its requirements need (metric names and units from the cards).
- **LLM output** (structured): a list of `{metric, value, unit, quote}`.
- **Code checks:**
  - the `quote` appears **word for word** in the document;
  - the number in the quote matches `value` after unit conversion (1 Ah = 1,000 mAh, 0.45 A = 450 mA).
  - A value that fails either check is discarded.
- **Use:** checked values fill `readings` in `verify.agent_startup`. The regex runs first; the agent fills only what the regex missed.
- **Fallback:** no key means today's regex only.
- **Cache:** results saved per document text hash.
- **Tests:**
  - a reworded battery datasheet ("Cell capacity: 1 Ah", "draws 0.45 A") still fails TR2's battery maths;
  - an invented quote is discarded;
  - with no key the results are unchanged.

**Gate A.** Stage 2 starts when:
- the held-out score has improved;
- the answer key is still 20/20;
- all tests pass.

### 3.3 Stage 2: Expand the agents (about 22 hours)

**S2.1 Proof classifier (4 h), fixing W2 fully.** New file `agents/proof.py`.
- **LLM output:** `{kind: lab_report | client_letter | own_datasheet | marketing | other, issuer, issued_to, quote}`.
- **Code decides the level:**
  - level 3 only if the issuer is an accredited lab or a known client in the registries;
  - the existing `name_mismatch` check also runs on `issued_to`.
- **Fallback:** the S1.1 rules.
- **Tests:** a marketing sheet in the client-letter slot gets level 1; a lab report from an unaccredited lab gets level 1.

**S2.2 Sourcing agent (6 h), fixing W4.** New file `sourcing.py`, new endpoint `GET /api/problems/{pid}/matches`, and a panel on the Applications tab.
1. **Code filter:** same category, company not debarred, legal checks pass.
2. **Shortlist by meaning:** pretrained text embeddings of the problem's requirements against each product's summary and specs. No training.
3. **Pre-check:** the existing checks run on the product's documents against this problem's requirements (`products.checks`).
4. **Rough cost:** unit price × quantity plus 3 years of running cost, compared with the budget.
5. **Sort by code:** requirements met, then proof strength, then cost.
6. **"Invite to apply"** calls the existing `portal.create(problem, seller=..., product=...)`.

The LLM writes only the one-line reason. Test: the TR1 catalogue product appears for the transport problem, and a debarred company's product never appears.

**S2.3 Clarification loop (6 h), fixing W5.** New nodes in `graph/evaluation.py`.
1. After scoring, collect findings that are `manual`, `unanswered` or proof level 0–1.
2. The LLM writes one specific question for each.
3. The graph **pauses** (LangGraph `interrupt`) until the officer approves or edits the questions.
4. The questions appear in the Startup portal.
5. When the startup answers, **only that startup** is re-checked and the ranking updates.

Progress is saved with a LangGraph checkpointer. Test: an approved question appears in the portal, and a new upload re-runs the checks for that startup only.

**S2.4 Injection judge (2 h), fixing W3.** In `agents/skeptic.py`, after the regex:
- the LLM classifies each passage as "tries to instruct or influence the evaluator: yes/no";
- **it can only add** a `hidden_instruction` flag, never remove one;
- the text is sent as data, separate from the instructions.

Test: a reworded instruction the regex misses is flagged; a "no" never clears a regex flag.

**S2.5 GEPA on the extractor (4 h).** Same method as section 2. Examples come from the 20 `demo_data/startups/*/submission.json` typed values matched to their documents, plus reworded copies of the documents. The feedback names wrong values, wrong units and quotes not found.

### 3.4 Files

| File | Action | Stage |
|---|---|---|
| `backend/agents/documents.py` | Update: proof level from records, not the file name | S1.1 |
| everything in section 2.4 | Create / update | S1.2 |
| `backend/agents/extractor.py` | Create: grounded extractor and quote check | S1.3 |
| `backend/verify.py` | Update: fill `readings` from checked extractions | S1.3 |
| `backend/agents/proof.py` | Create: proof classifier | S2.1 |
| `backend/sourcing.py` | Create: catalogue matching | S2.2 |
| `backend/main.py` | Update: `GET /api/problems/{pid}/matches`, `POST .../invite` | S2.2 |
| `frontend/src/steps/Submissions.jsx` | Update: matches panel on the Applications tab | S2.2 |
| `backend/graph/evaluation.py` | Update: clarification nodes, interrupt, checkpointer | S2.3 |
| `backend/portal.py`, `frontend/src/pages/Application.jsx` | Update: show and answer questions | S2.3 |
| `backend/agents/skeptic.py` | Update: add-only injection judge | S2.4 |
| `backend/gepa/*extractor*`, `backend/prompts/extractor.txt` | Create | S2.5 |
| `backend/tests/test_extractor.py`, `test_proof.py`, `test_sourcing.py`, `test_clarify.py`, `test_injection.py` | Create | each stage |

`scoring.py` and the ranking in `orchestrator.py` do not change: agents change findings, never scores or ranks.

### 3.5 Acceptance

- [ ] Gate A met (section 3.2).
- [ ] Answer key 20/20 with no key, and with the agents on.
- [ ] Baseline files unchanged with no key.
- [ ] Each agent has tests for its code check, its fallback and its add-only rule where one applies.
- [ ] The demo runs offline from the cache.
- [ ] The Evidence tab shows, for every agent finding, the quote and which agent found it.
- [ ] Before-and-after held-out scores saved for requirement extraction and for the extractor.

### 3.6 Risks

| Risk | Likelihood | Mitigation |
|---|---|---|
| An agent extracts a wrong value | Medium | Discarded unless its quote appears word for word and the number matches |
| A document manipulates an agent | Medium | Text sent as data; fixed output shapes; flags add-only; level 3 needs a records match |
| GEPA overfits | Medium | Held-out set; outside-written examples |
| LLM calls fail during the demo | Low | Cache per document; rules fallback |
| The clarification loop is complex to build | Medium | Build it last; it is the first thing to cut if time runs out |
| Government documents sent to an AI service | High for real use | Use only fictional demo data; keep the AI switch per problem (already in README) |

---

## 4. Which to choose

| | GEPA alone | Agents + GEPA |
|---|---|---|
| Time | About 8 h | About 37 h (Stage 1 alone: about 15 h) |
| New abilities | None | Reads real documents, judges proof by content, finds suppliers, follows up, catches reworded instructions |
| Evidence for judges | Before-and-after score on held-out problems | The same, for two prompts, plus the new abilities in the demo |
| Demo risk | None (runs offline) | Low with caching |
| Weaknesses fixed | W6, partly W7 | W1–W7 |
| Score in the comparison doc | 3.93 / 5 | 4.13 / 5 |

**Recommendation:** start with **Stage 1 of Agents + GEPA** (about 15 hours). It contains all of GEPA alone, plus the upload-slot fix and the grounded extractor. If time runs out after Stage 1, the project already has a new ability and a measured gain. Continue to Stage 2 if time allows.
