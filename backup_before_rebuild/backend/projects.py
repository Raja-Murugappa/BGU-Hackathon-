"""A "project" is one problem going through the workflow. Saved as JSON under app_data/projects/."""
import hashlib
import json
import re
import shutil
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import cards as card_tools
import config
import data_loader as data
from agents import clarifier, domain, reader, requirement

ELIGIBILITY_FROM = "agriculture"          # every sample problem has the same 5 eligibility cards
DETAILS = ["company_name", "cin", "dpiit_no", "gstin", "incorporated"]


def now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def folder(pid: str):
    if not re.fullmatch(r"p\d+", pid):
        raise KeyError(pid)
    return config.APP_DATA / "projects" / pid


def run_path(pid: str):
    return folder(pid) / "run.json"


def find_entry(project: dict, sid: str) -> dict:
    entry = next((e for e in project["startups"] if e["id"] == sid), None)
    if not entry:
        raise KeyError(sid)
    return entry


def load(pid: str) -> dict:
    path = folder(pid) / "project.json"
    if not path.exists():
        raise KeyError(pid)
    return json.loads(path.read_text(encoding="utf-8"))


def save(project: dict, changes_results: bool = True):
    target = folder(project["id"])
    target.mkdir(parents=True, exist_ok=True)
    if changes_results:                    # old results no longer match the project
        run_path(project["id"]).unlink(missing_ok=True)
        project["choice"] = None
    (target / "project.json").write_text(json.dumps(project, indent=1), encoding="utf-8")


def all_projects() -> list[dict]:
    paths = (config.APP_DATA / "projects").glob("p*/project.json")
    return sorted((json.loads(p.read_text(encoding="utf-8")) for p in paths), key=lambda p: p["created_at"], reverse=True)


def delete(pid: str):
    load(pid)
    shutil.rmtree(folder(pid))


# ---------------- requirement cards ----------------
def eligibility_cards() -> list[dict]:
    return [card_tools.from_problem_card(c) for c in data.load_problem(ELIGIBILITY_FROM)["cards"]
            if c["type"] == "eligibility"]


def set_cards(project: dict, cards: list[dict]):
    """Eligibility gates are fixed. Other cards keep their ID; new ones get a number never used before."""
    seen, out = set(), eligibility_cards()
    for item in cards:
        if item["kind"] == "eligibility":
            continue
        if not re.fullmatch(r"R-\d{2,3}", item.get("id", "")) or item["id"] in seen:
            item = {**item, "id": f"R-{project['next_id']:02d}"}
        seen.add(item["id"])
        project["next_id"] = max(project["next_id"], int(item["id"][2:]) + 1)
        out.append(item)
    project["cards"] = out
    project["budget_inr_3yr"] = card_tools.budget_of(out)
    project["approved_at"] = None


def apply_analysis(project: dict, text: str, department: str):
    result = requirement.analyse(text)
    project.update(text=text, department=department or "Government department", title=result["title"],
                   domain=result["domain"], scale=result["scale"], questions=result["questions"],
                   engine=result["engine"], engine_note=result["engine_note"], sample_domain=None)
    set_cards(project, result["cards"])
    project["budget_inr_3yr"] = result["budget_inr_3yr"]


def _blank() -> dict:
    return {"id": f"p{time.time_ns() // 1_000_000}", "created_at": now(), "next_id": 1, "cards": [], "startups": [],
            "approved_at": None, "choice": None}


def create(text: str, department: str) -> dict:
    project = _blank()
    apply_analysis(project, text, department)
    save(project)
    return project


def create_from_sample(name: str) -> dict:
    problem = data.load_problem(name)
    project = _blank()
    project.update(title=f"{domain.LABELS[name]}: sample problem", department=problem["department"],
                   text=problem["posted_text"], domain=name, sample_domain=name, scale=problem.get("scale", ""),
                   questions=clarifier.run(problem), engine="sample", engine_note="")
    set_cards(project, [card_tools.from_problem_card(c) for c in problem["cards"]])
    project["budget_inr_3yr"] = problem["budget_inr_3yr"]
    project["startups"] = [{"id": i, "source": "sample", "demo_id": i, "overrides": {}}
                           for i in data.startup_ids(problem["problem_id"])]
    save(project)
    return project


def agent_cards(project: dict) -> list[dict]:
    return [card_tools.to_agent_card(c) for c in project["cards"]]


# ---------------- startups ----------------
def _signature(card: dict) -> tuple:
    metrics = tuple(sorted(c["metric"] for c in card["conditions"]))
    return card["kind"], metrics, card["licence_type"], "" if metrics or card["kind"] != "document" else card["text"]


def _reading_key(project: dict) -> str:
    """Changes when the officer changes WHAT to look for, not just a threshold."""
    parts = [(c["id"], c["text"], _signature(c)) for c in project["cards"] if c["kind"] not in ("eligibility", "budget")]
    return hashlib.sha1(json.dumps(parts).encode()).hexdigest()


def files_of(project: dict, entry: dict) -> dict:
    """{filename: text} of an uploaded startup, or of a sample used like an upload."""
    if entry.get("demo_id"):
        sample = data.load_startup(entry["demo_id"])
        return {**sample["documents"], "proposal.txt": sample["proposal"],
                "application_form.txt": reader.application_form(sample)}
    paths = sorted((folder(project["id"]) / "uploads" / entry["id"]).iterdir())
    return {p.name: _text_of(p) for p in paths}


def _text_of(path) -> str:
    if path.suffix.lower() == ".pdf":
        return data.pdf_text(str(path))
    text = path.read_text(encoding="utf-8", errors="replace")
    if path.name.lower() == "submission.json":      # the demo_data form of an application: read it as one
        try:
            return reader.application_form(json.loads(text))
        except (ValueError, KeyError, TypeError, AttributeError):
            pass
    return text


def _read(project: dict, entry: dict, typed_name: str = ""):
    result = reader.read(files_of(project, entry), agent_cards(project), typed_name or entry.get("typed_name", ""))
    result.pop("documents")
    entry.update(data=result, read_key=_reading_key(project))


def read_all(project: dict, entries: list[dict]):
    """(Re)read every startup whose reading is missing or out of date."""
    key = _reading_key(project)
    stale = [e for e in entries if e["source"] == "read" and e.get("read_key") != key]
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda e: _read(project, e), stale))


def startup_for_agents(project: dict, entry: dict, files: dict | None = None) -> dict:
    if entry["source"] == "sample":
        startup = dict(data.load_startup(entry["demo_id"]))
        original = {c["id"]: _signature(card_tools.from_problem_card(c))
                    for c in data.load_problem(project["sample_domain"])["cards"]}
        changed = [c for c in project["cards"] if original.get(c["id"]) != _signature(c)]
        answers = {k: v for k, v in startup["answers"].items() if k not in {c["id"] for c in changed}}
        # Cards the officer added or redesigned are looked for in the startup's documents.
        answers.update(reader.answers_by_rules([card_tools.to_agent_card(c) for c in changed],
                                               reader.application_form(startup), startup["proposal"], startup["documents"]))
        startup["answers"] = answers
    else:
        evidence = reader.split_files(files or files_of(project, entry))[2]
        startup = {**entry["data"], "documents": evidence}
    startup.update(startup_id=entry["id"], **entry["overrides"])
    return startup


def startup_summary(project: dict, entry: dict) -> dict:
    """What the officer sees on the review screen."""
    files = files_of(project, entry)
    startup = startup_for_agents(project, entry, files)
    return {"id": entry["id"], "source": entry["source"], "demo_id": entry.get("demo_id"),
            "details": {k: startup.get(k, "") for k in DETAILS},
            "answers": [{"card_id": k, "claim": v["claim"], "files": v["evidence_files"]}
                        for k, v in sorted(startup["answers"].items())],
            "cost_lines": len(startup["cost_sheet"].get("one_time", [])) + len(startup["cost_sheet"].get("running_per_year", [])),
            "files": list(files), "engine": startup.get("engine", "sample"),
            "note": startup.get("note", ""), "warnings": startup.get("warnings", [])}


def _next_upload_id(project: dict) -> str:
    used = [int(e["id"][1:]) for e in project["startups"] if re.fullmatch(r"U\d+", e["id"])]
    return f"U{max(used, default=0) + 1}"


def add_upload(project: dict, files: dict, typed_name: str) -> dict:
    """files = {safe filename: bytes}."""
    entry = {"id": _next_upload_id(project), "source": "read", "typed_name": typed_name.strip(), "overrides": {}}
    target = folder(project["id"]) / "uploads" / entry["id"]
    shutil.rmtree(target, ignore_errors=True)
    target.mkdir(parents=True)
    for name, content in files.items():
        (target / name).write_bytes(content)
    _read(project, entry)
    if not entry["data"]["company_name"]:
        shutil.rmtree(target)
        raise ValueError("Could not find the company name in these files. Type it in the company name box.")
    project["startups"].append(entry)
    save(project)
    return entry


def add_samples(project: dict, name: str):
    ids = data.startup_ids(data.load_problem(name)["problem_id"])
    have = {e.get("demo_id") for e in project["startups"]}
    new = [{"id": i, "source": "read", "demo_id": i, "overrides": {}} for i in ids if i not in have]
    read_all(project, new)
    project["startups"] += new
    save(project)


def remove_startup(project: dict, sid: str):
    entry = find_entry(project, sid)
    project["startups"].remove(entry)
    if not entry.get("demo_id"):
        shutil.rmtree(folder(project["id"]) / "uploads" / sid, ignore_errors=True)
    save(project)
