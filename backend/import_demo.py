"""Loads demo_data (10 problems, 61 startups) into the database and the document slots. demo_data is only read.
Each sample startup also gets a company profile and one catalogue product built from its own documents, and the
5 clean startups are shown as chosen by their (fictional) departments on the Recognition page.
Run again to reset the demo:  python import_demo.py"""
import csv
import json
import pandas as pd
import cards as card_tools
import config
import data_loader as data
import db
import portal
import problems
import products
import recognition
import records
import sellers
import slots
import storage
import verify

VERSION = 11      # raise when the import changes, so old databases are imported again
SAMPLE_DATE = "2026-01-01T00:00:00"
CHOSEN_DATE = "2026-12-01T10:00:00"
# Product names written from each sample startup's proposal and datasheet (all fictional).
FIRST_TWENTY = {f"{p}{i}" for p in ("AG", "ED", "PS", "TR", "HC") for i in range(1, 5)}
PRODUCT_NAMES = {
    "AG1": "Soil moisture node with Tamil SMS alerts", "AG2": "GSM soil sensor with Tamil and English app",
    "AG3": "Precision soil moisture sensor", "AG4": "Soil sensor kit with cloud analytics",
    "ED1": "Offline Tamil reading app with audio", "ED2": "Reading app for primary classes",
    "ED3": "Reading practice app", "ED4": "Early reading app",
    "HC1": "RadiAI-TB v3 chest X-ray TB screening", "HC2": "LungCheck 2 TB screening AI",
    "HC3": "MedVision TB X-ray screening", "HC4": "ScanSaathi TB screening",
    "PS1": "Bus stand video analytics with operator review", "PS2": "Crowd and object detection analytics",
    "PS3": "Cloud video analytics for public places", "PS4": "Public safety alert system",
    "TR1": "BT-140X GPS tracker with panic button", "TR2": "RS-10 bus GPS tracker",
    "TR3": "SR-200 bus tracker", "TR4": "MW-5 vehicle tracker",
    "AG5": "Cauvery soil node with Tamil SMS", "AG6": "Paddy field moisture sensor kit",
    "AG7": "Vaigai smart irrigation sensor", "AG8": "Nilgiri crop moisture sensor",
    "HC5": "MediScan-TB 2 chest X-ray screening", "HC6": "ChestCare TB Pro",
    "HC7": "PulmoVision TB 3 screening", "HC8": "XrayWise TB screening",
    "PS5": "Marina Vision 3 bus stand analytics", "PS6": "SafeWatch 2 crowd and bag alerts",
    "PS7": "Sentinel AI 4 video analytics", "PS8": "CityEye 1 video analytics",
    "TR5": "KF-140 bus GPS tracker", "TR6": "PT-140 Plus bus tracker",
    "TR7": "RS-140A bus tracker", "TR8": "TL-140 bus tracker",
    "TR9": "VT-140 bus GPS tracker",
    "ED5": "Tholkappiyam offline Tamil reader", "ED6": "Aksharam reading app for classes 1-5",
    "ED7": "Kalvi Kathai reading stories", "ED8": "Vaasippu reading app",
}


def current() -> bool:
    return (db.get("registry", "demo:version") or {}).get("version") == VERSION


def typed_from_documents(values: dict, texts: dict, domain: str) -> dict:
    """The details the sample startup typed, plus each detail the product checklist asks for that the same document
    states, read the way the checks read it. Nothing is made up: what the documents do not state stays empty."""
    out = {slot: dict(typed) for slot, typed in values.items() if slot != sellers.CERTIFICATE}
    for slot in products.checklist(domain):
        for field in slot["fields"]:
            if field["key"] not in out.get(slot["key"], {}):
                value = verify.stated(texts.get(slot["key"], ""), field["key"])[:80]
                if value:
                    out.setdefault(slot["key"], {})[field["key"]] = value
    return out


def catalogue_entry(sent: dict, folder, domain: str, values: dict, texts: dict) -> tuple[dict, dict]:
    """The sample startup's company profile and its one product, both from its own submission and documents."""
    sid = sent["startup_id"]
    summary = "\n".join((folder / "proposal.txt").read_text(encoding="utf-8").splitlines()[1:]).strip()
    seller = {"id": f"C{sid}", "company_name": sent["company_name"], "about": summary, "sample": True,
              "details": {k: sent.get(k, "") for k, _ in portal.COMPANY_FIELDS}, "created_at": SAMPLE_DATE}
    storage.remove(seller)
    sellers.save(seller)
    sheet = sent["cost_sheet"]
    first = (sheet.get("one_time") or [{}])[0]
    product = {"id": f"P{sid}", "seller_id": seller["id"], "name": PRODUCT_NAMES[sid], "category": domain,
               "summary": summary, "unit": "per unit", "price_item": first.get("item", ""), "delivery_area": "",
               "unit_price_inr": first.get("unit_price_inr", 0),
               "running_cost_per_year_inr": sum(i["amount_inr"] for i in sheet.get("running_per_year", [])),
               "warranty_months": 0, "lead_time_days": 0, "photos": [], "status": "listed", "sample": True,
               "values": typed_from_documents(values, texts, domain), "created_at": SAMPLE_DATE}
    storage.remove(product)
    products.save(product)
    for pdf in sorted((folder / "documents").glob("*.pdf")):
        if pdf.stem != "patent_status" or sent["startup_id"] != "AG2":      # not a certificate AG2 does not own
            storage.store(product, pdf.stem, pdf.name, pdf.read_bytes())
    return seller, product


def add_new_startup_records():
    """The registry rows of the startups added after the first demo (numbers 5 and up), for databases made earlier."""
    sent = [json.loads((f / "submission.json").read_text(encoding="utf-8"))
            for f in sorted((config.DATA / "startups").iterdir()) if f.name not in FIRST_TWENTY | {"CVR"}]
    names = {s["company_name"] for s in sent}
    for registry, column, key in [("companies", "cin", "cin"), ("dpiit", "dpiit_no", "dpiit_no"),
                                  ("gst", "gstin", "gstin"), ("udyam", "udyam_no", "udyam_no")]:
        records.add_missing(registry, column, [s[key] for s in sent])
    frame = pd.read_csv(config.DATA / "registries" / "licences.csv", dtype=str).fillna("")
    records.add_missing("licences", "licence_no", list(frame[frame["holder"].isin(names)]["licence_no"]))


def refresh_mock_patents():
    """The mock patents given to sample startups: added, or brought up to date if an earlier import named another owner."""
    frame = pd.read_csv(config.DATA / "registries" / "patents.csv", dtype=str).fillna("")
    have = {row["number"]: row["_id"] for row in records.rows("patents")}
    for row in frame[frame["note"].str.startswith("Mock patent")].to_dict("records"):
        records.save("patents", row, have.get(row["number"], ""))


def run():
    records.add_missing("patents", "number", ["400791", "202641148646"])
    refresh_mock_patents()
    records.add_missing("companies", "company_name", ["CVR College of Engineering"])
    records.add_missing("dpiit", "company_name", ["CVR College of Engineering"])
    records.add_missing("gst", "legal_name", ["CVR College of Engineering"])
    add_new_startup_records()
    with open(config.DATA / "expected_results.csv", encoding="utf-8") as f:
        chosen = {row["startup_id"] for row in csv.DictReader(f) if row["expected"] == "CLEAN"}
    for name in data.PROBLEMS:
        source = data.load_problem(name)
        domain = source["domain"]
        pid = f"demo-{name}"
        if db.get("problems", pid):
            problems.delete(pid)
        cards = [card_tools.from_problem_card(c) for c in source["cards"]]
        problem = {"id": pid, "title": source.get("title") or f"{name.replace('_', ' ').capitalize()}: sample problem", "domain": domain,
                   "department": source["department"], "text": source["posted_text"], "scale": source.get("scale", ""),
                   "budget_inr_3yr": source["budget_inr_3yr"], "patent_rule": source.get("patent_rule", "preferred"), "deadline": "",
                   "created_at": SAMPLE_DATE, "next_id": 1, "records_complete": True, "questions": [],
                   "engine": "sample", "engine_note": "", "status": "draft", "choice": None}
        problems.set_cards(problem, cards)
        problems.publish(problem)
        by_id = {c["id"]: c for c in db.rows("cards", pid)}
        for folder in sorted((config.DATA / "startups").iterdir()):
            sent = json.loads((folder / "submission.json").read_text(encoding="utf-8"))
            if sent["problem_id"] != source["problem_id"]:
                continue
            # Typed values go on the main document of each card, as a startup would type them on the portal.
            texts = {p.stem: data.pdf_text(str(p)) for p in (folder / "documents").glob("*.pdf")}
            fields = {s["key"]: {f["key"] for f in s["fields"]} for s in db.rows("slots", pid)}
            values = {}
            for cid, answer in sent["answers"].items():
                for key, value in answer["claimed_values"].items():
                    keys = slots.slot_keys(by_id[cid])
                    if value is None or isinstance(value, bool) or not any(key in fields.get(k, ()) for k in keys):
                        continue                  # only what the portal asks the startup to type
                    # On the document that states it; else on the card's main document.
                    home = next((k for k in keys if verify.found_in(texts.get(k, ""), str(value))), keys[0])
                    values.setdefault(home, {})[key] = str(value)
            links = {}
            if sent["startup_id"] in PRODUCT_NAMES:              # a test record gets no catalogue product
                seller, product = catalogue_entry(sent, folder, domain, values, texts)
                links = {"seller_id": seller["id"], "product_id": product["id"]}
            startup = {"id": sent["startup_id"], "problem_id": pid, "company_name": sent["company_name"],
                       **links, "label": sent.get("label", ""),
                       "details": {k: sent.get(k, "") for k, _ in portal.COMPANY_FIELDS},
                       "proposal": (folder / "proposal.txt").read_text(encoding="utf-8"), "cost": sent["cost_sheet"],
                       "values": values, "submitted": True, "created_at": problem["created_at"],
                       # The demo startups say which file proves which card; the checks keep using that.
                       "known": list(by_id), "links": {c: a["evidence_files"] for c, a in sent["answers"].items()},
                       "claims": {c: a["claim"] for c, a in sent["answers"].items()},
                       "claimed": {c: a["claimed_values"] for c, a in sent["answers"].items()}}
            portal.save(startup)
            for pdf in sorted((folder / "documents").glob("*.pdf")):
                storage.store(startup, pdf.stem, pdf.name, pdf.read_bytes())
            if startup["id"] in chosen:
                recognition.record(problem, startup, CHOSEN_DATE, sample=True)
    db.put("registry", "demo:version", {"version": VERSION}, "_meta")


if __name__ == "__main__":
    run()
    print("Demo data imported.")
