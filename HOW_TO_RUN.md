# How to run StartupBridge

All data is fictional.

## Start it (Windows)
Double-click **`run_all.bat`**. It opens the backend and the website in two windows. The first run installs what is needed.

Website: http://127.0.0.1:5173 · API docs: http://127.0.0.1:8000/docs

**If a port is busy** (another program is using 8000 or 5173), change the two numbers in `ports.bat`.

To stop, close both windows.

## Turn on AI (Groq or Claude)
1. Open `backend\.env` (copy it from `backend\.env.example` if it is missing).
2. Put your key after `LLM_API_KEY=` and save. A key starting with `gsk_` uses Groq (`openai/gpt-oss-120b`); an Anthropic key uses Claude.
3. Restart the backend. The footer should say "Requirement cards are drafted by Groq" (or Claude).

With a key, the AI turns the problem statement into requirement cards, judges whether a patent fits and words the reasons. **The problem text and the documents are sent to that service.** Maths, pass/fail and scores stay in plain code.

**Groq free plan:** it allows about 8,000 tokens a minute per model. When the limit is hit, the app uses built-in rules for that step.

Without a key the whole workflow still runs, using built-in rules.

## The pages
- **Home**: the hero (the name, lines about how the site works, a 3D stack of sample documents) with buttons to log in as government or as a startup, or see who was chosen. Then the six steps from problem to choice (each opens that step of the transport sample after an officer login) and what gets checked. The **Log in** button at the top has two separate logins, with no email: **Government** (sample: `officer` / `officer123`) opens the problems list; **Startup** (sample: pick a company, password `startup123`, or create an account) opens your company.
- Inside a problem: **1 Problem, 2 Requirements and documents** (edit cards, see the documents startups will be asked for, **Approve and publish**), **3 Applications, 4 Run checks, 5 Evidence, 6 Decision**.
- **Catalogue**: listed products by category, with a search box. A product page shows the price, the specifications with where each value was found, the documents, the company's record badges and which department chose it. Each company has a public page.
- **Startup portal** (after a startup login): the published problems. Pick one, choose one of your listed products (or none), **Start application**, upload each document, type the values and costs, **Submit application**.
- **Recognition**: which department chose which startup. An entry appears when an officer clicks **Mark as final choice**. The 5 entries marked "Sample" come with the demo data.
- **Records**: the mock government tables. Add, edit or delete rows. **Reload sample problems** puts the 5 sample problems back.

## Demo for judges
| Step | Do this | Say this |
| --- | --- | --- |
| 1. Problem | **Post a new problem**, fill the form (or upload a problem document), **Draft requirement cards** | "An officer describes the problem in plain words." |
| 2. Requirements | Change a number, then **Save**, look at the document list, **Approve and publish** | "Each requirement becomes a document the startup must upload." |
| 3. Startup | log in as a startup, **Apply to problems**, open the new problem, **Start application**, type the numbers (for example CIN U72900TN2020PTC101781, DPIIT DIPP152743, GSTIN 33AAPCV6802U1ZE) | "A startup answers a published problem." |
| 3b. Documents | Upload files from `demo_data\startups\TR1\documents`, type the values and costs, **Submit application** | "Submit stays blocked until every required document is there." |
| 4. Checks | Back on the problem, **Run checks** | "Every value is looked for in the document and in the records." |
| 5. Evidence | Open **Transport: sample problem**, tab 5. Click a red result | "1,000 mAh at 450 mA is 2.2 hours, not 24. The other certificate is for a different model." |
| 6. Decision | Pick a startup, write a note, **Mark as final choice** | "The checks suggest. A person decides." |
| 7. Recognition | Open **Recognition** and the **Catalogue** | "The choice is shown publicly; the officer's note is not." |

**Extra:** on the Records page delete a DPIIT row, then run checks on a new problem: that startup shows "Not in our records: needs manual check" (amber).

## Commands
Needs Python 3.11 and Node.js 20 or newer. Run in PowerShell from the project folder.

First time:

    cd backend
    py -3.11 -m venv .venv
    .venv\Scripts\python -m pip install -r requirements.txt
    copy .env.example .env
    cd ..\frontend
    npm install

Backend:

    cd backend
    .venv\Scripts\python -m uvicorn main:app --reload --port 8000

Website (second window):

    cd frontend
    npm run dev

Tests:

    cd backend
    .venv\Scripts\python -m pytest

Put the 5 sample problems back (also done automatically at start):

    cd backend
    .venv\Scripts\python import_demo.py

If you use other ports, set `VITE_API_URL` (for example `http://127.0.0.1:8010`) before starting the website.
