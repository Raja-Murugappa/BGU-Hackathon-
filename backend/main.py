"""StartupBridge API. Run from this folder: uvicorn main:app --reload --port 8000"""
from contextlib import asynccontextmanager
from datetime import date
from typing import Literal
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field
import answer_key
import cards as card_tools
import config
import data_loader as data
import db
import import_demo
import portal
import problem_file
import problems
import records
import verify
from agents import domain

@asynccontextmanager
async def lifespan(_app):
    """The 5 sample problems and 20 sample startups are always there."""
    if not import_demo.current():
        import_demo.run()
    yield


app = FastAPI(title="StartupBridge (SAMPLE DATA - FICTIONAL)", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origin_regex=r"http://(localhost|127\.0\.0\.1):\d+",
                   allow_methods=["*"], allow_headers=["*"])
MAX_PROBLEM_FILE = 5 * 1024 * 1024


@app.exception_handler(KeyError)
def not_found(_request, _error):
    return JSONResponse({"detail": "Not found"}, status_code=404)


@app.exception_handler(ValueError)
def refused(_request, error):
    return JSONResponse({"detail": str(error)}, status_code=400)


@app.get("/api/status")
def status():
    return {"ai": config.llm_name() if config.llm_key() else "", "model": config.llm_model(), "as_of": str(config.AS_OF),
            "domains": [{"key": d, "label": domain.LABELS[d]} for d in data.DOMAINS]}


# ---------------- officer: problems ----------------
def summary(problem: dict) -> dict:
    startups = db.rows("startups", problem["id"])
    return {k: problem[k] for k in ("id", "title", "domain", "department", "status", "deadline", "created_at")} | {
        "submitted": sum(s["submitted"] for s in startups), "drafts": sum(not s["submitted"] for s in startups),
        "sample": problem["id"].startswith("demo-")}


@app.get("/api/problems")
def list_problems():
    return [summary(p) for p in sorted(db.rows("problems"), key=lambda p: p["created_at"], reverse=True)]


class NewProblem(BaseModel):
    title: str = Field(min_length=3, max_length=120)
    department: str = Field(default="", max_length=200)
    domain: Literal["agriculture", "education", "public_safety", "transport", "health_care"]
    text: str = Field(min_length=15, max_length=4000)
    budget_inr_3yr: int = Field(gt=0, le=10_000_000_000)
    scale: str = Field(default="", max_length=80)
    patent_rule: Literal["required", "preferred", "not_needed"] = "preferred"
    deadline: str = Field(default="", pattern=r"^(\d{4}-\d{2}-\d{2})?$")


@app.post("/api/problems")
def create_problem(body: NewProblem):
    return problems.view(problems.create(body.model_dump()))


@app.post("/api/problem-text")
def problem_text(file: UploadFile = File(...)):
    """Text of an uploaded problem document. The officer checks it before it is converted to cards."""
    content = file.file.read(MAX_PROBLEM_FILE + 1)
    if len(content) > MAX_PROBLEM_FILE:
        raise HTTPException(400, "The file is larger than 5 MB")
    text = problem_file.text_of(file.filename or "", content)
    return {"text": text[:4000], "cut": len(text) > 4000}


@app.get("/api/problems/{pid}")
def get_problem(pid: str):
    problem = problems.view(problems.load(pid))
    problem["startups"] = [portal.officer_summary(s) for s in db.rows("startups", pid)]
    return problem


@app.delete("/api/problems/{pid}")
def delete_problem(pid: str):
    if pid.startswith("demo-"):
        raise HTTPException(400, "Sample problems cannot be deleted. Use Reset sample data instead.")
    problems.delete(pid)
    return {"ok": True}


class Cards(BaseModel):
    cards: list[card_tools.Card] = Field(max_length=40)


@app.put("/api/problems/{pid}/cards")
def put_cards(pid: str, body: Cards):
    problem = problems.load(pid)
    problems.set_cards(problem, [c.model_dump() for c in body.cards])
    return get_problem(pid)


@app.post("/api/problems/{pid}/publish")
def publish(pid: str):
    problems.publish(problems.load(pid))
    return get_problem(pid)


@app.post("/api/problems/{pid}/run")
def run(pid: str):
    problem = problems.load(pid)
    if problem["status"] != "published":
        raise HTTPException(409, "Approve and publish the requirements first")
    if not any(s["submitted"] for s in db.rows("startups", pid)):
        raise HTTPException(409, "No startup has submitted yet")
    result = verify.check_problem(pid, use_llm=True)
    db.put("results", pid, result, pid)
    problem["choice"] = None
    problems.save(problem)
    return last_run(pid)


@app.get("/api/problems/{pid}/run")
def last_run(pid: str):
    problem = problems.load(pid)
    result = db.get("results", pid)
    if not result:
        raise HTTPException(409, "The checks have not run yet, or something changed since the last run")
    return {**result, "choice": problem["choice"]}


class Choice(BaseModel):
    startup_id: str
    note: str = Field(default="", max_length=1000)


@app.post("/api/problems/{pid}/choice")
def choose(pid: str, body: Choice):
    """The officer makes the final choice. The checks only suggest."""
    result = last_run(pid)
    match = next((r for r in result["results"] if r["startup_id"] == body.startup_id), None)
    if not match:
        raise HTTPException(400, "That startup is not in the results")
    problem = problems.load(pid)
    problem["choice"] = {"startup_id": body.startup_id, "company_name": match["company_name"], "note": body.note,
                         "failed_gates": match["rejected"], "chosen_at": problems.now()}
    problems.save(problem)
    return problem["choice"]


@app.get("/api/problems/{pid}/documents/{sid}/{filename}")
def document(pid: str, sid: str, filename: str):
    startup = portal.load(sid)
    if startup["problem_id"] != pid:
        raise KeyError(sid)
    base = verify.upload_dir(pid, sid).resolve()
    path = (base / filename).resolve()
    if path.parent != base or not path.is_file():
        if filename == "proposal.txt":
            return PlainTextResponse(startup["proposal"])
        raise KeyError(filename)
    media = {".pdf": "application/pdf", ".png": "image/png", ".jpg": "image/jpeg"}.get(path.suffix, "application/octet-stream")
    return FileResponse(path, media_type=media, content_disposition_type="inline", filename=path.name)


# ---------------- startup portal ----------------
@app.get("/api/portal/problems")
def open_problems():
    return [summary(p) | {"text": p["text"], "budget_inr_3yr": p["budget_inr_3yr"]}
            for p in sorted(db.rows("problems"), key=lambda p: p["created_at"], reverse=True) if p["status"] == "published"]


@app.get("/api/portal/problems/{pid}/applications")
def applications(pid: str):
    problems.load(pid)
    return [{"id": s["id"], "company_name": s["company_name"], "submitted": s["submitted"]} for s in db.rows("startups", pid)]


class Applicant(BaseModel):
    company_name: str = Field(min_length=2, max_length=120)


@app.post("/api/portal/problems/{pid}/applications")
def start_application(pid: str, body: Applicant):
    return portal.view(portal.create(problems.load(pid), body.company_name))


@app.get("/api/portal/applications/{sid}")
def get_application(sid: str):
    return portal.view(portal.load(sid))


class CostOnce(BaseModel):
    item: str = Field(min_length=1, max_length=120)
    qty: int = Field(ge=1, le=1_000_000)
    unit_price_inr: int = Field(ge=0, le=10_000_000_000)


class CostYearly(BaseModel):
    item: str = Field(min_length=1, max_length=120)
    amount_inr: int = Field(ge=0, le=10_000_000_000)


class Costs(BaseModel):
    one_time: list[CostOnce] = Field(default=[], max_length=50)
    running_per_year: list[CostYearly] = Field(default=[], max_length=50)


class Application(BaseModel):
    company_name: str = Field(min_length=2, max_length=120)
    details: dict[str, str] = {}
    proposal: str = Field(default="", max_length=20000)
    cost: Costs = Costs()
    values: dict[str, dict[str, str]] = {}


@app.put("/api/portal/applications/{sid}")
def save_application(sid: str, body: Application):
    startup = portal.load(sid)
    portal.editable(startup)
    keys = {k for k, _ in portal.COMPANY_FIELDS}
    slots = {s["key"]: {f["key"] for f in s["fields"]} for s in db.rows("slots", startup["problem_id"])}
    incorporated = body.details.get("incorporated", "").strip()
    if incorporated:
        date.fromisoformat(incorporated)                        # ValueError -> 400
    startup.update(company_name=body.company_name.strip(), proposal=body.proposal, cost=body.cost.model_dump(),
                   details={k: v.strip()[:60] for k, v in body.details.items() if k in keys},
                   values={slot: {k: v.strip()[:80] for k, v in typed.items() if k in slots[slot]}
                           for slot, typed in body.values.items() if slot in slots})
    portal.save(startup)
    return portal.view(startup)


@app.post("/api/portal/applications/{sid}/files/{slot}")
def upload_file(sid: str, slot: str, file: UploadFile = File(...)):
    startup = portal.load(sid)
    portal.add_file(startup, slot, file.file.read(portal.slot_rules.MAX_BYTES + 1))
    return portal.view(startup)


@app.post("/api/portal/applications/{sid}/submit")
def submit(sid: str):
    startup = portal.load(sid)
    portal.submit(startup)
    return portal.view(startup)


@app.delete("/api/portal/applications/{sid}")
def withdraw(sid: str):
    portal.delete(sid)
    return {"ok": True}


# ---------------- admin: records ----------------
@app.get("/api/records")
def record_tables():
    return [{"name": n, "columns": records.columns(n), "rows": records.rows(n)} for n in records.NAMES]


@app.post("/api/records/{name}")
def add_record(name: str, row: dict[str, str]):
    return records.save(name, row)


@app.put("/api/records/{name}/{row_id}")
def edit_record(name: str, row_id: str, row: dict[str, str]):
    return records.save(name, row, row_id)


@app.delete("/api/records/{name}/{row_id}")
def delete_record(name: str, row_id: str):
    records.remove(name, row_id)
    return {"ok": True}


@app.post("/api/demo/reset")
def reset_demo():
    """Loads the 5 sample problems and 20 sample startups again. Records and new problems are kept."""
    import_demo.run()
    return {"ok": True}


@app.get("/api/answer-key")
def answers():
    return answer_key.compare()
