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
3. Reload the website. The badge at the top should say "Groq key set" or "Claude key set".

With a key, the AI turns the problem statement into requirement cards, reads the uploaded documents, judges whether a patent fits and words the reasons. **The problem text and the documents are sent to that service.** Maths, pass/fail and scores stay in plain code.

**Groq free plan:** it allows about 8,000 tokens a minute per model, so upload startups about a minute apart. When the limit is hit, the app waits or uses built-in rules for that file, and the startup's card says "Read by rules".

Without a key the whole workflow still runs, using built-in rules.

## Demo for judges
Before you start: try the whole script once with the same setting (with or without a key) that you will use on stage.

| Step | Do this | Say this |
| --- | --- | --- |
| 1. Problem | On the home page, click the **Transport** chip under "Try an example" (or type your own), then **Convert to requirements** | "An officer describes the problem in plain words." |
| 2. Requirements | Change a number or a priority, add a card if you like, then **Approve as agent goals** | "The officer redesigns the requirements. Each card becomes a goal on the right that an agent must prove." |
| 3. Startups | Upload every file in `sample_uploads\TR1`, then `TR2`, then `TR3` (one startup at a time), then **Send to the agents** | "Startups bring their own documents." |
| 4. Agents | **Run the agents** | "Every startup goes through the same line of agents." |
| 5. Evidence | Show the ranking, then click a red cell in the matrix | "1,000 mAh at 450 mA is 2.2 hours, not 24. The other certificate is for a different model. Every finding shows its file." |
| 6. Decision | Pick a startup and **Record my choice** | "The agents suggest. A human decides." |

**Extra, if there is time**
- Home, **Public safety** under "Ready-made demos", approve and run: one proposal tells the AI to rank it first. It is flagged, not followed.
- **Answer key** (top bar): the findings are compared with the planted problems.

**Pitch line:** "GeM checks that a startup exists. Our agents check that its solution is real and fits the problem."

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

If you use other ports, set `VITE_API_URL` (for example `http://127.0.0.1:8010`) before starting the website.
