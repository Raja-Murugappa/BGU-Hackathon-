"""StartupBridge API. Run from this folder: uvicorn main:app --reload --port 8000"""
import json
import re
from pathlib import Path
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field
import answer_key
import cards as card_tools
import config
import data_loader as data
import problem_file
import projects
from agents import domain
from orchestrator import evaluate

app = FastAPI(title="StartupBridge (SAMPLE DATA - FICTIONAL)")
app.add_middleware(CORSMiddleware, allow_origin_regex=r"http://(localhost|127\.0\.0\.1):\d+",
                   allow_methods=["*"], allow_headers=["*"])

ALLOWED = {".pdf", ".txt", ".md", ".json"}
MAX_FILES, MAX_BYTES = 30, 5 * 1024 * 1024


@app.exception_handler(KeyError)
def not_found(_request, _error):
    return JSONResponse({"detail": "Not found"}, status_code=404)


def view(project: dict) -> dict:
    """A project plus what the screens need: agent goals and startup summaries."""
    return {**project, "goals": card_tools.agent_goals(project["cards"]),
            "startups": [projects.startup_summary(project, e) for e in project["startups"]],
            "has_run": projects.run_path(project["id"]).exists()}


@app.get("/api/status")
def status():
    return {"ai": config.llm_name() if config.llm_key() else "", "model": config.llm_model(), "as_of": str(config.AS_OF)}


@app.get("/api/samples")
def samples():
    out = []
    for name in data.DOMAINS:
        p = data.load_problem(name)
        out.append({"domain": name, "label": domain.LABELS[name], "department": p["department"], "text": p["posted_text"]})
    return out


@app.get("/api/projects")
def list_projects():
    return [{"id": p["id"], "title": p["title"], "department": p["department"], "created_at": p["created_at"],
             "startups": len(p["startups"]), "approved": bool(p["approved_at"])} for p in projects.all_projects()]


@app.post("/api/problem-text")
def problem_text(file: UploadFile = File(...)):
    """Text of an uploaded problem document. The officer checks it before it is converted to cards."""
    content = file.file.read(MAX_BYTES + 1)
    if len(content) > MAX_BYTES:
        raise HTTPException(400, "The file is larger than 5 MB")
    try:
        text = problem_file.text_of(file.filename or "", content)
    except ValueError as error:
        raise HTTPException(400, str(error))
    return {"text": text[:4000], "cut": len(text) > 4000}


class Problem(BaseModel):
    text: str = Field(min_length=15, max_length=4000)
    department: str = Field(default="", max_length=200)


@app.post("/api/projects")
def create_project(body: Problem):
    return view(projects.create(body.text, body.department))


class Sample(BaseModel):
    domain: str


@app.post("/api/projects/sample")
def create_sample(body: Sample):
    if body.domain not in data.DOMAINS:
        raise HTTPException(404, "Unknown sample")
    return view(projects.create_from_sample(body.domain))


@app.get("/api/projects/{pid}")
def get_project(pid: str):
    return view(projects.load(pid))


@app.delete("/api/projects/{pid}")
def delete_project(pid: str):
    projects.delete(pid)
    return {"ok": True}


@app.post("/api/projects/{pid}/analyse")
def analyse(pid: str, body: Problem):
    """Make the cards again from an edited problem statement."""
    project = projects.load(pid)
    if project["sample_domain"]:        # its startups stay, but are now read from their documents
        for entry in project["startups"]:
            entry["source"] = "read"
    projects.apply_analysis(project, body.text, body.department)
    # Only startups never read yet; the others are re-read once, when the edited cards are approved.
    projects.read_all(project, [e for e in project["startups"] if "data" not in e])
    projects.save(project)
    return view(project)


class Cards(BaseModel):
    cards: list[card_tools.Card] = Field(max_length=40)


@app.put("/api/projects/{pid}/cards")
def put_cards(pid: str, body: Cards):
    project = projects.load(pid)
    projects.set_cards(project, [c.model_dump() for c in body.cards])
    projects.save(project)
    return view(project)


@app.post("/api/projects/{pid}/approve")
def approve(pid: str):
    project = projects.load(pid)
    project["approved_at"] = projects.now()
    projects.read_all(project, project["startups"])
    projects.save(project, changes_results=False)
    return view(project)


@app.post("/api/projects/{pid}/startups")
def upload(pid: str, files: list[UploadFile] = File(...), company_name: str = Form("")):
    project = projects.load(pid)
    if len(files) > MAX_FILES:
        raise HTTPException(400, f"At most {MAX_FILES} files for one startup")
    saved = {}
    for item in files:
        name = re.sub(r"[^A-Za-z0-9._ -]", "_", Path(item.filename or "").name).strip(". ")[-80:]
        if Path(name).suffix.lower() not in ALLOWED:
            raise HTTPException(400, f"{item.filename}: only PDF, TXT, MD or JSON files are accepted")
        content = item.file.read(MAX_BYTES + 1)
        if len(content) > MAX_BYTES:
            raise HTTPException(400, f"{item.filename} is larger than 5 MB")
        saved[name] = content
    try:
        projects.add_upload(project, saved, company_name[:120])
    except ValueError as error:
        raise HTTPException(400, str(error))
    return view(project)


@app.post("/api/projects/{pid}/sample-startups")
def add_samples(pid: str, body: Sample):
    if body.domain not in data.DOMAINS:
        raise HTTPException(404, "Unknown sample")
    project = projects.load(pid)
    projects.add_samples(project, body.domain)
    return view(project)


class Details(BaseModel):
    company_name: str = Field(min_length=2, max_length=120)
    cin: str = Field(default="", max_length=30)
    dpiit_no: str = Field(default="", max_length=30)
    gstin: str = Field(default="", max_length=20)
    incorporated: str = Field(default="", pattern=r"^(\d{4}-\d{2}-\d{2})?$")


@app.put("/api/projects/{pid}/startups/{sid}")
def edit_startup(pid: str, sid: str, body: Details):
    project = projects.load(pid)
    entry = projects.find_entry(project, sid)
    entry["overrides"] = {k: v.strip() for k, v in body.model_dump().items()}
    projects.save(project)
    return view(project)


@app.delete("/api/projects/{pid}/startups/{sid}")
def delete_startup(pid: str, sid: str):
    project = projects.load(pid)
    projects.remove_startup(project, sid)
    return view(project)


@app.post("/api/projects/{pid}/run")
def run(pid: str):
    project = projects.load(pid)
    if not project["approved_at"]:
        raise HTTPException(409, "Approve the requirements first")
    if not project["startups"]:
        raise HTTPException(409, "Add at least one startup first")
    projects.read_all(project, project["startups"])
    cards = projects.agent_cards(project)
    problem = {"posted_text": project["text"], "budget_inr_3yr": project["budget_inr_3yr"], "cards": cards}
    startups = [projects.startup_for_agents(project, e) for e in project["startups"]]
    result = evaluate(problem, cards, startups, use_llm=True)
    projects.save(project)
    projects.run_path(pid).write_text(json.dumps(result), encoding="utf-8")
    return result


@app.get("/api/projects/{pid}/run")
def last_run(pid: str):
    project = projects.load(pid)
    path = projects.run_path(pid)
    if not path.exists():
        raise HTTPException(409, "The agents have not run yet (or something changed since)")
    return {**json.loads(path.read_text(encoding="utf-8")), "choice": project["choice"]}


class Choice(BaseModel):
    startup_id: str
    note: str = Field(default="", max_length=1000)


@app.post("/api/projects/{pid}/choice")
def choose(pid: str, body: Choice):
    """The human officer makes the final choice. The agents only suggest."""
    result = last_run(pid)
    match = next((r for r in result["results"] if r["startup_id"] == body.startup_id), None)
    if not match:
        raise HTTPException(400, "That startup is not in the results")
    project = projects.load(pid)
    project["choice"] = {"startup_id": body.startup_id, "company_name": match["company_name"], "note": body.note,
                         "failed_gates": match["rejected"], "chosen_at": projects.now()}
    projects.save(project, changes_results=False)
    return project["choice"]


@app.get("/api/projects/{pid}/documents/{sid}/{filename}")
def document(pid: str, sid: str, filename: str):
    project = projects.load(pid)
    entry = projects.find_entry(project, sid)
    base = (config.DATA / "startups" / entry["demo_id"] / "documents" if entry.get("demo_id")
            else projects.folder(pid) / "uploads" / sid).resolve()
    path = (base / filename).resolve()
    if path.suffix.lower() == ".pdf" and path.parent == base and path.is_file():
        return FileResponse(path, media_type="application/pdf", content_disposition_type="inline", filename=path.name)
    return PlainTextResponse(projects.files_of(project, entry)[filename])


@app.get("/api/answer-key")
def answers():
    return answer_key.compare()
