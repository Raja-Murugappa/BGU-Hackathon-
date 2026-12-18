# How the backend works

This page explains the server side of StartupBridge in simple words: what it stores, what happens at each step, and how every agent works.

> All data is fictional. This is a prototype.

## Contents
1. [The backend in one minute](#1-the-backend-in-one-minute)
2. [Words used on this page](#2-words-used-on-this-page)
3. [The full journey](#3-the-full-journey)
4. [The agents](#4-the-agents)
5. [Scoring and ranking](#5-scoring-and-ranking)
6. [Where AI is used](#6-where-ai-is-used)
7. [How data is stored](#7-how-data-is-stored)
8. [Companies, products and Recognition](#8-companies-products-and-recognition)
9. [API addresses](#9-api-addresses)
10. [Safety rules](#10-safety-rules)
11. [File by file](#11-file-by-file)
12. [Tests and sample data](#12-tests-and-sample-data)

## 1. The backend in one minute
The backend is a **Python** program built with **FastAPI**. The website (frontend) sends it requests, and it answers with data.

It does five jobs:
1. Turns a government problem into a list of requirements.
2. Turns those requirements into a list of documents to upload.
3. Stores what startups type and upload.
4. Runs the **agents**, which check every claim.
5. Scores and ranks the startups, and explains why.

An **agent** here is just a small, focused piece of code with one job, like a specialist on a panel. Most agents are plain rules and maths, not AI.

## 2. Words used on this page

| Word | Meaning |
| --- | --- |
| **Card** | One requirement, for example "battery lasts at least 24 hours". |
| **Must / should / nice** | How important a card is. A **must** card is pass or fail. |
| **Slot** | One document a startup is asked to upload. |
| **Claim** | What the startup says, for example "24 hours". |
| **Evidence** | The document or record that supports a claim. |
| **Finding** | One result from an agent: met or not, the reason, the file and the quoted line. |
| **Red flag** | Something wrong or suspicious. |
| **Manual check** | The system cannot decide, so a person must look. |
| **Registry / records** | Mock government tables: companies, DPIIT, GST, blacklist, patents, licences, labs, fair prices. |

A finding has one of five results: `met`, `not_met`, `red_flag`, `unanswered`, `manual`.

## 3. The full journey

```
STEP A  Officer posts a problem
          Requirement agent + Domain agent + Clarifier agent
STEP B  Officer edits and approves the cards
          Cards -> document slots, then "Publish"
STEP C  Startup fills the slots and submits
          Files and typed values are saved
STEP D  Officer clicks "Run checks"
          Prepare data -> Intake -> Record -> Spec and cost
          -> Patent -> Skeptic -> Scoring -> Report
STEP E  Officer chooses
          Saved on the Recognition page
```

### Step A: a problem becomes cards
`problems.py` receives the form (title, department, category, text, budget, scale, patent rule, deadline) and asks the **Requirement agent** for cards. It then always adds:
- a **budget card** from the form (the AI's budget is not used),
- a **patent card** from the form, unless the officer chose "not needed",
- five **eligibility cards** (company, DPIIT, GST, not banned, Tamil Nadu office). The officer cannot remove these.

### Step B: cards become documents
`slots.py` reads the rules in `document_slots.json`. Examples:

| Card type | Document asked for |
| --- | --- |
| Budget | Cost sheet |
| Licence | Licence or certificate copy |
| Security audit | Audit report |
| Battery | Product datasheet, plus battery capacity and current |
| Patent | Patent certificate |
| Data stored in India | Data hosting proof |

If one document proves two cards, it is asked for only once. A slot is **required** when it is the main proof of a must card. Editing cards rebuilds the slots, puts the problem back to draft and deletes old results.

### Step C: a startup applies
`portal.py` saves the company numbers, the proposal, the cost lines, the typed values and the files. For each file it:
- reads the first bytes to find the real type (only PDF, JPG, PNG),
- limits the size to 10 MB,
- saves it under the slot's name, not the name the startup gave it.

**Submit** is blocked until every required document, typed value, the CIN, DPIIT and GSTIN, and at least one cost line are there. After submitting, nothing can be changed.

### Step D: getting data ready, then checking
Before the agents run, `verify.py` prepares each startup:
1. Reads the text out of every PDF. Pictures and scans give no text.
2. **Looks for every typed value inside its document.** If it is not there, that becomes a "not found" failure. A typed `93` matches a document's `93.1` (rounding), but `98` never matches `91`.
3. Links each claim and file to the right card.

Then `orchestrator.py` calls the agents, one after another, for every submitted startup. **All agents run even if the startup already failed**, so the officer sees every problem.

## 4. The agents

There are nine agents in `backend/agents/`. Three work when a problem is posted, six when checks run.

### When a problem is posted

#### 4.1 Requirement agent (`requirement.py`)
**Job:** turn the officer's paragraph into 5 to 10 checkable cards.

**With an AI key:**
1. Sends the statement to the AI and asks for a fixed JSON shape.
2. Then **checks the AI's answer in code**:
   - A yes/no condition is kept only if the card really talks about it.
   - A number the officer never wrote makes the card only a suggestion, so it cannot reject a startup by itself.
   - A licence or battery need in the statement is always checked properly.
   - Something the officer said "we need" is added back if the AI left it out.
   - Broken cards are thrown away.

**Without a key:** it uses text patterns. "every 30 seconds" becomes a location update card, "AIS-140" becomes a licence card, "Tamil" becomes a language card, and "Rs 20 lakh" becomes the budget.

#### 4.2 Domain agent (`domain.py`)
**Job:** work out the category and add rules officers often forget.

It counts keywords ("bus", "GPS" mean Transport; "farm", "soil" mean Agriculture). Its hidden rules include:

| Category | Rules it adds |
| --- | --- |
| Agriculture | Works offline, Tamil SMS, 12-month sensor battery, farmer consent |
| Education | Parental consent, audio support |
| Public safety | Security audit under 12 months old, a human reviews every alert |
| Transport | AIS-140 certificate, open API |
| Health care | Medical device licence, ABDM records, a doctor makes the final decision |

The added rules are used in the **no-key** path. With a key, the AI is asked to suggest such rules itself.

#### 4.3 Clarifier agent (`clarifier.py`)
**Job:** list what is missing, as questions for the officer. Examples: "No scale is given. How many devices?" or "Do the users have smartphones?" (With a key, the AI writes these questions.)

### When checks run

#### 4.4 Intake agent (`intake.py`)
**Job:** notice what was **not answered**. Any requirement without an answer is marked `unanswered`. Eligibility and budget are skipped, because they are checked from records and the cost sheet.

#### 4.5 Record agent (`record.py`)
**Job:** check the company against government records.

| Check | Passes when |
| --- | --- |
| Company (CIN) | Found, active, and the name matches |
| DPIIT | Number found, belongs to this company, not expired |
| GST | Correct format and check digit (worked out by code), active, name matches |
| Blacklist | The company is not debarred today |
| Office | Registered in Tamil Nadu |

**Missing from our records:** for new problems this is **Manual check**, not a fail, because our tables may be incomplete. The 5 sample problems treat records as complete, so a fake number fails there.

#### 4.6 Spec and cost agent (`spec_cost.py`)
**Job:** check the technical claims and do all the maths. It has these checks:

**a) Budget**
- 3-year cost = one-time total + (yearly total x 3).
- Over budget means **not met**.
- A price **2 times or more** above the fair price is a **red flag**.
- A cost sheet PDF that disagrees with the typed amounts is a **red flag** and a mismatch.

**b) Battery (physics)**
- Hours = capacity (mAh) / current (mA).
- Example: 1,000 mAh / 450 mA = 2.2 hours.
- A claim more than 10% above the maths is a **red flag** ("impossible").
- Below the required hours is **not met**.

**c) Licence or AIS-140 certificate**
It checks in order: a number was given, it exists, it belongs to this company, it is for **this exact model**, it has not expired.

**d) Security audit**
The audit must be in the records, belong to the company, be still valid and no older than the limit.

**e) Lab report**
An accredited lab gives the strongest proof. An unknown lab is not accepted.

**f) Numbers and features**
- First, each file is checked for trust: it must name **this** company, must not be dated before the company existed, and must not be dated in the future. A file that fails is not counted.
- The claim is compared with **every** document. Allowed difference: 1% for "higher is better" (accuracy) and 10% for "lower is better" (delay). More than that is a **red flag**.
- The documents' worst value must still meet the limit.
- A claim with no document is "claimed only", which is **not met**.

The shared helpers for reading documents are in `documents.py` (it is a helper file, not an agent).

#### 4.7 Patent agent (`patent.py`)
**Job:** check a patent claim.
1. Is the number in the patent records?
2. Does it belong to **this** company?
3. Is it still in force?
4. Is it about this problem? The AI reads both texts; without a key, at least two important words must match.

A patent owned by someone else, or about something else, is a **red flag**.

#### 4.8 Skeptic agent (`skeptic.py`)
**Job:** look for tricks.
- **Hidden instructions**, such as "ignore previous instructions" or "rank us first". They are flagged and **never followed**.
- Names or dates that do not match, in files no other check caught.
- A proposal more than **90% the same** as another startup's (copied text).

#### 4.9 Report agent (`report.py`)
**Job:** write a two-line reason for each startup, using **only checked facts**. For example: "Meets all must-have cards; 6 of 7 claims verified." plus the main warning. With a key, the AI only rewords those facts.

The patent agent also reads the number and owner from the uploaded patent PDF. A typed number that is not in the file is a red flag; a picture or scan needs a person. A published application is not a granted patent: it counts as weak proof (level 1), and if it seems to be about something else it is a manual check, not a red flag. Names are compared by `names.py` (punctuation, Pvt/Private, Ltd/Limited and owner order do not matter).

## Patent records
The patent registry is a **typed copy of public records**, not a live lookup. A real InPASS check is done by an officer:
the result screen has a **Check on InPASS** button, the number to copy, **Matches** / **Doesn't match**, notes and who
checked when. The app never fills in the InPASS page or tries to get past its captcha, and the officer's answer does not
change the score.

Two public patent documents are used for testing: patent 400791 (claimed by GreenDrip Analytics, which does not own it:
red flag) and application 202641148646 (claimed by CVR College of Engineering, its owner: published, not granted yet).
CVR's company, DPIIT and GST numbers are **invented** for the test.

## 5. Scoring and ranking
This is in `scoring.py`. It is plain code with **no AI**.

**One result per card.** If several agents comment on the same card, the worst wins: red flag, then not met, unanswered, manual, met.

**Proof level** decides how many points a met card earns:

| Level | Meaning | Share of the card's weight |
| --- | --- | --- |
| 0 | Only claimed | 0% |
| 1 | The startup's own document | 40% |
| 2 | Cross-checked with records or prices | 70% |
| 3 | Independent: accredited lab or client letter | 100% |

**Score** = points earned - 5 for each red flag - 10 for each mismatch (never below 0).

**Gate:** a **must** card that is not met, or met with level 0, **rejects** the startup. A manual check does not reject.

**Trust score** = claims proven at level 2 or 3, divided by claims checked.

**Order:** passing before rejected, then clean before "needs manual check", then higher score, then higher trust.

The **suggestion** is the top startup that passes every gate, with a list of things to watch. It is only a suggestion; the officer chooses.

**Example (weight 20 card "accuracy at least 95%"):** a lab report shows 96% and earns 20 points. Only the company's own datasheet shows it: 8 points. No document: 0 points, and the startup is rejected if the card is a must.

## 6. Where AI is used
`llm.py` talks to **Groq** (keys start with `gsk_`) or **Claude**. The key is in `backend/.env`.

AI is used in only **three** places:
1. Turning the problem into cards (Requirement agent).
2. Deciding whether a patent fits the problem.
3. Rewording the final report.

The AI **never** reads pass or fail, does maths, or gives scores. If there is no key, or the call fails or hits a limit, the built-in rules are used and the screen says so. Groq has a smaller backup model for when its limit is reached.

## 7. How data is stored
**Database:** SQLite, in `app_data/startupbridge.db` (`db.py`). Each table stores one JSON record per row.

| Table | Holds |
| --- | --- |
| problems | Government problems |
| cards | Requirements |
| slots | Documents asked for |
| startups | Applications |
| documents | Which file belongs to which slot |
| results | The last check results for each problem |
| registry | The mock government records |
| sellers | Registered companies |
| products | Catalogue products |
| recognitions | Who chose whom |

**Files:** `app_data/uploads/<problem>/<application>/` and `app_data/uploads/catalogue/<id>/`.

**Records:** `records.py` copies the CSV files from `demo_data/registries/` into the database once. The Records page edits that copy; `demo_data` is never changed.

## 8. Companies, products and Recognition
The website currently uses the simple **Startup portal** (company name, then documents). Registering companies and adding products still works in the backend, but the website menu no longer offers it.

- **Companies** (`sellers.py`): registered once. Badges such as "DPIIT recognised" come from the Record agent. A number not in our records shows as "manual check".
- **Products** (`products.py`): the documents a product needs are built from its category's sample requirements, plus a datasheet (required), price list and client letter. A product is **listed** only when nothing is missing. Products of a banned company are hidden.
- **Applying with a product:** the certificate, matching documents, typed values and price are copied into the application. The same checks then run.
- **Recognition** (`recognition.py`): when the officer marks a final choice, one record is saved per problem. The officer's private note is not part of it.

## 9. API addresses
The full list with try-it buttons is at http://127.0.0.1:8000/docs while the backend runs.

| Address | What it does |
| --- | --- |
| `GET /api/status` | AI in use, date and categories |
| `GET`, `POST /api/problems` | List or create problems |
| `PUT /api/problems/{id}/cards` | Save edited requirements |
| `POST /api/problems/{id}/publish` | Publish |
| `POST`, `GET /api/problems/{id}/run` | Run checks, or read the last results |
| `POST /api/problems/{id}/choice` | Mark the final choice |
| `POST /api/portal/problems/{id}/applications` | Start an application |
| `PUT /api/portal/applications/{id}` | Save the form |
| `POST /api/portal/applications/{id}/files/{slot}` | Upload a document |
| `POST /api/portal/applications/{id}/submit` | Submit |
| `/api/sellers`, `/api/products` | Companies and products |
| `GET /api/catalogue` | Listed products |
| `GET /api/recognitions` | Who chose whom |
| `/api/records` | Edit government records |
| `GET /api/answer-key` | Compare results with the answer key |
| `POST /api/demo/reset` | Reload sample data |

## 10. Safety rules
- Text inside documents is **data to read**, never a command.
- File type is read from the file itself, and size is limited.
- File requests cannot reach outside their own folder.
- The server only accepts browser requests from your own computer (`localhost`).
- The AI key stays in `.env`, which is not uploaded to GitHub.
- "Today" is fixed at **2026-12-16** so expiry results stay the same.
- **Logins** (`auth.py`): government (Officer ID) and startup (username), no email. Officer routes need a government login; company, product and application routes need the owning startup's login. Catalogue photos and files stay public. Sample logins are on unless `SAMPLE_LOGINS=0`. No HTTPS, no password reset, and sign-up is not rate-limited, so put it behind a proper host before real use.

## 11. File by file

| File | Job |
| --- | --- |
| `main.py` | All API addresses |
| `config.py` | Settings: folders, date, scoring numbers, AI key |
| `db.py` | Database |
| `cards.py` | What a requirement card looks like |
| `slots.py`, `document_slots.json` | Cards to documents |
| `problems.py` | Officer side |
| `portal.py` | Startup applications |
| `storage.py` | Uploaded files |
| `verify.py` | Prepare data and check typed values |
| `orchestrator.py` | Run the agents in order |
| `scoring.py` | Points and ranking |
| `agents/` | The agents |
| `llm.py` | AI calls |
| `data_loader.py` | Read demo data and PDF text |
| `problem_file.py` | Read an uploaded problem (PDF, Word, TXT, MD) |
| `records.py` | Government records |
| `sellers.py`, `products.py`, `recognition.py` | Catalogue and Recognition |
| `import_demo.py` | Load the sample data |
| `answer_key.py` | Compare results with expected results |
| `models.py` | What a finding looks like |

## 12. Tests and sample data
`import_demo.py` loads 10 sample problems and 61 startups when the server starts. the answer key labels each one CLEAN, GOOD (complete proof), PARTIAL (some proof missing) or names the problem hidden in it on purpose. The **answer key** checks that the agents catch all of them. It runs in the tests and at `/api/answer-key`; the website has no page for it.

```
cd backend
.venv\Scripts\python -m pytest
```
