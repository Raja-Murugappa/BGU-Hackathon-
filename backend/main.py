"""StartupBridge API. Run from this folder: uvicorn main:app --reload --port 8000"""
import re
from contextlib import asynccontextmanager
from datetime import date
from typing import Literal
from fastapi import Depends, FastAPI, File, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field
import answer_key
import auth
import cards as card_tools
import config
import data_loader as data
import db
import import_demo
import portal
import problem_file
import problems
import products
import recognition
import records
import sellers
import storage
import verify
from agents import domain, sourcing

@asynccontextmanager
async def lifespan(_app):
    """The 10 sample problems and 61 sample startups are always there."""
    if not import_demo.current():
        import_demo.run()
    auth.seed()
    yield


app = FastAPI(title="StartupBridge (SAMPLE DATA - FICTIONAL)", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origin_regex=r"http://(localhost|127\.0\.0\.1):\d+",
                   allow_methods=["*"], allow_headers=["*"])
MAX_PROBLEM_FILE = 5 * 1024 * 1024
Gov = Depends(auth.government)          # officer-only: put in a route's dependencies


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


# ---------------- logins ----------------
class Login(BaseModel):
    role: Literal["government", "startup"]
    username: str = Field(max_length=60)
    password: str = Field(max_length=500)


class Signup(BaseModel):
    username: str = Field(max_length=60)
    password: str = Field(max_length=500)
    company_name: str = Field(min_length=2, max_length=120)
    about: str = Field(default="", max_length=2000)


@app.post("/api/auth/login")
def log_in(body: Login):
    token, user = auth.login(body.role, body.username, body.password)
    return {"token": token, "user": user}


@app.post("/api/auth/register")
def sign_up(body: Signup):
    """A startup makes its own account and company in one step. Officers are added by the administrator."""
    token, user = auth.register(body.username, body.password, body.company_name.strip(), body.about)
    return {"token": token, "user": user}


@app.get("/api/auth/me")
def me(user: dict = Depends(auth.signed_in)):
    return user


@app.post("/api/auth/logout")
def log_out(request: Request):
    auth.logout(request)
    return {"ok": True}


@app.get("/api/auth/samples")
def sample_logins():
    return auth.samples()


# ---------------- officer: problems ----------------
def summary(problem: dict) -> dict:
    startups = db.rows("startups", problem["id"])
    return {k: problem[k] for k in ("id", "title", "domain", "department", "status", "deadline", "created_at")} | {
        "submitted": sum(s["submitted"] for s in startups), "drafts": sum(not s["submitted"] for s in startups),
        "sample": problem["id"].startswith("demo-")}


@app.get("/api/problems", dependencies=[Gov])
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


@app.post("/api/problems", dependencies=[Gov])
def create_problem(body: NewProblem):
    return problems.view(problems.create(body.model_dump()))


@app.post("/api/problem-text", dependencies=[Gov])
def problem_text(file: UploadFile = File(...)):
    """Text of an uploaded problem document. The officer checks it before it is converted to cards."""
    content = file.file.read(MAX_PROBLEM_FILE + 1)
    if len(content) > MAX_PROBLEM_FILE:
        raise HTTPException(400, "The file is larger than 5 MB")
    text = problem_file.text_of(file.filename or "", content)
    return {"text": text[:4000], "cut": len(text) > 4000}


@app.get("/api/problems/{pid}", dependencies=[Gov])
def get_problem(pid: str):
    problem = problems.view(problems.load(pid))
    problem["startups"] = [portal.officer_summary(s) for s in db.rows("startups", pid)]
    return problem


@app.delete("/api/problems/{pid}", dependencies=[Gov])
def delete_problem(pid: str):
    if pid.startswith("demo-"):
        raise HTTPException(400, "Sample problems cannot be deleted. Use Reset sample data instead.")
    problems.delete(pid)
    return {"ok": True}


class Cards(BaseModel):
    cards: list[card_tools.Card] = Field(max_length=40)


@app.put("/api/problems/{pid}/cards", dependencies=[Gov])
def put_cards(pid: str, body: Cards):
    problem = problems.load(pid)
    problems.set_cards(problem, [c.model_dump() for c in body.cards])
    return get_problem(pid)


@app.post("/api/problems/{pid}/publish", dependencies=[Gov])
def publish(pid: str):
    problems.publish(problems.load(pid))
    return get_problem(pid)


@app.post("/api/problems/{pid}/run", dependencies=[Gov])
def run(pid: str):
    problem = problems.load(pid)
    if problem["status"] != "published":
        raise HTTPException(409, "Approve and publish the requirements first")
    if not any(s["submitted"] for s in db.rows("startups", pid)):
        raise HTTPException(409, "No startup has submitted yet")
    result = verify.check_problem(pid, use_llm=True, include_promises=True)
    db.put("results", pid, result, pid)
    problem["choice"] = None
    problems.save(problem)
    return last_run(pid)


@app.get("/api/problems/{pid}/run", dependencies=[Gov])
def last_run(pid: str):
    problem = problems.load(pid)
    result = db.get("results", pid)
    if not result:
        raise HTTPException(409, "The checks have not run yet, or something changed since the last run")
    checks = {f"{c['startup_id']}:{c['number']}": c for c in db.rows("patent_checks", pid)}
    return {**result, "choice": problem["choice"], "patent_checks": checks}


class PatentCheck(BaseModel):
    """What the officer saw on InPASS. The app never opens or reads that site itself."""
    number: str = Field(min_length=1, max_length=40)
    result: Literal["matches", "does_not_match"]
    officer: str = Field(min_length=2, max_length=80)
    notes: str = Field(default="", max_length=1000)


@app.put("/api/problems/{pid}/patent-checks/{sid}", dependencies=[Gov])
def patent_check(pid: str, sid: str, body: PatentCheck):
    if not any(r["startup_id"] == sid for r in last_run(pid)["results"]):
        raise KeyError(sid)
    check = {**body.model_dump(), "startup_id": sid, "checked_at": problems.now()}
    db.put("patent_checks", f"{pid}:{sid}:{body.number}", check, pid)
    return check


@app.get("/api/problems/{pid}/suppliers")
def suppliers(pid: str):
    """Catalogue products that may fit this problem, each already put through the application checks.
    Only a suggestion for the officer: nothing is sent to the suppliers."""
    problems.load(pid)
    return sourcing.search(pid)


class Choice(BaseModel):
    startup_id: str
    note: str = Field(default="", max_length=1000)


@app.post("/api/problems/{pid}/choice", dependencies=[Gov])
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
    recognition.record(problem, portal.load(body.startup_id), problem["choice"]["chosen_at"])
    return problem["choice"]


@app.get("/api/problems/{pid}/documents/{sid}/{filename}")
def document(pid: str, sid: str, filename: str, user: dict = Depends(auth.signed_in)):
    startup = portal.load(sid)
    if startup["problem_id"] != pid:
        raise KeyError(sid)
    if user["role"] != "government" and not auth.owns(user, startup.get("seller_id", "")):
        raise HTTPException(403, "These documents belong to another company")
    try:
        path = storage.path(startup, filename)
    except KeyError:
        if filename == "proposal.txt":
            return PlainTextResponse(startup["proposal"])
        raise
    return send(path)


def send(path):
    """A stored file, shown in the browser (PDF or picture)."""
    media = storage.MEDIA.get(path.suffix, "application/octet-stream")
    return FileResponse(path, media_type=media, content_disposition_type="inline", filename=path.name)


# ---------------- startup portal ----------------
@app.get("/api/portal/problems")
def open_problems():
    return [summary(p) | {"text": p["text"], "budget_inr_3yr": p["budget_inr_3yr"]}
            for p in sorted(db.rows("problems"), key=lambda p: p["created_at"], reverse=True) if p["status"] == "published"]


@app.get("/api/portal/problems/{pid}/applications")
def applications(pid: str, user: dict = Depends(auth.startup)):
    """The signed-in company's own applications for this problem."""
    problems.load(pid)
    return [{"id": s["id"], "company_name": s["company_name"], "submitted": s["submitted"]}
            for s in db.rows("startups", pid) if s.get("seller_id") == user["seller_id"]]


class Applicant(BaseModel):
    """The company is the one signed in. It may start from one of its listed products, which fills in the documents and price."""
    product_id: str = ""


@app.post("/api/portal/problems/{pid}/applications")
def start_application(pid: str, body: Applicant, user: dict = Depends(auth.startup)):
    problem, seller = problems.load(pid), sellers.load(user["seller_id"])
    if body.product_id:
        product = products.load(body.product_id)
        if product["seller_id"] != seller["id"]:
            raise HTTPException(403, "That product belongs to another company")
        if product["status"] != "listed":
            raise ValueError("Publish the product in the catalogue first")
        return portal.view(portal.create(problem, seller=seller, product=product))
    started = portal.create(problem, seller["company_name"])
    started["seller_id"] = seller["id"]
    portal.save(started)
    return portal.view(started)


def own_application(sid: str, user: dict) -> dict:
    """An application of the signed-in company."""
    startup = portal.load(sid)
    if not auth.owns(user, startup.get("seller_id", "")):
        raise HTTPException(403, "This application belongs to another company")
    return startup


@app.get("/api/portal/applications/{sid}")
def get_application(sid: str, user: dict = Depends(auth.signed_in)):
    """The company that wrote it, or an officer reading it."""
    return portal.view(portal.load(sid) if user["role"] == "government" else own_application(sid, user))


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
def save_application(sid: str, body: Application, user: dict = Depends(auth.startup)):
    startup = own_application(sid, user)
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
def upload_file(sid: str, slot: str, file: UploadFile = File(...), user: dict = Depends(auth.startup)):
    startup = own_application(sid, user)
    portal.add_file(startup, slot, file.file.read(portal.slot_rules.MAX_BYTES + 1))
    return portal.view(startup)


@app.post("/api/portal/applications/{sid}/submit")
def submit(sid: str, user: dict = Depends(auth.startup)):
    startup = own_application(sid, user)
    portal.submit(startup)
    return portal.view(startup)


@app.delete("/api/portal/applications/{sid}")
def withdraw(sid: str, user: dict = Depends(auth.startup)):
    own_application(sid, user)
    portal.delete(sid)
    return {"ok": True}


# ---------------- companies, products and the catalogue ----------------
class CompanyForm(BaseModel):
    company_name: str = Field(min_length=2, max_length=120)
    details: dict[str, str] = {}
    about: str = Field(default="", max_length=2000)


def company_page(seller: dict, user: dict | None = None) -> dict:
    """The company page. Its own login also sees the unlisted products and the applications; everyone else sees neither."""
    mine = auth.owns(user, seller["id"])
    return {**sellers.view(seller),
            "products": [products.card(p, seller) for p in products.of_seller(seller["id"]) if mine or p["status"] == "listed"],
            "applications": portal.of_seller(seller["id"]) if mine else [], "recognitions": recognition.of_seller(seller["id"])}


def own_seller(cid: str, user: dict) -> dict:
    if not auth.owns(user, cid):
        raise HTTPException(403, "This is another company's page")
    return sellers.load(cid)


def own_product(pid: str, user: dict) -> dict:
    product = products.load(pid)
    if not auth.owns(user, product["seller_id"]):
        raise HTTPException(403, "This product belongs to another company")
    return product


@app.get("/api/sellers")
def list_sellers():
    rows = [sellers.card(s) | {"products": len(products.of_seller(s["id"]))} for s in db.rows("sellers")]
    return sorted(rows, key=lambda s: (s["sample"], s["company_name"]))


@app.get("/api/sellers/{cid}")
def get_seller(cid: str, request: Request):
    return company_page(sellers.load(cid), auth.current(request))


@app.put("/api/sellers/{cid}")
def edit_seller(cid: str, body: CompanyForm, user: dict = Depends(auth.startup)):
    return company_page(sellers.update(own_seller(cid, user), body.model_dump()), user)


@app.post("/api/sellers/{cid}/certificate")
def upload_certificate(cid: str, file: UploadFile = File(...), user: dict = Depends(auth.startup)):
    seller = own_seller(cid, user)
    sellers.add_certificate(seller, file.file.read(portal.slot_rules.MAX_BYTES + 1))
    return company_page(seller, user)


class NewProduct(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    category: str


class ProductForm(NewProduct):
    summary: str = Field(default="", max_length=3000)
    unit: str = Field(default="per unit", max_length=30)
    price_item: str = Field(default="", max_length=120)
    delivery_area: str = Field(default="", max_length=200)
    unit_price_inr: int = Field(default=0, ge=0, le=10_000_000_000)
    running_cost_per_year_inr: int = Field(default=0, ge=0, le=10_000_000_000)
    warranty_months: int = Field(default=0, ge=0, le=600)
    lead_time_days: int = Field(default=0, ge=0, le=3650)
    values: dict[str, dict[str, str]] = {}


@app.post("/api/sellers/{cid}/products")
def add_product(cid: str, body: NewProduct, user: dict = Depends(auth.startup)):
    return products.view(products.create(own_seller(cid, user), body.model_dump()))


@app.get("/api/products/{pid}")
def get_product(pid: str, request: Request):
    product = products.load(pid)
    if product["status"] != "listed" and not auth.owns(auth.current(request), product["seller_id"]):
        raise KeyError(pid)                          # a product that is not in the catalogue is only seen by its company
    return products.view(product)


@app.put("/api/products/{pid}")
def edit_product(pid: str, body: ProductForm, user: dict = Depends(auth.startup)):
    return products.view(products.update(own_product(pid, user), body.model_dump()))


@app.delete("/api/products/{pid}")
def delete_product(pid: str, user: dict = Depends(auth.startup)):
    products.delete(own_product(pid, user))
    return {"ok": True}


@app.post("/api/products/{pid}/files/{slot}")
def upload_product_file(pid: str, slot: str, file: UploadFile = File(...), user: dict = Depends(auth.startup)):
    product = own_product(pid, user)
    products.add_file(product, slot, file.file.read(portal.slot_rules.MAX_BYTES + 1))
    return products.view(product)


@app.post("/api/products/{pid}/photos")
def upload_photo(pid: str, file: UploadFile = File(...), user: dict = Depends(auth.startup)):
    product = own_product(pid, user)
    products.add_photo(product, file.file.read(products.PHOTO_BYTES + 1))
    return products.view(product)


@app.delete("/api/products/{pid}/photos/{index}")
def delete_photo(pid: str, index: int, user: dict = Depends(auth.startup)):
    product = own_product(pid, user)
    products.remove_photo(product, index)
    return products.view(product)


@app.post("/api/products/{pid}/publish")
def publish_product(pid: str, user: dict = Depends(auth.startup)):
    product = own_product(pid, user)
    products.publish(product)
    return products.view(product)


@app.post("/api/products/{pid}/unpublish")
def unpublish_product(pid: str, user: dict = Depends(auth.startup)):
    product = own_product(pid, user)
    products.unpublish(product)
    return products.view(product)


@app.get("/api/catalogue")
def catalogue():
    return products.listing()


@app.get("/api/catalogue/files/{owner}/{filename}")
def catalogue_file(owner: str, filename: str):
    item = products.load(owner) if owner.startswith("P") else sellers.load(owner)
    return send(storage.path(item, filename))


@app.get("/api/recognitions")
def recognitions():
    """Which department chose which startup, with the result of the checks when there is one."""
    out = []
    for row in recognition.rows():
        product = db.get("products", row["product_id"]) or {}
        text = (db.get("problems", row["problem_id"]) or {}).get("text", "")
        run = db.get("results", row["problem_id"])
        result = next((r for r in run["results"] if r["startup_id"] == row["startup_id"]), None) if run else None
        out.append({**row, "need": re.split(r"(?<=[.!?])\s", text.strip(), maxsplit=1)[0][:240],
                    "photo": (product.get("photos") or [""])[0], "category_label": domain.LABELS.get(row["domain"], ""),
                    "passed": None if result is None else not result["rejected"],
                    "verified_claims": result["verified_claims"] if result else None, "claims": result["claims"] if result else None})
    return out


# ---------------- admin: records ----------------
@app.get("/api/records", dependencies=[Gov])
def record_tables():
    return [{"name": n, "columns": records.columns(n), "rows": records.rows(n)} for n in records.NAMES]


@app.post("/api/records/{name}", dependencies=[Gov])
def add_record(name: str, row: dict[str, str]):
    return records.save(name, row)


@app.put("/api/records/{name}/{row_id}", dependencies=[Gov])
def edit_record(name: str, row_id: str, row: dict[str, str]):
    return records.save(name, row, row_id)


@app.delete("/api/records/{name}/{row_id}", dependencies=[Gov])
def delete_record(name: str, row_id: str):
    records.remove(name, row_id)
    return {"ok": True}


@app.post("/api/demo/reset", dependencies=[Gov])
def reset_demo():
    """Loads the 10 sample problems and 61 sample startups again. Records and new problems are kept."""
    import_demo.run()
    auth.seed()
    return {"ok": True}


@app.get("/api/answer-key", dependencies=[Gov])
def answers():
    return answer_key.compare()
