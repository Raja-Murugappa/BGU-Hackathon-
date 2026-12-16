The StartupBridge project in this folder (D:\BUI event) is built. Now set it up and run it on my Windows laptop, using this exact tech stack. Fix any errors you find along the way.

## Tech stack (use these versions; do not switch tools)
- Python 3.11 (if only another 3.10+ version is installed, use it and tell me)
- Backend: FastAPI + Uvicorn, Pydantic v2, pandas, pypdf, python-dotenv, pytest
- Frontend: Node.js 20 LTS, React 18 + Vite + Tailwind CSS
- Storage: SQLite (built into Python) or JSON files in `app_data/`
- LLM: optional. Read `LLM_API_KEY` from `.env`; the app must run without it.

## Steps
1. Check what is installed: `python --version`, `node --version`, `npm --version`. If something is missing, stop and tell me exactly what to install, with the official download page.
2. Backend:
   - Create a virtual environment in `backend\.venv` and activate it (Windows: `backend\.venv\Scripts\activate`).
   - Make sure `backend\requirements.txt` lists every package with pinned versions, then run `pip install -r requirements.txt`.
   - Create `backend\.env` from `.env.example`, with `LLM_API_KEY` left empty.
   - Run `pytest` and fix the code until all acceptance tests pass.
   - Start the API: `uvicorn main:app --reload --port 8000` (adjust the module path if it differs). Check that http://localhost:8000/docs opens.
3. Frontend:
   - In `frontend\`, run `npm install`, then `npm run dev`.
   - Make sure the frontend calls the backend at http://localhost:8000 (fix CORS in FastAPI if needed).
   - Check that http://localhost:5173 opens.
4. Smoke test: open the Transport domain, click "Run check", and confirm that TR1 ranks first and TR2, TR3 and TR4 are each caught with a reason. Then open the Answer-key page and report "X of 20 caught".
5. Make it easy to run next time:
   - Create `run_backend.bat` and `run_frontend.bat` (double-click to start each one), plus `run_all.bat`, which opens both in separate windows.
   - Update `HOW_TO_RUN.md` with the exact commands that worked.

## Rules
- Run commands one at a time and read the errors before moving on.
- Don't delete my files or the `demo_data` folder.
- At the end, give me a short summary: what you installed, the test results, the two URLs, and how to start it next time.
