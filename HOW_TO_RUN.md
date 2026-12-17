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
- **Home**: the hero (the name, lines about how the site works, a 3D stack of checked documents) with buttons to post a problem, list a product or see who was chosen. Below it, **Problems (officer)**: the list of problems. **Post a new problem** opens the form.
- Inside a problem: **1 Problem, 2 Requirements and documents** (edit cards, see the documents startups will be asked for, **Approve and publish**), **3 Applications, 4 Run checks, 5 Evidence, 6 Decision**.
- **Catalogue**: listed products by category, with a search box. A product page shows the price, the specifications with where each value was found, the documents, the company's record badges and which department chose it. Each company has a public page.
- **For startups**: register a company or choose one (no login). The dashboard has the company profile and certificate, the products, the problems to apply to, the applications and recognitions. **Add a product** lists the documents buyers in that category ask for; **Publish to catalogue** works when nothing is missing.
- Applying: from the dashboard, **Apply** on a problem, choose the product, **Start application**. Documents, details and price are filled in; add what only this problem asks for, then **Submit application**. (Applying with only a company name is under "Apply without a catalogue product".)
- **Recognition**: which department chose which startup. An entry appears when an officer clicks **Mark as final choice**. The 5 entries marked "Sample" come with the demo data.
- **Records**: the mock government tables. Add, edit or delete rows. **Reload sample problems** puts the 5 sample problems back.
- **Answer key**: the checks on the 5 sample problems compared with the planted problems (20 of 20).

## Demo for judges
| Step | Do this | Say this |
| --- | --- | --- |
| 1. Problem | **Post a new problem**, fill the form (or upload a problem document), **Draft requirement cards** | "An officer describes the problem in plain words." |
| 2. Requirements | Change a number, then **Save**, look at the document list, **Approve and publish** | "Each requirement becomes a document the startup must upload." |
| 3. Startup | **For startups**, **Register company**, type the numbers (for example CIN U72900TN2020PTC101781, DPIIT DIPP152743, GSTIN 33AAPCV6802U1ZE), upload a certificate, **Add a product** (Transport), upload files from `demo_data\startups\TR1\documents`, type the values, **Publish to catalogue** | "A startup registers once and lists a product with the documents that prove it." |
| 3b. Apply | On the dashboard, **Apply** on the new problem, **Start application**, add the missing item, **Submit application** | "The product's documents are filled in. Submit stays blocked until every required document is there." |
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
