# StartupBridge

StartupBridge connects **government problems** with **startups that can solve them**.

A government officer writes a problem in plain words. Startups answer it with their products and documents. The website checks every claim against those documents and against government records, shows the proof, and suggests a shortlist. **A person makes the final choice.**

> **All data in this project is fictional.** The companies, records, documents and departments are made up for a hackathon demo. This is a prototype, not a real government service.

## Contents
- [The problem it solves](#the-problem-it-solves)
- [How it works](#how-it-works)
- [Who does what](#who-does-what)
- [The pages](#the-pages)
- [How a claim is checked](#how-a-claim-is-checked)
- [Where AI is used](#where-ai-is-used)
- [Install and run](#install-and-run)
- [Try the demo](#try-the-demo)
- [Project folders](#project-folders)
- [Tests](#tests)
- [If something goes wrong](#if-something-goes-wrong)
- [Limits](#limits)

## The problem it solves
A department has a problem, for example "track 200 buses and add a panic button". Many startups may say they can do it. The officer has to check whether each company is real, whether its certificates belong to that product, and whether its numbers are true. Doing this by hand is slow and mistakes are easy.

StartupBridge does the first round of checking and shows **why** each startup passed or failed.

## How it works

```
Officer posts a problem
        |
It becomes a list of requirements, and each one needs a document
        |
Officer approves and publishes
        |
Startup applies with a product (documents and details are filled in)
        |
Website runs the checks
        |
Officer reads the evidence and chooses
        |
The choice appears on the Recognition page
```

## Who does what

### The government officer
1. **Posts a problem**: title, department, category, description (typed or uploaded as PDF, Word or text), 3-year budget, scale, patent rule and deadline.
2. **Reviews the requirements**: edit, add or remove them. Basic legal checks cannot be removed.
3. **Approves and publishes** the problem.
4. **Runs the checks** once startups have submitted.
5. **Reads the evidence** for each startup.
6. **Marks a final choice** and writes a private note.

### The startup
1. Opens the **Startup portal** and picks a published problem.
2. Types the company name and **starts an application**.
3. Fills in the company numbers (CIN, DPIIT, GST), uploads each document, types the values and costs.
4. **Submits** the application.

There are **two separate logins, with no email address**: press **Log in** at the top, then **Government** (Officer ID + password) or **Startup** (username + password). Sample logins: officer `officer` / `officer123`; any sample company, for example `tr1` / `startup123` (the login page has a list). A new startup can create its own account.

## The pages

| Page | What you see |
| --- | --- |
| **Home** | An introduction with photos, the six steps and what gets checked, with the two login buttons. |
| **Government portal** (`#/government`, officers only) | The list of problems, and every officer page behind it. |
| **A problem** | Six tabs: Problem, Requirements and documents, Applications, Run checks, Evidence, Decision. |
| **Catalogue** | Products listed by startups, sorted by category, with search. |
| **Product** | Price, specifications and where each value was found, documents, company badges. |
| **Company** | A company's public page: badges, products, who chose it. |
| **Startup portal** (startups only) | Your company, products and applications. Apply to a published problem with one of your listed products. |
| **Recognition** | Which department chose which startup. |
| **Records** | The mock government tables. You can add, edit and delete rows. |

**Categories:** Agriculture, Education, Public safety, Transport, Health care (the catalogue also has Other).

## How a claim is checked

| Check | What it looks at |
| --- | --- |
| **Company records** | Is the company active? Is the DPIIT number real and theirs? Is the GST number valid? Is the company banned? Is it in Tamil Nadu? |
| **Documents** | Every value the startup types must appear in the document it uploaded. |
| **Numbers** | Does the claim match the datasheet and the lab report? |
| **Battery maths** | Hours = battery capacity / current used. Example: 1,000 mAh / 450 mA = 2.2 hours, not 24. |
| **Cost** | One-time cost + 3 years of running cost, compared with the budget. Very high unit prices are flagged. |
| **Licences and patents** | Is the certificate for this exact model? Does this company own the patent? |
| **Tricks** | Text in a document that tries to instruct the system (such as "rank us first") is flagged and ignored. |

### What the colours mean
| Colour | Meaning |
| --- | --- |
| Green | Verified, or the requirement is met. |
| Red | A problem: failed or does not match. |
| Orange | A person must check it, or the proof is weak. |
| Grey | Not uploaded or not answered. |

### How strong is the proof
From weakest to strongest: **claimed** (only the startup says so), **documented**, **cross-checked**, **independently tested**. Stronger proof earns more points.

### How the ranking works
- A failed **must-have** requirement rejects the startup and puts it at the bottom.
- "Should" and "nice to have" requirements give points.
- Red flags and mismatches take points away.
- A number that is not in our records is marked **Manual check**. It does not fail the startup by itself, but it ranks below clean ones. (The 5 sample problems treat their records as complete, so a fake number fails there.)

## Patent records
The patent registry is a **typed copy of public records**, not a live lookup. A real InPASS check is done by an officer:
the result screen has a **Check on InPASS** button, the number to copy, **Matches** / **Doesn't match**, notes and who
checked when. The app never fills in the InPASS page or tries to get past its captcha, and the officer's answer does not
change the score.

Two public patent documents are used for testing: patent 400791 (claimed by GreenDrip Analytics, which does not own it:
red flag) and application 202641148646 (claimed by CVR College of Engineering, its owner: published, not granted yet).
CVR's company, DPIIT and GST numbers are **invented** for the test.

## Where AI is used

**The website works fully without AI.** No key is needed for the demo.

With an AI key (Groq or Claude), the AI:
- turns the problem description into requirements,
- judges whether a patent fits the problem,
- writes the short reasons in plain words.

The AI **never does maths, scoring or pass/fail decisions**. Those are normal code.

> With a key turned on, the problem text and documents are sent to the AI service. Do not use it with private documents unless you are allowed to.

To turn it on: open `backend\.env` (copy it from `backend\.env.example`), put your key after `LLM_API_KEY=`, save, and restart the backend. Keys starting with `gsk_` use Groq; others are treated as Claude keys. **Never upload `.env` to GitHub** (it is already excluded).

## Install and run

### You need
- **Python 3.11**: https://www.python.org/downloads/
- **Node.js 20 or newer**: https://nodejs.org/
- **Git**: https://git-scm.com/

### Get the code
```
git clone https://github.com/Raja-Murugappa/BUI-event-.git
cd BUI-event-
```

### Easy way (Windows)
Double-click **`run_all.bat`**. It installs what is needed the first time, starts both parts and opens the website at http://127.0.0.1:5173. To stop, close both windows.

### By hand (PowerShell)
First time only:
```
cd backend
py -3.11 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
copy .env.example .env
cd ..\frontend
npm install
```

Window 1, the backend:
```
cd backend
.venv\Scripts\python -m uvicorn main:app --reload --port 8000
```

Window 2, the website:
```
cd frontend
npm run dev
```

| Part | Address |
| --- | --- |
| Website | http://127.0.0.1:5173 |
| API documentation | http://127.0.0.1:8000/docs |

The sample problems and startups load by themselves when the backend starts.

## Try the demo

| Step | Do this | What it shows |
| --- | --- | --- |
| 1 | On the home page click **Post a new problem**, fill the form, **Draft requirement cards** | An officer describes a problem in plain words. |
| 2 | Change a number, **Save**, then **Approve and publish** | Each requirement becomes a document to upload. |
| 3 | **Startup portal** > **Transport: sample problem** or your new problem, type a company name, **Start application** | A startup answers a published problem. |
| 4 | Fill in the company numbers, upload files from `demo_data\startups\TR1\documents`, type the values and costs, **Submit application** | Submit stays blocked until everything required is there. |
| 5 | Open the problem again, **Run checks** | Every value is checked. |
| 6 | Open **Transport: sample problem**, tab 5, click a red result | Caught: a false battery claim and a certificate for another model. |
| 7 | Pick a startup, write a note, **Mark as final choice** | The checks suggest, a person decides. |
| 8 | Open **Recognition** | The choice is public, the officer's note is not. |

The sample data has 61 startups on 10 problems (about half with complete proof, the rest with gaps or problems hidden on purpose, such as a fake DPIIT number, a patent owned by another company and a banned company). The tests confirm that all 61 expected results match.

## Project folders

```
backend/          Server (Python, FastAPI)
  main.py           All the web addresses (API)
  agents/           The individual checkers
  graph/            LangGraph workflows that run the checkers (evaluation) and draft requirements (posting)
  orchestrator.py   The old step-by-step runner, kept as a fallback (USE_LANGGRAPH=0)
  scoring.py        Points and ranking
  problems.py       Government problems
  portal.py         Startup applications
  sellers.py        Companies
  products.py       Catalogue products
  recognition.py    Who chose whom
  tests/            Automatic tests
frontend/         Website (React, Vite, Tailwind)
  src/pages/        One file per page
  src/steps/        The tabs inside a problem
demo_data/        Fictional problems, startups, records and answer key (do not edit)
sample_uploads/   Files you can try uploading
app_data/         Created when you run it: database and uploads (not on GitHub)
```

More detail:
- [BACKEND.md](BACKEND.md): how the server and every agent work
- [HOW_TO_RUN.md](HOW_TO_RUN.md): running and demo script
- [DECISIONS.md](DECISIONS.md): why things work the way they do
- [demo_data/README.md](demo_data/README.md): the sample data and what is planted in it

## Tests
```
cd backend
.venv\Scripts\python -m pytest
```

To put the sample problems back: **Records** page > **Reload sample problems**, or run `.venv\Scripts\python import_demo.py` in `backend`.

## If something goes wrong

| Problem | What to do |
| --- | --- |
| "Port is already used" | Change the two numbers in `ports.bat`. |
| The website cannot reach the server | Check the backend window is still open. If you changed ports by hand, set `VITE_API_URL` (for example `http://127.0.0.1:8010`) before `npm run dev`. |
| Missing package error on the website | Run `npm install` inside `frontend`. |
| Missing module error in Python | Run `.venv\Scripts\python -m pip install -r requirements.txt` inside `backend`. |
| The AI is slow or not used | Groq's free plan has a limit per minute. The website then uses its built-in rules. |

## Limits
- It is a prototype and runs only on your own computer. The logins are real (hashed passwords, expiring sessions, checked on the server), but the sample logins are public: set `SAMPLE_LOGINS=0` in `backend/.env` before anyone real uses it, and add officers with `python auth.py officer <id> "<name>"`.
- Government records are **made-up tables**, not real government systems.
- **Pictures and scanned files are not read**. A person must look at them.
- The rules for each category need a legal check before real use.
- The catalogue idea is inspired by how government marketplaces are organised. This project is **not** linked to or approved by any government or GeM.
